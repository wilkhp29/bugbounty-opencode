"""Testes da suíte ofensiva (offensive/). Rodam offline contra o laboratório local."""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from offensive import (  # noqa: E402
    access_control,
    ad,
    agent,
    auth,
    bench,
    c2,
    chain,
    cli,
    cloud,
    discovery,
    enum,
    evasion,
    exploit,
    finetune,
    lab,
    lateral,
    optimize,
    payloads,
    post,
    privesc,
    race,
    rag,
    recon,
    scanners,
    session,
    tools,
)
from offensive.http import BudgetExceeded, OutOfScope, Target  # noqa: E402
from offensive.store import Store, init_campaign  # noqa: E402


def _run_cli(args: list[str]) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = cli.main(args)
    return code, buf.getvalue()


class TempCampaign(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="dany-off-test-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)


class StoreAndScopeTests(TempCampaign):
    def test_init_normalizes_scope_and_rejects_path_query(self) -> None:
        root = init_campaign(self.tmp / "c", "http://127.0.0.1:9000/path")
        store = Store(root)
        try:
            self.assertEqual(store.scope.origin, "http://127.0.0.1:9000")
            self.assertFalse(store.scope.mutation)
            with self.assertRaises(FileExistsError):
                init_campaign(root, "http://127.0.0.1:9000")
        finally:
            store.close()

    def test_out_of_scope_is_refused_before_any_request(self) -> None:
        root = init_campaign(self.tmp / "c", "http://127.0.0.1:9")
        store = Store(root)
        try:
            target = Target(store)
            with self.assertRaises(OutOfScope):
                target.resolve("http://evil.invalid/")
            with self.assertRaises(OutOfScope):
                target.resolve("//evil.invalid/x")
            with self.assertRaises(OutOfScope):
                target.resolve("/ok\r\nX: y")
            self.assertEqual(store.request_count(), 0)
        finally:
            store.close()

    def test_request_telemetry_strips_query_and_budget_is_enforced(self) -> None:
        server = lab.start()
        try:
            root = init_campaign(self.tmp / "c", server.url, max_requests=2)
            store = Store(root)
            try:
                target = Target(store)
                r = target.get("/search?q=segredo-na-query")
                self.assertEqual(r.status, 200)
                self.assertEqual(store.request_count(), 1)
                path = store.list_requests()[0]["path"]
                self.assertEqual(path, "/search")
                self.assertNotIn("segredo-na-query", path)
                target.get("/item?id=1")
                with self.assertRaises(BudgetExceeded):
                    target.get("/")
            finally:
                store.close()
        finally:
            server.stop()


class PayloadTests(unittest.TestCase):
    def test_payloads_and_evasion_variants(self) -> None:
        items = payloads.generate("xss", "html")
        self.assertTrue(any("<script>" in item["payload"] for item in items))
        self.assertIn("sqli", payloads.classes())
        variants = evasion.variants("<script>alert(1)</script>")
        self.assertIn("url", variants)
        self.assertNotEqual(variants["url"], variants["original"])
        self.assertGreaterEqual(len(evasion.path_variants("/admin")), 8)
        self.assertTrue(all(h for h in evasion.header_sets()))


class RagTests(unittest.TestCase):
    def test_seed_query_filter_and_target_free_validation(self) -> None:
        kb = rag.PatternKB(":memory:")
        try:
            self.assertEqual(kb.seed(), len(rag.load_seed()))
            top = kb.query("erro de sintaxe sqlite com aspas", k=3)
            self.assertEqual(top[0]["id"], "PATTERN-002")
            self.assertEqual(top[0]["klass"], "sqli_error")
            self.assertTrue(all(item["klass"] == "open_redirect" for item in kb.query("redirect", k=3, klass="open_redirect")))
            bad = dict(rag.load_seed()[0], id="PATTERN-999", summary="veja https://alvo.example/x")
            with self.assertRaises(ValueError):
                kb.ingest([bad])
        finally:
            kb.close()


class ChainTests(TempCampaign):
    def test_chain_rules_require_distinct_findings(self) -> None:
        root = init_campaign(self.tmp / "c", "http://127.0.0.1:9")
        store = Store(root)
        try:
            ev = store.add_evidence("e", "s")
            f_sqli = store.add_finding("sqli_error", "sqli", "high", "GET", "/item", ev, "s", ["DbRead"])
            f_mass = store.add_finding("mass_assignment", "mass", "high", "POST", "/reg", ev, "s", ["Role", "WriteObject"])
            chain.build(store)
            names = {c["name"] for c in store.list_chains()}
            self.assertIn("sqli_db_read", names)
            self.assertIn("role_admin", names)
            self.assertIn("chain_db_role", names)
            self.assertNotIn("chain_file_token", names)
            composite = [c for c in store.list_chains() if c["name"] == "chain_db_role"][0]
            self.assertEqual(sorted(composite["findings"]), sorted([f_sqli, f_mass]))
        finally:
            store.close()


class JwtTests(unittest.TestCase):
    def test_none_token_and_hs256_crack(self) -> None:
        token = session.make_none_token({"sub": "admin", "role": "admin"})
        decoded = session.decode_jwt(token)
        self.assertEqual(decoded["header"]["alg"], "none")
        self.assertEqual(decoded["payload"]["role"], "admin")
        self.assertTrue(token.endswith("."))

        signed = session.hs256_sign({"alg": "HS256", "typ": "JWT"}, {"sub": "x"}, "secret")
        self.assertEqual(session.crack_hs256(signed), "secret")
        self.assertIsNone(session.crack_hs256(signed, ["other", "nope"]))


class LabBenchTests(unittest.TestCase):
    def test_benchmark_is_perfect_and_reproducible(self) -> None:
        first = bench.run_lab_bench()
        self.assertTrue(first["passed"], first)
        self.assertEqual(first["precision"], 1.0)
        self.assertEqual(first["recall"], 1.0)
        self.assertEqual(len(first["runs"]), 2)
        self.assertTrue(all(run["passed"] for run in first["runs"]))
        self.assertEqual(first["truth"], len(lab.ground_truth("v1")) + len(lab.ground_truth("v2")))
        self.assertFalse(first["partial"])
        self.assertGreaterEqual(first["rag_eval"]["recall_at_1"], 0.8)
        second = bench.run_lab_bench()
        self.assertEqual(
            sorted((r["variant"], tuple(r["findings"])) for r in first["runs"]),
            sorted((r["variant"], tuple(r["findings"])) for r in second["runs"]),
        )

    def test_rag_eval_beats_random_baseline(self) -> None:
        result = bench.rag_eval()
        self.assertGreater(result["recall_at_1"], result["random_baseline_top1"])
        self.assertGreater(result["recall_at_1_uplift"], 0.0)
        self.assertEqual(result["queries"], len(rag.load_seed()))


class LabFlowTests(unittest.TestCase):
    """Cada módulo isolado contra o laboratório sintético."""

    def setUp(self) -> None:
        self.server = lab.start()
        self.tmp = Path(tempfile.mkdtemp(prefix="dany-off-flow-"))
        root = init_campaign(self.tmp / "c", self.server.url, mutation=True, max_requests=200)
        self.store = Store(root)
        self.target = Target(self.store)

    def tearDown(self) -> None:
        self.store.close()
        self.server.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_recon_extracts_endpoints_forms_and_signals(self) -> None:
        data = recon.run(self.store, self.target)
        paths = {e["path"] for e in data["endpoints"]}
        self.assertIn("/search", paths)
        self.assertIn("/api/me", paths)
        self.assertIn("/login", paths)
        self.assertTrue(any(f["action"] == "/login" and f["method"] == "POST" for f in data["forms"]))
        self.assertIn("authorization", data["signals"])

    def test_auth_enum_and_default_credentials(self) -> None:
        data = recon.run(self.store, self.target)
        created = auth.auto(self.store, self.target, data)
        self.assertTrue(created)
        klasses = {c["klass"] for c in self.store.list_candidates(status="confirmed")}
        self.assertIn("default_credentials", klasses)
        enum = self.store.list_candidates(klass="user_enumeration")
        self.assertEqual(len(enum), 1)

    def test_default_credentials_finding_does_not_persist_password(self) -> None:
        auth.check_default_credentials(self.store, self.target, "/login")
        findings = self.store.list_findings()
        self.assertEqual(len(findings), 1)
        blob = json.dumps(findings, ensure_ascii=False)
        self.assertNotIn('"password"', blob)
        self.assertIn("default_credentials", blob)

    def test_session_jwt_none_and_cookie_flags(self) -> None:
        ids = session.probe_jwt_none(self.store, self.target, "/api/me")
        self.assertEqual(len(ids), 1)
        self.assertEqual(self.store.list_findings()[0]["klass"], "jwt_none")
        # rota pública não deve confirmar alg=none
        public = session.probe_jwt_none(self.store, self.target, "/")
        self.assertEqual(public, [])
        cookies = session.check_cookie_flags(self.store, self.target, "/")
        self.assertEqual(cookies, [])  # a raiz do laboratório não define cookies

    def test_privesc_mass_assignment(self) -> None:
        ids = privesc.probe_mass_assignment(self.store, self.target, "/api/register")
        self.assertEqual(len(ids), 1)
        finding = self.store.list_findings()[0]
        self.assertEqual(finding["klass"], "mass_assignment")
        self.assertIn("Role", finding["capabilities"])
        self.assertIn("downstream_privilege_verified", json.dumps(self.store.get_candidate(ids[0])))

    def test_budget_stops_agent_as_partial(self) -> None:
        self.store.scope.max_requests = 2
        result = agent.run(self.store, self.target)
        self.assertTrue(result["partial"])
        self.assertFalse(result["complete"])
        self.assertEqual(self.store.request_count(), 2)

    def test_optimize_metrics_and_plan(self) -> None:
        data = recon.run(self.store, self.target)
        auth.auto(self.store, self.target, data)
        metrics = optimize.metrics(self.store)
        self.assertGreater(metrics["requests"], 0)
        self.assertEqual(metrics["findings"], 1)
        self.assertIsNotNone(metrics["candidate_confirmation_rate"])
        # um candidato pendente sintético para o plano
        self.store.add_candidate("sqli_error", "x", "GET", "/item", "E-x", "o", "c", {})
        plan = optimize.rank(self.store, budget=10)
        self.assertTrue(all(item["cost"] <= 10 for item in plan["plan"]))
        self.assertLessEqual(plan["planned_cost"], 10)


class CliEndToEndTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server = lab.start()
        self.tmp = Path(tempfile.mkdtemp(prefix="dany-off-cli-"))
        self.campaign = str(self.tmp / "c")

    def tearDown(self) -> None:
        self.server.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_full_cli_pipeline(self) -> None:
        code, out = _run_cli(["init", self.campaign, "--origin", self.server.url, "--mutation", "--max-requests", "200"])
        self.assertEqual(code, 0)
        self.assertIn(self.server.url, out)

        previous = {k: os.environ.get(k) for k in ("DANY_AUTH_A", "DANY_AUTH_B")}
        os.environ["DANY_AUTH_A"] = f"Authorization: Bearer {lab.TOKENS['alice']}"
        os.environ["DANY_AUTH_B"] = f"Authorization: Bearer {lab.TOKENS['bob']}"
        try:
            cmds = [
                ["recon", self.campaign],
                ["discover", self.campaign],
                ["auth", "enum", self.campaign, "--login-path", "/login"],
                ["auth", "creds", self.campaign, "--login-path", "/login"],
                ["session", "jwt-none", self.campaign, "--path", "/api/me"],
                ["privesc", "mass-assign", self.campaign, "--path", "/api/register"],
                ["race", self.campaign, "--path", "/api/redeem", "--concurrency", "6"],
                ["access-control", "bola", self.campaign, "--path", "/api/notes/2"],
                ["exploit", self.campaign],
                ["chain", self.campaign],
                ["chain-exec", self.campaign],
            ]
            for cmd in cmds:
                code, _ = _run_cli(cmd)
                self.assertEqual(code, 0, cmd)
        finally:
            for key, value in previous.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

        store = Store(self.campaign)
        try:
            self.assertEqual(len(store.list_findings()), len(lab.ground_truth("v1")))
            self.assertGreater(len(store.list_chains()), 0)
        finally:
            store.close()

        code, out = _run_cli(["optimize", "metrics", self.campaign])
        self.assertEqual(code, 0)
        metrics = json.loads(out)
        self.assertEqual(metrics["findings"], len(lab.ground_truth("v1")))

        out_dir = self.tmp / "dataset"
        code, out = _run_cli(["finetune", "--out", str(out_dir), "--campaign", self.campaign])
        self.assertEqual(code, 0)
        manifest = json.loads(out)
        self.assertGreater(manifest["train"], 10)
        self.assertGreaterEqual(manifest["valid"], 1)
        train_lines = (out_dir / "train.jsonl").read_text().splitlines()
        self.assertEqual(len(train_lines), manifest["train"])
        first = json.loads(train_lines[0])
        self.assertEqual(first["messages"][0]["role"], "system")

        code, out = _run_cli(["status", self.campaign])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["findings"], len(lab.ground_truth("v1")))

        # payloads / evade / rag também via CLI
        code, out = _run_cli(["payloads", "--class", "sqli", "--context", "error"])
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out))
        code, out = _run_cli(["evade", "<script>alert(1)</script>", "--class", "xss"])
        self.assertEqual(code, 0)
        self.assertIn("url", json.loads(out)["variants"])
        db = str(self.tmp / "rag.sqlite3")
        code, out = _run_cli(["rag", "seed", "--db", db])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["total"], len(rag.load_seed()))
        code, out = _run_cli(["rag", "query", "--db", db, "erro", "sqlite", "aspas"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)[0]["id"], "PATTERN-002")


class ExtendedModuleTests(unittest.TestCase):
    """SSRF, SSTI, WAF bypass, race, BOLA, enumeração e ferramentas."""

    def setUp(self) -> None:
        self.server = lab.start("v1")
        self.tmp = Path(tempfile.mkdtemp(prefix="dany-off-ext-"))
        root = init_campaign(self.tmp / "c", self.server.url, mutation=True, max_requests=300)
        self.store = Store(root)
        self.target = Target(self.store)
        self.recon = recon.run(self.store, self.target)

    def tearDown(self) -> None:
        self.store.close()
        self.server.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_ssrf_ssti_waf_and_upload_are_confirmed(self) -> None:
        discovery.run(self.store, self.target)
        exploit.confirm_all(self.store, self.target)
        got = {(f["klass"], f["path"]) for f in self.store.list_findings()}
        for pair in (
            ("ssrf", "/proxy"), ("ssti", "/greet"), ("waf_bypass", "/waf-search"),
            ("upload", "/api/upload"),
        ):
            self.assertIn(pair, got)

    def test_safe_traps_do_not_become_candidates(self) -> None:
        discovery.run(self.store, self.target)
        pairs = {(c["klass"], c["path"]) for c in self.store.list_candidates()}
        self.assertNotIn(("xss_reflection", "/safe-search"), pairs)
        self.assertNotIn(("open_redirect", "/safe-redirect"), pairs)
        self.assertNotIn(("path_traversal", "/safe-files"), pairs)
        self.assertNotIn(("sqli_error", "/safe-item"), pairs)

    def test_race_accepts_single_use_code_in_parallel(self) -> None:
        ids = race.probe_race(self.store, self.target, "/api/redeem")
        self.assertEqual(len(ids), 1)
        finding = self.store.list_findings()[0]
        self.assertEqual(finding["klass"], "race")
        self.assertIn("Race", finding["capabilities"])

    def test_bola_requires_two_distinct_principals(self) -> None:
        headers_a = {"Authorization": f"Bearer {lab.TOKENS['alice']}"}
        headers_b = {"Authorization": f"Bearer {lab.TOKENS['bob']}"}
        ids = access_control.compare_bola(self.store, self.target, "/api/notes/2", headers_a, headers_b)
        self.assertEqual(len(ids), 1)
        finding = self.store.list_findings()[0]
        self.assertEqual(finding["klass"], "bola")
        self.assertIn("ReadObject", finding["capabilities"])

    def test_bola_public_object_is_unresolved_not_confirmed(self) -> None:
        ids = access_control.compare_bola(self.store, self.target, "/api/data", {}, {})
        self.assertEqual(ids, [])

    def test_enum_ports_records_requests_and_tools_detect(self) -> None:
        from urllib.parse import urlsplit

        host = urlsplit(self.server.url).hostname
        port = urlsplit(self.server.url).port
        open_ports = enum.scan_ports(host, [port], store=self.store)
        self.assertEqual([item["port"] for item in open_ports], [port])
        self.assertGreater(self.store.request_count(), 0)
        found = tools.detect(["python3", "definitely-not-a-real-tool-xyz"])
        self.assertTrue(found[0]["available"])
        self.assertFalse(found[1]["available"])


class ScannerAdapterTests(unittest.TestCase):
    def test_parse_nuclei_jsonl_and_command(self) -> None:
        text = (
            '{"template-id":"dany-demo","info":{"name":"Demo","severity":"high"},'
            '"matched-at":"http://x.test/a?b=1","type":"http"}\n'
            "linha inválida\n"
            '{"info":{"severity":"low"}}\n'
        )
        items = scanners.parse_nuclei_jsonl(text)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["template_id"], "dany-demo")
        self.assertEqual(items[0]["severity"], "high")
        self.assertEqual(
            scanners.nuclei_command("http://127.0.0.1:1"),
            ["nuclei", "-u", "http://127.0.0.1:1", "-jsonl", "-silent", "-nc"],
        )


class OpenItemsTests(unittest.TestCase):
    """Escopo multi-origem, cloud, AD/Kerberos, lateral, pós-exploração, C2, chain-exec."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="dany-off-open-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_multi_origin_scope_and_lateral_token_reuse(self) -> None:
        first, second = lab.start("v1"), lab.start("v1")
        store = None
        try:
            root = init_campaign(self.tmp / "c", first.url, mutation=True,
                                 extra_origins=[second.url], max_requests=100)
            store = Store(root)
            target = Target(store)
            self.assertEqual(store.scope.origins, [first.url, second.url])
            # URL absoluta para a origem extra autorizada é aceita; host desconhecido é recusado.
            resp = target.get(second.url + "/api/notes/2", headers={"Authorization": "Bearer tok-alice"})
            self.assertEqual(resp.status, 200)
            with self.assertRaises(OutOfScope):
                target.resolve("http://evil.invalid/")
            ids = lateral.probe_token_reuse(
                store, target, "/api/notes/2", {"Authorization": "Bearer tok-alice"}
            )
            self.assertEqual(len(ids), 1)
            self.assertEqual(store.list_findings()[0]["klass"], "token_reuse")
        finally:
            if store is not None:
                store.close()
            first.stop()
            second.stop()

    def test_cloud_public_bucket(self) -> None:
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:  # noqa: D401
                return

            def do_GET(self) -> None:  # noqa: N802
                body = b"<ListBucketResult><Contents><Key>a.txt</Key></Contents></ListBucketResult>"
                self.send_response(200)
                self.send_header("Content-Type", "application/xml")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{httpd.server_address[1]}"
        root = init_campaign(self.tmp / "cloud", base, max_requests=20)
        store = Store(root)
        try:
            target = Target(store)
            ids = cloud.probe_bucket(store, target, base + "/dany-bucket", "aws")
            self.assertEqual(len(ids), 1)
            self.assertEqual(store.list_findings()[0]["klass"], "cloud_bucket")
        finally:
            store.close()
            httpd.shutdown()
            httpd.server_close()

    def test_ad_ntlm_parsing_and_kerberos_frames(self) -> None:
        raw = ad.build_type2_message()
        info = ad.parse_ntlm_type2(raw)
        self.assertEqual(info["dns_domain"], "danylab.invalid")
        self.assertEqual(info["dns_computer"], "dc01.danylab.invalid")
        self.assertEqual(info["netbios_domain"], "DANYLAB")

        as_req = ad.build_as_req("alice", "DANY.INVALID", nonce=7)
        self.assertEqual(as_req[0], 0x6A)
        # KRB-ERROR sintético: APPLICATION 30 -> SEQUENCE -> [6] INTEGER 25 (PREAUTH_REQUIRED)
        error = ad._tlv(0x7E, ad._tlv(0x30, ad._ctx(6, ad._int_der(25))))
        parsed = ad.parse_krb_error(error)
        self.assertEqual(parsed["error_code"], 25)
        self.assertTrue(ad.classify_user_exists(25, "KRB-ERROR"))
        self.assertFalse(ad.classify_user_exists(6, "KRB-ERROR"))
        self.assertIsNone(ad.classify_user_exists(None, None))

    def test_lab_ntlm_candidate_is_confirmed(self) -> None:
        server = lab.start("v1")
        root = init_campaign(self.tmp / "ntlm", server.url, max_requests=50)
        store = Store(root)
        try:
            target = Target(store)
            ids = ad.check_ntlm(store, target, "/")
            self.assertEqual(len(ids), 1)
            finding_id = exploit.confirm_candidate(store, target, store.get_candidate(ids[0]))
            self.assertTrue(finding_id)
            self.assertEqual(store.list_findings()[0]["klass"], "ntlm_info")
        finally:
            store.close()
            server.stop()

    def test_post_analyze_and_c2_callback(self) -> None:
        findings = post.analyze(
            suid_text="/usr/bin/find\n",
            sudo_text="    (root) NOPASSWD: ALL\n",
            env_text="API_KEY=abc\n",
        )
        ids = {item["id"] for item in findings}
        self.assertTrue({"POST-SUID", "POST-SUDO", "POST-ENV"} <= ids)

        server = c2.CallbackServer()
        server.start()
        try:
            server.enqueue("whoami")
            urllib.request.urlopen(server.url + "/cb?x=1", timeout=2).read()
            hits = server.wait(timeout=2, count=1)
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0]["path"], "/cb")
            task = json.loads(urllib.request.urlopen(server.url + "/task", timeout=2).read())
            self.assertEqual(task["task"], "whoami")
        finally:
            server.stop()

    def test_scanner_parsers_and_commands(self) -> None:
        httpx_items = scanners.parse_httpx_jsonl(
            '{"url":"http://x/","status_code":200,"title":"T","tech":["nginx"],"webserver":"nginx"}\n'
        )
        self.assertEqual(httpx_items[0]["status_code"], 200)
        self.assertEqual(scanners.httpx_command("http://x"), ["httpx", "-u", "http://x", "-json", "-silent", "-nc"])
        ffuf_items = scanners.parse_ffuf_stdout("admin    [Status: 200, Size: 12, Words: 1, Lines: 1]")
        self.assertEqual(ffuf_items[0]["path"], "admin")
        self.assertEqual(scanners.ffuf_command("http://x/", "w.txt")[2], "http://x/FUZZ")
        dalfox_items = scanners.parse_dalfox_jsonl('{"type":"V","poc":"x","param":"q"}')
        self.assertEqual(dalfox_items[0]["type"], "V")
        sqlmap_items = scanners.parse_sqlmap_stdout(
            "Parameter: id (GET)\n    Type: boolean-based blind\n    Title: AND boolean-based blind\n"
        )
        self.assertEqual(sqlmap_items[0]["parameter"], "id (GET)")
        self.assertIn("--batch", scanners.sqlmap_command("http://x/?id=1"))

    def test_chain_exec_reexecutes_confirmed_oracles(self) -> None:
        server = lab.start("v1")
        root = init_campaign(self.tmp / "chain", server.url, mutation=True, max_requests=300)
        store = Store(root)
        try:
            target = Target(store)
            recon.run(store, target)
            discovery.run(store, target)
            exploit.confirm_all(store, target)
            steps = chain.plan_from_findings(store)
            self.assertGreaterEqual(len(steps), 8)
            result = chain.execute_plan(store, target, steps)
            self.assertTrue(result["ok"], result)
            # CLI validate contra o próprio conjunto confirmado: precisão/recall 1.0
            truth = [{"klass": f["klass"], "path": f["path"]} for f in store.list_findings()]
            truth_path = self.tmp / "truth.json"
            truth_path.write_text(json.dumps(truth))
            code, out = _run_cli(["validate", str(root), "--truth", str(truth_path)])
            self.assertEqual(code, 0)
            report = json.loads(out)
            self.assertEqual(report["precision"], 1.0)
            self.assertEqual(report["recall"], 1.0)
        finally:
            store.close()
            server.stop()


class FinetuneDeterminismTests(unittest.TestCase):
    def test_dataset_deterministic_and_deduped(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="dany-off-ft-"))
        try:
            first = finetune.build_dataset(tmp / "a")
            second = finetune.build_dataset(tmp / "b")
            self.assertEqual(first["sha256"], second["sha256"])
            self.assertEqual(first["train"] + first["valid"], len(finetune.build_examples()))
            lines = (tmp / "a" / "train.jsonl").read_text().splitlines()
            bodies = {json.dumps(json.loads(l)["messages"], sort_keys=True) for l in lines}
            self.assertEqual(len(bodies), len(lines))  # sem duplicatas
            self.assertIn("sources", first)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()

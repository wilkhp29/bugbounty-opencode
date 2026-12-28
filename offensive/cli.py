"""CLI da suíte ofensiva: python3 -m offensive <comando>."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import access_control, ad, c2, cloud, enum, lateral, post, race as race_mod, scanners, tools
from . import agent as agent_mod
from . import auth, chain, discovery, evasion, exploit, finetune, optimize, payloads, privesc, rag, recon, session
from .bench import rag_eval, run_lab_bench
from .http import BudgetExceeded, Target, auth_headers
from .store import Store, init_campaign


def _dumps(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def _open(directory: str) -> tuple[Store, Target]:
    store = Store(directory)
    return store, Target(store)


def _split_csv(value: str | None) -> list[str] | None:
    if not value:
        return None
    return [item.strip() for item in value.split(",") if item.strip()]


# ----- subcomandos -----
def cmd_init(args: argparse.Namespace) -> int:
    root = init_campaign(
        args.dir,
        args.origin,
        allow_redirects=args.allow_redirects,
        mutation=args.mutation,
        max_requests=args.max_requests,
        extra_origins=args.extra_origin,
    )
    store = Store(root)
    try:
        origin = store.scope.origin
        origins = store.scope.origins
    finally:
        store.close()
    _dumps({"campaign": str(root), "origin": origin, "origins": origins, "max_requests": args.max_requests})
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    store = Store(args.dir)
    try:
        _dumps({
            "origin": store.scope.origin,
            "mutation": store.scope.mutation,
            "requests": store.request_count(),
            "budget": store.scope.max_requests,
            "candidates": len(store.list_candidates()),
            "findings": len(store.list_findings()),
            "chains": len(store.list_chains()),
        })
    finally:
        store.close()
    return 0


def cmd_recon(args: argparse.Namespace) -> int:
    store, target = _open(args.dir)
    try:
        data = recon.run(store, target)
        _dumps({
            "evidence_id": data["evidence_id"],
            "status": data["root_status"],
            "title": data["title"],
            "tech": data["tech"],
            "endpoints": len(data["endpoints"]),
            "forms": data["forms"],
            "signals": data["signals"],
            "requests": store.request_count(),
        })
    finally:
        store.close()
    return 0


def cmd_discover(args: argparse.Namespace) -> int:
    store, target = _open(args.dir)
    try:
        created = discovery.run(store, target, classes=_split_csv(args.classes))
        _dumps({"candidates_created": len(created), "ids": created, "requests": store.request_count()})
    finally:
        store.close()
    return 0


def cmd_exploit(args: argparse.Namespace) -> int:
    store, target = _open(args.dir)
    try:
        if args.candidate:
            cand = store.get_candidate(args.candidate)
            if not cand:
                print("candidato não encontrado", file=sys.stderr)
                return 2
            fid = exploit.confirm_candidate(store, target, cand)
            _dumps({"candidate": args.candidate, "finding": fid})
        else:
            confirmed = exploit.confirm_all(store, target)
            _dumps({"confirmed": len(confirmed), "findings": confirmed, "requests": store.request_count()})
    finally:
        store.close()
    return 0


def cmd_findings(args: argparse.Namespace) -> int:
    store = Store(args.dir)
    try:
        _dumps(store.list_findings())
    finally:
        store.close()
    return 0


def cmd_chain(args: argparse.Namespace) -> int:
    store = Store(args.dir)
    try:
        chain.build(store)
        print(chain.render(store))
        _dumps([{"id": c["id"], "name": c["name"], "severity": c["severity"], "findings": c["findings"]}
                for c in chain.summarize(store)])
    finally:
        store.close()
    return 0


def cmd_payloads(args: argparse.Namespace) -> int:
    if args.klass is None:
        _dumps({"classes": payloads.classes()})
        return 0
    _dumps(payloads.generate(args.klass, args.context))
    return 0


def cmd_evade(args: argparse.Namespace) -> int:
    out = {"payload": args.payload, "variants": evasion.variants(args.payload)}
    if args.klass:
        out["by_class"] = evasion.payload_variants_for(args.klass, args.payload)
    _dumps(out)
    return 0


def cmd_auth(args: argparse.Namespace) -> int:
    store, target = _open(args.dir)
    try:
        if args.auth_cmd == "enum":
            ids = auth.check_user_enumeration(
                store, target, args.login_path,
                user_field=args.user_field, pass_field=args.pass_field,
                valid_user=args.valid_user, encoding=args.encoding,
            )
        else:
            ids = auth.check_default_credentials(
                store, target, args.login_path,
                user_field=args.user_field, pass_field=args.pass_field, encoding=args.encoding,
            )
        _dumps({"candidates": ids, "requests": store.request_count()})
    finally:
        store.close()
    return 0


def cmd_session(args: argparse.Namespace) -> int:
    store, target = _open(args.dir)
    try:
        if args.session_cmd == "jwt-none":
            ids = session.probe_jwt_none(store, target, args.path)
        elif args.session_cmd == "jwt-weak":
            import os

            token = os.environ.get(args.token_env, "")
            if not token:
                print(f"defina {args.token_env} com o JWT (não passe pelo argv)", file=sys.stderr)
                return 2
            ids = session.probe_jwt_weak_secret(store, target, args.path, token)
        else:
            ids = session.check_cookie_flags(store, target, args.path)
        _dumps({"candidates": ids, "requests": store.request_count()})
    finally:
        store.close()
    return 0


def cmd_privesc(args: argparse.Namespace) -> int:
    store, target = _open(args.dir)
    try:
        if args.privesc_cmd == "mass-assign":
            ids = privesc.probe_mass_assignment(store, target, args.path)
        else:
            ids = privesc.probe_admin_path(store, target, args.path)
        _dumps({"candidates": ids, "requests": store.request_count()})
    finally:
        store.close()
    return 0


def cmd_race(args: argparse.Namespace) -> int:
    store, target = _open(args.dir)
    try:
        builder = None
        if args.body_template:
            template = args.body_template
            builder = lambda code: template.replace("{code}", code)  # noqa: E731
        ids = race_mod.probe_race(store, target, args.path, body_builder=builder, concurrency=args.concurrency)
        _dumps({"candidates": ids, "requests": store.request_count()})
    finally:
        store.close()
    return 0


def cmd_access_control(args: argparse.Namespace) -> int:
    store, target = _open(args.dir)
    try:
        headers_a = access_control._header_from_env(args.auth_a_env)
        headers_b = access_control._header_from_env(args.auth_b_env)
        ids = access_control.compare_bola(store, target, args.path, headers_a, headers_b)
        _dumps({"candidates": ids, "requests": store.request_count()})
    finally:
        store.close()
    return 0


def cmd_enum(args: argparse.Namespace) -> int:
    if args.enum_cmd == "ports":
        store = Store(args.dir)
        try:
            from urllib.parse import urlsplit

            scope_host = urlsplit(store.scope.origin).hostname or ""
            host = args.host or scope_host
            if host != scope_host:
                raise ValueError(f"host {host!r} fora da origem autorizada ({scope_host})")
            ports = [int(p) for p in args.ports.split(",")] if args.ports else None
            open_ports = enum.scan_ports(host, ports, timeout=args.timeout, store=store)
            evidence_id = store.add_evidence(
                "enum_ports", f"{len(open_ports)} porta(s) aberta(s) em {host}", {"host": host, "open": open_ports}
            )
            _dumps({"host": host, "open": open_ports, "evidence_id": evidence_id, "requests": store.request_count()})
        finally:
            store.close()
        return 0
    words = args.words.split(",") if args.words else None
    found = enum.enumerate_subdomains(args.domain, words)
    _dumps({"domain": args.domain, "found": found, "note": "inventário DNS; não amplia o escopo"})


def cmd_tools(args: argparse.Namespace) -> int:
    sub = getattr(args, "tools_cmd", None)
    if sub == "list" or sub is None:
        _dumps(tools.detect())
        return 0
    store = Store(args.dir)
    try:
        if sub == "nuclei":
            result = scanners.run_nuclei(store, timeout=args.timeout, templates=args.templates)
        elif sub == "httpx":
            result = scanners.run_httpx(store, timeout=args.timeout)
        elif sub == "ffuf":
            result = scanners.run_ffuf(store, args.wordlist, timeout=args.timeout)
        elif sub == "dalfox":
            result = scanners.run_dalfox(store, args.url, timeout=args.timeout)
        else:
            result = scanners.run_sqlmap(store, args.url, timeout=args.timeout)
        _dumps(result)
    finally:
        store.close()
    return 0


def cmd_cloud(args: argparse.Namespace) -> int:
    store, target = _open(args.dir)
    try:
        ids = cloud.probe_bucket(store, target, args.url, args.provider)
        _dumps({"candidates": ids, "requests": store.request_count()})
    finally:
        store.close()
    return 0


def cmd_lateral(args: argparse.Namespace) -> int:
    store, target = _open(args.dir)
    try:
        headers = auth_headers("header", args.auth_env)
        ids = lateral.probe_token_reuse(store, target, args.path, headers)
        _dumps({"candidates": ids, "requests": store.request_count()})
    finally:
        store.close()
    return 0


def cmd_chain_exec(args: argparse.Namespace) -> int:
    store, target = _open(args.dir)
    try:
        steps = chain.plan_from_findings(store)
        result = chain.execute_plan(store, target, steps)
        _dumps(result)
        return 0 if result["ok"] else 1
    finally:
        store.close()


def cmd_post(args: argparse.Namespace) -> int:
    if getattr(args, "post_cmd", None) == "checklist":
        _dumps({"commands": post.checklist()})
        return 0

    def read(path: str | None) -> str:
        return Path(path).read_text(encoding="utf-8") if path else ""

    _dumps({"findings": post.analyze(read(args.suid), read(args.sudo), read(args.env))})
    return 0


def cmd_c2(args: argparse.Namespace) -> int:
    server = c2.CallbackServer(port=args.port)
    if args.task:
        server.enqueue(args.task)
    server.start()
    try:
        hits = server.wait(timeout=args.wait, count=args.count) if args.wait > 0 else server.hits
        _dumps({"url": server.url, "hits": hits})
    finally:
        server.stop()
    return 0


def cmd_ad(args: argparse.Namespace) -> int:
    if args.ad_cmd == "ntlm":
        store, target = _open(args.dir)
        try:
            ids = ad.check_ntlm(store, target, args.path)
            _dumps({"candidates": ids, "requests": store.request_count()})
        finally:
            store.close()
        return 0
    users = [item for item in (args.users or "").split(",") if item]
    _dumps(ad.kerberos_user_enum(args.kdc, args.realm, users, timeout=args.timeout, port=args.port))
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    store = Store(args.dir)
    try:
        raw = json.loads(Path(args.truth).read_text(encoding="utf-8"))
        truth = {(item["klass"], item["path"]) for item in raw}
        got = {(f["klass"], f["path"]) for f in store.list_findings()}
        tp, fp, fn = got & truth, got - truth, truth - got
        precision = round(len(tp) / len(got), 4) if got else 0.0
        recall = round(len(tp) / len(truth), 4) if truth else 0.0
        _dumps({
            "truth": len(truth), "detected": len(got), "true_positives": len(tp),
            "false_positives": len(fp), "false_negatives": len(fn),
            "precision": precision, "recall": recall,
            "fp_list": sorted(f"{k} {p}" for k, p in fp),
            "fn_list": sorted(f"{k} {p}" for k, p in fn),
        })
    finally:
        store.close()
    return 0


def cmd_rag(args: argparse.Namespace) -> int:
    db = getattr(args, "db", None)
    if args.rag_cmd == "eval":
        _dumps(rag_eval(k=args.k))
        return 0
    if args.rag_cmd == "seed":
        kb = rag.PatternKB(db)
        try:
            _dumps({"ingested": kb.seed(), "total": kb.count(), "db": str(kb.path)})
        finally:
            kb.close()
        return 0
    if args.rag_cmd == "ingest":
        kb = rag.PatternKB(db)
        try:
            _dumps({"ingested": kb.ingest_file(args.file), "total": kb.count(), "db": str(kb.path)})
        finally:
            kb.close()
        return 0
    kb = rag.PatternKB(db)
    try:
        if kb.count() == 0:
            kb.seed()
        _dumps(kb.query(" ".join(args.text), k=args.k, klass=args.klass))
    finally:
        kb.close()
    return 0


def cmd_finetune(args: argparse.Namespace) -> int:
    campaign = None
    if args.campaign:
        campaign = Store(args.campaign)
    try:
        manifest = finetune.build_dataset(args.out, campaign)
        _dumps(manifest)
    finally:
        if campaign is not None:
            campaign.close()
    return 0


def cmd_agent(args: argparse.Namespace) -> int:
    store, target = _open(args.dir)
    try:
        if args.max_requests is not None:
            store.scope.max_requests = min(store.scope.max_requests, args.max_requests)
        result = agent_mod.run(store, target)
        _dumps(result)
        return 0 if result.get("complete") else 1
    finally:
        store.close()


def cmd_optimize(args: argparse.Namespace) -> int:
    store = Store(args.dir)
    try:
        if args.optimize_cmd == "plan":
            _dumps(optimize.rank(store, budget=args.budget))
        else:
            _dumps(optimize.metrics(store))
    finally:
        store.close()
    return 0


def cmd_bench(args: argparse.Namespace) -> int:
    result = run_lab_bench(out_path=args.out)
    _dumps(result)
    return 0 if result["passed"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="offensive", description="Suíte ofensiva local-first da Dany")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="cria campanha e escopo")
    p.add_argument("dir")
    p.add_argument("--origin", required=True)
    p.add_argument("--allow-redirects", action="store_true")
    p.add_argument("--mutation", action="store_true")
    p.add_argument("--max-requests", type=int, default=300)
    p.add_argument("--extra-origin", action="append", default=[],
                   help="origem adicional explicitamente autorizada (repetível)")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("status", help="resumo do ledger")
    p.add_argument("dir")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("recon", help="reconhecimento ofensivo automatizado")
    p.add_argument("dir")
    p.set_defaults(func=cmd_recon)

    p = sub.add_parser("discover", help="descoberta automatizada de vulnerabilidades")
    p.add_argument("dir")
    p.add_argument("--classes", help="lista separada por vírgula: " + ",".join(discovery.CLASSES))
    p.set_defaults(func=cmd_discover)

    p = sub.add_parser("exploit", help="confirma candidatos e grava achados")
    p.add_argument("dir")
    p.add_argument("--candidate")
    p.set_defaults(func=cmd_exploit)

    p = sub.add_parser("findings", help="lista achados confirmados")
    p.add_argument("dir")
    p.set_defaults(func=cmd_findings)

    p = sub.add_parser("chain", help="encadeia achados confirmados em cadeias de impacto")
    p.add_argument("dir")
    p.set_defaults(func=cmd_chain)

    p = sub.add_parser("payloads", help="gera payloads ofensivos por classe/contexto")
    p.add_argument("--class", dest="klass")
    p.add_argument("--context")
    p.set_defaults(func=cmd_payloads)

    p = sub.add_parser("evade", help="variantes de evasão de WAF/filtros")
    p.add_argument("payload")
    p.add_argument("--class", dest="klass")
    p.set_defaults(func=cmd_evade)

    p = sub.add_parser("auth", help="ataques de autenticação/credenciais")
    asub = p.add_subparsers(dest="auth_cmd", required=True)
    for name in ("enum", "creds"):
        q = asub.add_parser(name)
        q.add_argument("dir")
        q.add_argument("--login-path", required=True)
        q.add_argument("--user-field", default="username")
        q.add_argument("--pass-field", default="password")
        q.add_argument("--encoding", choices=["json", "form"], default="json")
        if name == "enum":
            q.add_argument("--valid-user", default="admin")
        q.set_defaults(func=cmd_auth)

    p = sub.add_parser("session", help="abuso de sessão/token")
    ssub = p.add_subparsers(dest="session_cmd", required=True)
    q = ssub.add_parser("jwt-none"); q.add_argument("dir"); q.add_argument("--path", required=True); q.set_defaults(func=cmd_session)
    q = ssub.add_parser("jwt-weak"); q.add_argument("dir"); q.add_argument("--path", required=True)
    q.add_argument("--token-env", default="DANY_JWT_TOKEN"); q.set_defaults(func=cmd_session)
    q = ssub.add_parser("cookies"); q.add_argument("dir"); q.add_argument("--path", default="/"); q.set_defaults(func=cmd_session)

    p = sub.add_parser("privesc", help="escalação de privilégios")
    psub = p.add_subparsers(dest="privesc_cmd", required=True)
    q = psub.add_parser("mass-assign"); q.add_argument("dir"); q.add_argument("--path", required=True); q.set_defaults(func=cmd_privesc)
    q = psub.add_parser("admin-path"); q.add_argument("dir"); q.add_argument("--path", default="/admin"); q.set_defaults(func=cmd_privesc)

    p = sub.add_parser("race", help="condição de corrida em operação de uso único")
    p.add_argument("dir")
    p.add_argument("--path", required=True)
    p.add_argument("--concurrency", type=int, default=6)
    p.add_argument("--body-template", help='JSON com {code}, ex.: \'{"code":"{code}"}\'')
    p.set_defaults(func=cmd_race)

    p = sub.add_parser("access-control", help="controle de acesso a objetos (BOLA/IDOR)")
    acsub = p.add_subparsers(dest="ac_cmd", required=True)
    q = acsub.add_parser("bola")
    q.add_argument("dir")
    q.add_argument("--path", required=True)
    q.add_argument("--auth-a-env", default="DANY_AUTH_A")
    q.add_argument("--auth-b-env", default="DANY_AUTH_B")
    q.set_defaults(func=cmd_access_control)

    p = sub.add_parser("enum", help="enumeração de portas (escopo) e subdomínios (DNS)")
    esub = p.add_subparsers(dest="enum_cmd", required=True)
    q = esub.add_parser("ports"); q.add_argument("dir"); q.add_argument("--host")
    q.add_argument("--ports"); q.add_argument("--timeout", type=float, default=0.6); q.set_defaults(func=cmd_enum)
    q = esub.add_parser("subdomains"); q.add_argument("--domain", required=True)
    q.add_argument("--words"); q.set_defaults(func=cmd_enum)

    p = sub.add_parser("tools", help="ferramentas ofensivas instaladas e adaptadores de scanner")
    tsub = p.add_subparsers(dest="tools_cmd", required=True)
    q = tsub.add_parser("list"); q.set_defaults(func=cmd_tools)
    q = tsub.add_parser("nuclei"); q.add_argument("dir"); q.add_argument("--timeout", type=int, default=180)
    q.add_argument("--templates"); q.set_defaults(func=cmd_tools)
    q = tsub.add_parser("httpx"); q.add_argument("dir"); q.add_argument("--timeout", type=int, default=120)
    q.set_defaults(func=cmd_tools)
    q = tsub.add_parser("ffuf"); q.add_argument("dir"); q.add_argument("--wordlist", required=True)
    q.add_argument("--timeout", type=int, default=180); q.set_defaults(func=cmd_tools)
    q = tsub.add_parser("dalfox"); q.add_argument("dir"); q.add_argument("--url")
    q.add_argument("--timeout", type=int, default=150); q.set_defaults(func=cmd_tools)
    q = tsub.add_parser("sqlmap"); q.add_argument("dir"); q.add_argument("--url")
    q.add_argument("--timeout", type=int, default=240); q.set_defaults(func=cmd_tools)

    p = sub.add_parser("cloud", help="bucket público (host precisa estar no escopo)")
    csub = p.add_subparsers(dest="cloud_cmd", required=True)
    q = csub.add_parser("bucket"); q.add_argument("dir"); q.add_argument("--url", required=True)
    q.add_argument("--provider", choices=["aws", "gcs", "azure"], default="aws"); q.set_defaults(func=cmd_cloud)

    p = sub.add_parser("lateral", help="reutilização de token entre origens do escopo")
    lsub = p.add_subparsers(dest="lateral_cmd", required=True)
    q = lsub.add_parser("reuse"); q.add_argument("dir"); q.add_argument("--path", required=True)
    q.add_argument("--auth-env", default="DANY_AUTH_A"); q.set_defaults(func=cmd_lateral)

    p = sub.add_parser("chain-exec", help="reexecuta passos de oráculo derivados dos achados")
    p.add_argument("dir"); p.set_defaults(func=cmd_chain_exec)

    p = sub.add_parser("post", help="pós-exploração local offline (sudo/SUID/env)")
    psub2 = p.add_subparsers(dest="post_cmd", required=True)
    q = psub2.add_parser("checklist"); q.set_defaults(func=cmd_post)
    q = psub2.add_parser("analyze"); q.add_argument("--suid"); q.add_argument("--sudo"); q.add_argument("--env")
    q.set_defaults(func=cmd_post)

    p = sub.add_parser("c2", help="coletor de callbacks HTTP local (loopback)")
    c2sub = p.add_subparsers(dest="c2_cmd", required=True)
    q = c2sub.add_parser("listen"); q.add_argument("--port", type=int, default=0)
    q.add_argument("--wait", type=float, default=0); q.add_argument("--count", type=int, default=1)
    q.add_argument("--task"); q.set_defaults(func=cmd_c2)

    p = sub.add_parser("ad", help="Active Directory / Kerberos")
    adsub = p.add_subparsers(dest="ad_cmd", required=True)
    q = adsub.add_parser("ntlm"); q.add_argument("dir"); q.add_argument("--path", default="/")
    q.set_defaults(func=cmd_ad)
    q = adsub.add_parser("kerberos"); q.add_argument("kdc"); q.add_argument("--realm", required=True)
    q.add_argument("--users", required=True); q.add_argument("--port", type=int, default=88)
    q.add_argument("--timeout", type=float, default=1.5); q.set_defaults(func=cmd_ad)

    p = sub.add_parser("validate", help="compara achados com um gabarito JSON (FP/FN medidos)")
    p.add_argument("dir"); p.add_argument("--truth", required=True); p.set_defaults(func=cmd_validate)

    p = sub.add_parser("rag", help="RAG local de padrões de exploração")
    rsub = p.add_subparsers(dest="rag_cmd", required=True)
    q = rsub.add_parser("seed"); q.add_argument("--db"); q.set_defaults(func=cmd_rag)
    q = rsub.add_parser("ingest"); q.add_argument("file"); q.add_argument("--db"); q.set_defaults(func=cmd_rag)
    q = rsub.add_parser("query"); q.add_argument("text", nargs="+"); q.add_argument("--db")
    q.add_argument("--klass"); q.add_argument("-k", type=int, default=5); q.set_defaults(func=cmd_rag)
    q = rsub.add_parser("eval"); q.add_argument("--k", type=int, default=3); q.set_defaults(func=cmd_rag)

    p = sub.add_parser("finetune", help="gera dataset SFT ofensivo (JSONL)")
    p.add_argument("--out", required=True)
    p.add_argument("--campaign")
    p.set_defaults(func=cmd_finetune)

    p = sub.add_parser("agent", help="agente autônomo ofensivo (laço limitado)")
    p.add_argument("dir")
    p.add_argument("--max-requests", type=int)
    p.set_defaults(func=cmd_agent)

    p = sub.add_parser("optimize", help="priorização e métricas operacionais")
    osub = p.add_subparsers(dest="optimize_cmd", required=True)
    q = osub.add_parser("plan"); q.add_argument("dir"); q.add_argument("--budget", type=int); q.set_defaults(func=cmd_optimize)
    q = osub.add_parser("metrics"); q.add_argument("dir"); q.set_defaults(func=cmd_optimize)

    p = sub.add_parser("bench", help="benchmark contra laboratório sintético local")
    p.add_argument("--out")
    p.set_defaults(func=cmd_bench)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except BudgetExceeded as exc:
        print(json.dumps({"error": "budget_exhausted", "detail": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 3
    except (ValueError, KeyError, FileNotFoundError) as exc:
        print(json.dumps({"error": type(exc).__name__, "detail": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2

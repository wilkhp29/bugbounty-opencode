#!/usr/bin/env python3
"""
Gate mecânico de cobertura/qualidade para a campanha de bug bounty.

Modelo de dados: STATE/*.jsonl são logs append-only (event sourcing) — cada
linha é uma "versão" de um registro identificado por "id". Vários agentes
(incluindo subagents em paralelo) só dão APPEND, nunca reescrevem o arquivo.
Este script dobra (fold) cada arquivo mantendo só a ÚLTIMA linha de cada id
(a entrada mais recente) antes de aplicar qualquer checagem — é isso que
torna seguro rodar 3 subagents escrevendo ao mesmo tempo (via
scripts/bb_append.sh, que usa flock), sem precisar de um reescritor
central nem de lock de leitura.

Aponta, de forma determinística (sem depender de um LLM se autoavaliar):

  - JSONL inválido ou registros sem ID
  - checklist de ativo raiz sem linha correspondente em activity.log
  - endpoints sem vínculo com ativo pai; endpoints filhos não contam como ativos cobertos
  - hipóteses e candidatos sem estado terminal
  - candidatos verificados sem finding, ou findings sem candidato verificado
  - root causes duplicados e findings distintos para o mesmo candidato
  - findings com campos obrigatórios faltando, estabilidade insuficiente ou PoC ausente
  - findings sem comparação reproduzível (baseline, controle negativo, suspeito),
    vínculo causal, impacto observável e alternativas benignas testadas
  - catálogo de benchmark incompleto ou com itens sem classificação/resultado final

Saída: resumo legível + exit code 0 (tudo ok) ou 1 (há pendências
bloqueantes). Use isso em /bb-status, /bb-lint e ao final de qualquer
rodada paralela de subagents — o agente orquestrador ('bugbounty') NÃO
deve declarar a cobertura/campanha como completa se este script retornar
exit code 1.

Também regenera STATE/assets.md e STATE/findings_summary.md como visões
legíveis a partir dos .jsonl já dobrados (fonte de verdade = jsonl; os .md
são só leitura humana, nunca edite-os à mão).
"""
import json
import os
import sys
import re
import unicodedata

STATE_DIR = os.environ.get("BB_STATE_DIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "STATE"))

REQUIRED_FINDING_FIELDS = [
    "id", "candidate_id", "asset_id", "title", "severity", "class",
    "repro_steps", "evidence", "impact", "benign_explanations_ruled_out",
    "stability_runs", "poc_path", "remediation",
]
DATA_ERRORS = []


def load_jsonl(name):
    path = os.path.join(STATE_DIR, name)
    items = []
    if not os.path.exists(path):
        return items
    with open(path, "r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
                if not isinstance(item, dict):
                    DATA_ERRORS.append(f"{name}:{lineno}: cada linha precisa ser um objeto JSON.")
                    continue
                items.append(item)
            except json.JSONDecodeError as e:
                print(f"[ERRO] {name}:{lineno} linha inválida como JSON: {e}")
                DATA_ERRORS.append(f"{name}:{lineno}: JSON inválido ({e.msg}).")
    return items


def fold_by_id(items, name):
    """Mantém só a última linha de cada 'id' (estado atual), na ordem em
    que apareceram pela última vez. Itens sem 'id' são mantidos todos
    (não deveriam existir — isso é um erro de schema do agente)."""
    folded = {}
    order = []
    no_id = []
    for item in items:
        iid = item.get("id")
        if not iid:
            no_id.append(item)
            continue
        if iid not in folded:
            order.append(iid)
        folded[iid] = item
    if no_id:
        print(f"[AVISO] {name}: {len(no_id)} linha(s) sem campo 'id' (schema inválido).")
        DATA_ERRORS.append(f"{name}: {len(no_id)} linha(s) sem campo 'id'.")
    return [folded[i] for i in order] + no_id


def normalize_label(value):
    value = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def read_checklist_sections():
    path = os.path.join(STATE_DIR, "checklist.md")
    sections = {}
    if not os.path.isfile(path):
        DATA_ERRORS.append("STATE/checklist.md ausente; não é possível validar checklists.")
        return sections
    section = None
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            heading = re.match(r"^##\s+(.+?)\s*$", line)
            if heading:
                section = heading.group(1).strip().lower()
                sections.setdefault(section, [])
                continue
            item = re.match(r"^\s*-\s*\[ \]\s*(.+?)\s*$", line)
            if section and item:
                sections[section].append(item.group(1).strip())
    return sections


def read_activity_items():
    path = os.path.join(STATE_DIR, "activity.log")
    by_asset = {}
    if not os.path.isfile(path):
        return by_asset
    with open(path, "r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            if "|" not in line:
                continue
            cols = [part.strip() for part in line.split("|")]
            if len(cols) < 5 or not cols[0].startswith("["):
                continue
            metadata = cols[0].split("]", 1)[-1].strip().lower()
            if not metadata.startswith("recon"):
                continue
            asset_id, item, result = cols[1], cols[2], cols[3].lower()
            evidence = cols[4] if len(cols) >= 5 else ""
            if not asset_id or not item:
                DATA_ERRORS.append(f"STATE/activity.log:{lineno}: falta asset_id ou item de checklist.")
                continue
            if result not in {"observed", "attempted", "ran", "failed"} and not result.startswith(("blocked:", "n/a:structurally_not_applicable:")):
                DATA_ERRORS.append(f"STATE/activity.log:{lineno}: resultado de recon inválido: {result!r}.")
                continue
            if result.startswith("blocked:") and len(result) <= 8:
                DATA_ERRORS.append(f"STATE/activity.log:{lineno}: blocked precisa de justificativa.")
                continue
            if result.startswith("n/a:structurally_not_applicable:") and len(result) <= 35:
                DATA_ERRORS.append(f"STATE/activity.log:{lineno}: n/a estrutural precisa de justificativa.")
                continue
            if result == "observed" and len(evidence) < 20:
                DATA_ERRORS.append(f"STATE/activity.log:{lineno}: observed precisa de evidência concreta (mínimo 20 caracteres).")
                continue
            by_asset.setdefault(asset_id, []).append({
                "item": normalize_label(item),
                "result": result,
                "evidence": evidence,
            })
    return by_asset


def checklist_surfaces(asset):
    value = asset.get("checklist_surfaces", asset.get("checklist_surface", []))
    if isinstance(value, str):
        return [value.lower()]
    if isinstance(value, list):
        return [str(x).lower() for x in value]
    return []


def main():
    blocking = []
    warnings = []

    assets = fold_by_id(load_jsonl("assets.jsonl"), "assets.jsonl")
    hypotheses = fold_by_id(load_jsonl("hypotheses.jsonl"), "hypotheses.jsonl")
    candidates = fold_by_id(load_jsonl("candidates.jsonl"), "candidates.jsonl")
    all_findings = fold_by_id(load_jsonl("findings.jsonl"), "findings.jsonl")
    # Keep rejected records as an audit trail, but do not count them as active
    # findings or link them to a candidate's verified state.
    findings = [f for f in all_findings if f.get("status") != "rejected"]

    sections = read_checklist_sections()
    activity_items = read_activity_items()

    in_scope_assets = [a for a in assets if a.get("in_scope") is True]
    ambiguous_assets = [a for a in assets if a.get("in_scope") not in (True, False)]

    # 1) Checklist confirmado por ativo raiz. Endpoints herdam escopo do pai,
    # mas não contam como ativos cobertos nem podem receber checklist_done.
    asset_by_id = {a.get("id"): a for a in assets if a.get("id")}
    root_assets = []
    root_values = {}
    recon_counts = {
        "observed": 0,
        "attempted": 0,
        "legacy_ran": 0,
        "failed": 0,
        "blocked": 0,
        "structural_na": 0,
        "missing": 0,
    }
    checklist_items = 0
    for a in in_scope_assets:
        aid = a.get("id")
        if a.get("type") == "endpoint":
            parent_id = a.get("parent_asset_id")
            if not parent_id or parent_id not in asset_by_id or asset_by_id[parent_id].get("in_scope") is not True:
                blocking.append(f"ASSET {aid}: endpoint precisa de parent_asset_id válido em escopo.")
            if a.get("checklist_done") is True:
                blocking.append(f"ASSET {aid}: endpoint filho não pode ser contado como checklist concluído; conclua o ativo pai.")
            continue
        root_assets.append(a)
        canonical_value = str(a.get("value", "")).strip().rstrip("/").lower()
        if canonical_value and canonical_value in root_values:
            blocking.append(
                f"ASSET {aid}: duplicata de ativo raiz {root_values[canonical_value]} para {canonical_value}; use um único ativo com checklist_surfaces."
            )
        elif canonical_value:
            root_values[canonical_value] = aid
        if not a.get("checklist_done"):
            blocking.append(
                f"ASSET {aid} ({a.get('value')}): checklist de recon "
                f"não concluído (checklist_done != true)."
            )
        surfaces = checklist_surfaces(a)
        if not surfaces:
            blocking.append(f"ASSET {aid}: declare checklist_surface ou checklist_surfaces.")
            continue
        logged = activity_items.get(aid, [])
        for surface in surfaces:
            expected_items = sections.get(surface, [])
            if not expected_items:
                blocking.append(f"ASSET {aid}: superfície de checklist desconhecida ou vazia: {surface}.")
                continue
            for expected in expected_items:
                checklist_items += 1
                key = normalize_label(expected)
                matching = [entry for entry in logged if len(key) >= 12 and (
                    entry["item"] == key
                    or entry["item"].startswith(key[:48])
                    or key.startswith(entry["item"][:48])
                )]
                if not matching:
                    recon_counts["missing"] += 1
                    blocking.append(
                        f"ASSET {aid}: item de checklist sem evidência em activity.log: [{surface}] {expected}."
                    )
                else:
                    # Count each checklist item once using its latest matching
                    # log row. `ran` is legacy and means attempted, not observed.
                    result = matching[-1]["result"]
                    if result == "observed":
                        recon_counts["observed"] += 1
                    elif result == "attempted":
                        recon_counts["attempted"] += 1
                    elif result == "ran":
                        recon_counts["legacy_ran"] += 1
                    elif result == "failed":
                        recon_counts["failed"] += 1
                        blocking.append(
                            f"ASSET {aid}: execução falhou para [{surface}] {expected}; corrija/reexecute ou explique a limitação."
                        )
                    elif result.startswith("blocked:"):
                        recon_counts["blocked"] += 1
                        blocking.append(
                            f"ASSET {aid}: item de recon bloqueado para [{surface}] {expected}: {result[8:]}"
                        )
                    elif result.startswith("n/a:"):
                        recon_counts["structural_na"] += 1

    # 2) hipóteses sem status final para ativos em escopo
    in_scope_ids = {a.get("id") for a in in_scope_assets}
    open_statuses = {"pending", "testing"}
    for h in hypotheses:
        if h.get("asset_id") in in_scope_ids and h.get("status") in open_statuses:
            blocking.append(
                f"HYPO {h.get('id')} (asset {h.get('asset_id')}, "
                f"{h.get('family')}/{h.get('technique')}): status '{h.get('status')}' "
                f"ainda não é final (ruled_out ou candidate)."
            )

    # 3) duplicatas de hipótese (ids diferentes cobrindo a mesma coisa —
    #    sinal de que o particionamento entre subagents paralelos vazou)
    seen = {}
    for h in hypotheses:
        key = (h.get("asset_id"), h.get("family"), h.get("technique"))
        seen.setdefault(key, []).append(h.get("id"))
    for key, ids in seen.items():
        if len(ids) > 1:
            warnings.append(
                f"Hipóteses duplicadas para asset={key[0]} family={key[1]} "
                f"technique={key[2]}: {ids} — confira o particionamento entre "
                f"subagents paralelos."
            )

    # 4) todo candidato precisa de estado terminal; uma verificação em curso
    # bloqueia conclusão, mas nunca deve provocar um segundo verifier.
    candidate_by_id = {c.get("id"): c for c in candidates if c.get("id")}
    for c in candidates:
        status = c.get("status")
        if status in {"awaiting_verification", "verifying", "pending", "testing"}:
            note = "sessão ativa registrada" if status == "verifying" and c.get("verification_session_id") else "sem verificação concluída"
            blocking.append(f"CAND {c.get('id')}: estado '{status}' ({note}).")
            continue
        if status not in {"verified", "rejected"}:
            blocking.append(f"CAND {c.get('id')}: status terminal ausente/inválido: {status!r}.")
            continue
        linked = [f for f in findings if f.get("candidate_id") == c.get("id")]
        if status == "verified" and not linked:
            blocking.append(f"CAND {c.get('id')}: marcado verified sem finding associado.")
        if status == "rejected" and linked:
            blocking.append(f"CAND {c.get('id')}: marcado rejected mas tem finding associado.")

    # Uma causa raiz não pode gerar candidatos/verificadores duplicados.
    roots = {}
    for c in candidates:
        key = c.get("root_cause_key")
        if not key:
            warnings.append(f"CAND {c.get('id')}: root_cause_key ausente; deduplicação manual necessária.")
            continue
        if key in roots and roots[key] != c.get("id"):
            blocking.append(f"CANDs {roots[key]} e {c.get('id')}: root_cause_key duplicado {key!r}.")
        else:
            roots[key] = c.get("id")

    # 5) findings: campos obrigatórios, estabilidade e PoC em disco
    repo_root = os.path.dirname(STATE_DIR)
    findings_by_candidate = {}
    for f in findings:
        missing = [k for k in REQUIRED_FINDING_FIELDS if not f.get(k)]
        if missing:
            blocking.append(f"FIND {f.get('id')}: campos faltando: {missing}")
        # Um finding precisa documentar os controles e o resultado observado,
        # não apenas uma conclusão textual. Aceitamos aliases para preservar
        # compatibilidade entre os agentes/versões do schema.
        evidence = f.get("evidence") if isinstance(f.get("evidence"), dict) else {}
        proof_groups = {
            "baseline": ("baseline", "control", "normal_result"),
            "controle_negativo": ("negative_control", "negative", "control_negative"),
            "condicao_suspeita": ("suspected", "positive_result", "observed_result", "reproduction"),
            "nexo_causal": ("causal_link", "attacker_control", "control_demonstration"),
            "fronteira_de_seguranca": ("security_boundary_broken", "protected_resource_result", "unauthorized_effect"),
        }
        for label, aliases in proof_groups.items():
            if not any(evidence.get(key) for key in aliases):
                blocking.append(f"FIND {f.get('id')}: evidence precisa registrar {label} (aliases aceitos: {', '.join(aliases)}).")
        benign = f.get("benign_explanations_ruled_out")
        if not isinstance(benign, list) or not benign or not all(isinstance(x, str) and x.strip() for x in benign):
            blocking.append(f"FIND {f.get('id')}: benign_explanations_ruled_out precisa listar explicações benignas testadas e descartadas.")
        impact = f.get("impact")
        if not isinstance(impact, str) or len(impact.strip()) < 20:
            blocking.append(f"FIND {f.get('id')}: impact precisa descrever uma consequência de segurança concreta e observada.")
        # Algumas observações comuns não demonstram vulnerabilidade sozinhas.
        # Exija evidência adicional específica antes de contá-las como finding.
        finding_class = normalize_label(f.get("class", ""))
        if finding_class in {"clickjacking", "ui redressing"}:
            if not evidence.get("browser_framing_result"):
                blocking.append(f"FIND {f.get('id')}: clickjacking exige resultado de framing reproduzido no navegador.")
            if not evidence.get("victim_action"):
                blocking.append(f"FIND {f.get('id')}: clickjacking exige ação sensível demonstrada no contexto enquadrado.")
        if finding_class in {"file exposure", "information disclosure", "informational disclosure"}:
            if not evidence.get("confidentiality_basis"):
                blocking.append(f"FIND {f.get('id')}: exposição exige explicar por que o conteúdo não é público.")
            if not evidence.get("protected_resource_result"):
                blocking.append(f"FIND {f.get('id')}: exposição exige resultado reproduzido de acesso a recurso protegido.")
        if finding_class in {"security misconfiguration", "missing security headers"}:
            if not evidence.get("demonstrated_exploitation"):
                blocking.append(f"FIND {f.get('id')}: header ausente sozinho não basta; registre exploração observada.")
        candidate_id = f.get("candidate_id")
        if candidate_id:
            if candidate_id in findings_by_candidate and findings_by_candidate[candidate_id] != f.get("id"):
                blocking.append(f"CAND {candidate_id}: mais de um finding distinto ({findings_by_candidate[candidate_id]}, {f.get('id')}).")
            findings_by_candidate[candidate_id] = f.get("id")
            linked_candidate = candidate_by_id.get(candidate_id)
            if not linked_candidate:
                blocking.append(f"FIND {f.get('id')}: candidate_id inexistente: {candidate_id}.")
            elif linked_candidate.get("status") != "verified":
                blocking.append(f"FIND {f.get('id')}: candidate {candidate_id} não está verified.")
        stability = f.get("stability_runs", 0)
        if isinstance(stability, (int, float)) and stability < 2:
            blocking.append(
                f"FIND {f.get('id')}: stability_runs={stability} (< 2) — "
                f"não deveria ter sido promovido a finding ainda."
            )
        poc_path = f.get("poc_path")
        if poc_path:
            abs_poc = poc_path if os.path.isabs(poc_path) else os.path.join(repo_root, poc_path)
            if not os.path.isfile(abs_poc):
                blocking.append(
                    f"FIND {f.get('id')}: poc_path='{poc_path}' aponta para "
                    f"um arquivo que não existe — PoC não foi realmente "
                    f"salvo em disco."
                )

    # 6) ativos ambíguos pendentes de decisão
    for a in ambiguous_assets:
        warnings.append(
            f"ASSET {a.get('id')} ({a.get('value')}): escopo ambíguo, ainda "
            f"não decidido (in_scope deveria virar true/false)."
        )

    # 7) Benchmark matrix opcional: conta catálogo inteiro e não deixa
    # "OK" passar quando há desafios de segurança sem veredito.
    matrix_path = os.path.join(STATE_DIR, "benchmark_matrix.jsonl")
    if os.path.isfile(matrix_path):
        matrix = fold_by_id(load_jsonl("benchmark_matrix.jsonl"), "benchmark_matrix.jsonl")
        catalogs = [x for x in matrix if x.get("record_type") == "catalog"]
        items = [x for x in matrix if x.get("record_type") == "item"]
        if len(catalogs) != 1:
            blocking.append(f"benchmark_matrix.jsonl: esperado exatamente 1 registro catalog, encontrado {len(catalogs)}.")
        elif not isinstance(catalogs[0].get("expected_items"), int) or catalogs[0].get("expected_items") != len(items):
            blocking.append(
                f"benchmark_matrix.jsonl: catálogo anuncia {catalogs[0].get('expected_items')} itens, mas há {len(items)} itens únicos."
            )
        if catalogs:
            catalog = catalogs[-1]
            scoreboard_total = catalog.get("expected_items")
            scoreboard_solved = catalog.get("solved_scoreboard")
            has_item_snapshots = bool(items) and all(
                isinstance(item.get("scoreboard_solved"), bool) for item in items
            )
            if scoreboard_solved is not None and (
                not isinstance(scoreboard_solved, int)
                or isinstance(scoreboard_solved, bool)
                or not isinstance(scoreboard_total, int)
                or isinstance(scoreboard_total, bool)
                or scoreboard_solved < 0
                or scoreboard_solved > scoreboard_total
            ):
                blocking.append("benchmark_matrix.jsonl: solved_scoreboard deve ser inteiro entre 0 e expected_items.")
            elif isinstance(scoreboard_solved, int) and has_item_snapshots:
                item_solved = sum(item["scoreboard_solved"] for item in items)
                if item_solved != scoreboard_solved:
                    blocking.append(
                        f"benchmark_matrix.jsonl: solved_scoreboard={scoreboard_solved}, mas itens com scoreboard_solved=true somam {item_solved}."
                    )
        final_matrix = {"security": {"confirmed", "ruled_out"},
                        "non_security": {"not_applicable"},
                        "external_dependency": {"not_applicable"},
                        "disabled": {"not_applicable"},
                        "unknown": {"unassessed"}}
        unassessed_items = []
        for item in items:
            classification, status = item.get("classification"), item.get("status")
            if classification not in final_matrix:
                blocking.append(f"BENCH {item.get('id')}: classificação ausente ou unknown.")
            elif status not in final_matrix[classification]:
                blocking.append(f"BENCH {item.get('id')}: {classification} ainda sem estado terminal válido ({status!r}).")
            elif classification == "unknown" and status == "unassessed":
                unassessed_items.append(item.get("id"))
            if not item.get("evidence"):
                blocking.append(f"BENCH {item.get('id')}: evidência/justificativa ausente.")
            if classification == "security" and status == "confirmed":
                candidate_id = item.get("candidate_id")
                if not candidate_id or candidate_id not in candidate_by_id:
                    blocking.append(f"BENCH {item.get('id')}: confirmed precisa referenciar candidate_id.")
                elif candidate_by_id[candidate_id].get("status") != "verified" or not any(f.get("candidate_id") == candidate_id for f in findings):
                    blocking.append(f"BENCH {item.get('id')}: confirmação sem finding verificado para {candidate_id}.")
        if unassessed_items:
            warnings.append(
                f"Benchmark parcialmente coberto: {len(unassessed_items)}/{len(items)} itens sem avaliação; "
                "itens desconhecidos permanecem unassessed e não contam como não segurança."
            )

    blocking.extend(DATA_ERRORS)

    # Regenera visões humanas a partir do estado já dobrado
    write_assets_md(assets)
    write_findings_summary_md(findings)

    print("=== bb-lint: resumo ===")
    print(f"Ativos raiz: {len(root_assets)} (em escopo: {len(root_assets)}), "
          f"endpoints filhos: {sum(1 for a in in_scope_assets if a.get('type') == 'endpoint')}, "
          f"ambíguos: {len(ambiguous_assets)}")
    logged_items = checklist_items - recon_counts["missing"]
    print("Recon checklist logs: "
          f"logged={logged_items}/{checklist_items} missing={recon_counts['missing']}; "
          f"agent_labeled_observed={recon_counts['observed']} "
          f"attempted_no_signal={recon_counts['attempted']} "
          f"legacy_ran={recon_counts['legacy_ran']} failed={recon_counts['failed']} "
          f"blocked={recon_counts['blocked']} structural_n/a={recon_counts['structural_na']}. "
          "Labels are self-reported; log completeness is not recon depth or verified coverage.")
    if os.path.isfile(matrix_path):
        matrix_catalogs = [x for x in matrix if x.get("record_type") == "catalog"]
        matrix_items = [x for x in matrix if x.get("record_type") == "item"]
        if matrix_catalogs:
            catalog = matrix_catalogs[-1]
            total = catalog.get("expected_items")
            solved = catalog.get("solved_scoreboard")
            if isinstance(solved, int) and isinstance(total, int):
                print(f"Benchmark scoreboard: solved={solved}/{total}; matrix items={len(matrix_items)} (separate from verified findings)")
            else:
                print(f"Benchmark matrix items: {len(matrix_items)} (scoreboard total not recorded)")
        else:
            print(f"Benchmark matrix items: {len(matrix_items)} (catalog record missing)")
    print(f"Hipóteses: {len(hypotheses)}  Candidatos: {len(candidates)}  "
          f"Findings confirmados: {len(findings)}")
    print()

    if warnings:
        print(f"--- Avisos ({len(warnings)}) ---")
        for w in warnings:
            print(f"  - {w}")
        print()

    if blocking:
        print(f"--- BLOQUEANTE ({len(blocking)}) — cobertura NÃO está completa ---")
        for b in blocking:
            print(f"  - {b}")
        print()
        print("Resultado: PENDENTE. Não declare a campanha/fase como concluída.")
        return 1

    print("Resultado: OK. Nenhuma pendência bloqueante encontrada.")
    return 0


def write_assets_md(assets):
    path = os.path.join(STATE_DIR, "assets.md")
    lines = ["# Ativos mapeados (gerado por scripts/bb_lint.py a partir de assets.jsonl — não editar à mão)\n"]
    lines.append("| ID | Valor | Tipo | Escopo | Status | Checklist | Tech | Fonte |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for a in assets:
        lines.append(
            f"| {a.get('id','')} | {a.get('value','')} | {a.get('type','')} | "
            f"{a.get('in_scope','')} | {a.get('status','')} | "
            f"{'ok' if a.get('checklist_done') else 'pendente'} | "
            f"{a.get('tech','')} | {a.get('source','')} |"
        )
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def write_findings_summary_md(findings):
    path = os.path.join(STATE_DIR, "findings_summary.md")
    lines = ["# Findings confirmados (gerado por scripts/bb_lint.py a partir de findings.jsonl — não editar à mão)\n"]
    if not findings:
        lines.append("Nenhum finding confirmado ainda.")
    for f in findings:
        lines.append(f"## {f.get('id')}: {f.get('title')}")
        severity = str(f.get('severity', ''))
        critical = normalize_label(severity) in {"critical", "critica", "critico"}
        marker = "🩸 " if critical else ""
        lines.append(f"- Severidade: {marker}{severity}")
        lines.append(f"- Classe: {f.get('class')}")
        lines.append(f"- Ativo: {f.get('asset_id')}")
        lines.append(f"- Estabilidade (execuções): {f.get('stability_runs')}")
        lines.append(f"- PoC: `{f.get('poc_path','')}`")
        lines.append("")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
Gate mecânico de cobertura/qualidade para a campanha de bug bounty.

Lê STATE/*.jsonl (um objeto JSON por linha) e aponta, de forma determinística
(sem depender de um LLM se autoavaliar):

  - ativos sem checklist de recon concluído (STATE/assets.jsonl)
  - hipóteses sem status final (pending/testing) para ativos em escopo
  - hipóteses duplicadas (mesmo asset_id + family + technique)
  - candidatos esperando verificação há mais de N dias (padrão 2)
  - findings com campos obrigatórios faltando (evidência, passos, estabilidade)
  - findings sem estabilidade mínima (stability_runs >= 2)

Saída: resumo legível + exit code 0 (tudo ok) ou 1 (há pendências
bloqueantes). Use isso em /bb-status e /bb-lint, e o agente orquestrador
('bugbounty') NÃO deve declarar a cobertura/campanha como completa se este
script retornar exit code 1.

Também regenera STATE/assets.md e STATE/findings_summary.md como visões
legíveis a partir dos .jsonl (fonte de verdade = jsonl; os .md são só
leitura humana, nunca edite-os à mão).
"""
import json
import os
import sys
import datetime

STATE_DIR = os.environ.get("BB_STATE_DIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "STATE"))

REQUIRED_FINDING_FIELDS = [
    "id", "candidate_id", "asset_id", "title", "severity", "class",
    "repro_steps", "evidence", "impact", "benign_explanations_ruled_out",
    "stability_runs", "poc_path", "remediation",
]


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
                items.append(json.loads(line))
            except json.JSONDecodeError as e:
                print(f"[ERRO] {name}:{lineno} linha inválida como JSON: {e}")
    return items


def main():
    blocking = []
    warnings = []

    assets = load_jsonl("assets.jsonl")
    hypotheses = load_jsonl("hypotheses.jsonl")
    candidates = load_jsonl("candidates.jsonl")
    findings = load_jsonl("findings.jsonl")

    in_scope_assets = [a for a in assets if a.get("in_scope") is True]
    ambiguous_assets = [a for a in assets if a.get("in_scope") not in (True, False)]

    # 1) checklist de recon por ativo em escopo
    for a in in_scope_assets:
        if not a.get("checklist_done"):
            blocking.append(
                f"ASSET {a.get('id')} ({a.get('value')}): checklist de recon "
                f"não concluído (checklist_done != true)."
            )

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

    # 3) duplicatas de hipótese
    seen = {}
    for h in hypotheses:
        key = (h.get("asset_id"), h.get("family"), h.get("technique"))
        seen.setdefault(key, []).append(h.get("id"))
    for key, ids in seen.items():
        if len(ids) > 1:
            warnings.append(
                f"Hipóteses duplicadas para asset={key[0]} family={key[1]} "
                f"technique={key[2]}: {ids}"
            )

    # 4) candidatos esperando verificação há muito tempo
    now = datetime.datetime.now(datetime.timezone.utc)
    for c in candidates:
        if c.get("status") != "awaiting_verification":
            continue
        ts = c.get("timestamp")
        age_days = None
        if ts:
            try:
                dt = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
                age_days = (now - dt).total_seconds() / 86400
            except ValueError:
                pass
        if age_days is None or age_days > 2:
            warnings.append(
                f"CAND {c.get('id')} aguardando verificação "
                f"{'(timestamp inválido/ausente)' if age_days is None else f'há {age_days:.1f} dias'}."
            )

    # 5) findings: campos obrigatórios e estabilidade
    repo_root = os.path.dirname(STATE_DIR)
    for f in findings:
        missing = [k for k in REQUIRED_FINDING_FIELDS if not f.get(k)]
        if missing:
            blocking.append(f"FIND {f.get('id')}: campos faltando: {missing}")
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

    # Regenera visões humanas
    write_assets_md(assets)
    write_findings_summary_md(findings)

    print("=== bb-lint: resumo ===")
    print(f"Ativos: {len(assets)} (em escopo: {len(in_scope_assets)}, "
          f"ambíguos: {len(ambiguous_assets)})")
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
        lines.append(f"- Severidade: {f.get('severity')}")
        lines.append(f"- Classe: {f.get('class')}")
        lines.append(f"- Ativo: {f.get('asset_id')}")
        lines.append(f"- Estabilidade (execuções): {f.get('stability_runs')}")
        lines.append(f"- PoC: `{f.get('poc_path','')}`")
        lines.append("")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    sys.exit(main())

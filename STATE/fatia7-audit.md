# Fatia 7 v5 — audit

Campanha: `campaigns/fatia7-v5-verified/0123b308-f22b-419f-a6a4-50694c50d48b`.

Audit inicial SQLite-only (sem inventário) retornou exit 0 e `status=incomplete`, sem `jsonl_inventory_unavailable`; observou `browser.artifacts=5`, `valid_artifacts=5`, `client_confirmed=1`, `issues=[]`. Isso é correto como incompleto, não um audit limpo de cobertura.

Depois foi acrescentado inventário mínimo e inputs de relatório, mas audit retornou exit 1 `status=discrepancies`, `issues=["finding_count_mismatch"]`: o SQLite contém 1 finding `CLIENT_CONFIRMED`, enquanto o formato externo `findings.jsonl` e as ligações de candidate/review exigidas pelo audit não estão presentes. Não fabricar esses registros para remover o alerta. O arquivo sem input inicial teve erro preciso `FileNotFoundError`, exit 2; correção do teste SQLite-only ajustou wrapper para preservar source/status e teste focal passou.

Resultado: gate 8 PARCIAL. O audit reconhece artifacts e confirmação, sem `jsonl_inventory_unavailable`, mas não fica limpo na campanha com finding porque o contrato de findings JSONL/review ainda não foi integrado ao `confirm`.
## v6c — audit reconciliado
A causa era semântica/controle de fluxo em `scripts/audit_report.py`: contagem SQLite runtime (`snapshot["findings"]`) foi comparada com confirmações externas verificadas em `findings.jsonl`; quando o JSONL estava ausente, a ausência de etapa de review podia cair no mismatch em vez de ficar apenas incompleta. O audit agora trata ausência como `review_jsonl_missing` / `review_stage=incomplete_review_jsonl_absent`, com `status=incomplete`, e mantém mismatch de contagem/IDs quando existe JSONL órfão ou divergente. Testes em `scripts/test_audit_report.py`: sem JSONL → incomplete; coerente → sem mismatch; órfão → discrepancy. Audit da campanha v5: exit 0, status `incomplete`, findings SQLite=1, reported confirmations=0, JSONL review ausente; issues vazias. Não declarado complete porque cobertura/review não reconciliados. Evidência de execução: comando `python3 scripts/audit_report.py <campanha v5>`, SHA/saída não embutidos; resultado validado em 2026-12-28.

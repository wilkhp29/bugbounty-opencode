# Fatia 8c — findings no SQLite + audit sem bloqueio

Data: 2026-12-28. Campanha: `campaigns/fatia8-hunt-live4/64a36c12-adf9-4057-815d-51bb86c22415`.

- `hunt --classes xss,bola --max-steps 8` (2 principals verificados, tokens em env): exit 0.
- SQLite após run: hypotheses=4, capabilities=2, objects=2, findings=2, verification_runs=4, chain_edges=0.
- Findings: `Bola` high em `/api/Users/1`; `Xss` medium em `/search?q=x`.
- Audit inicial: `EXIT=1`, `issues=["shared_file_permissions"]` (arquivos 664/644 criados pelo runtime).
- Após `chmod 700` no dir e `600` nos arquivos: audit `EXIT=0`, `issues=[]`, `status=incomplete`, `review_stage=incomplete_review_jsonl_absent`, `findings=2`.
- Conclusão: 8a/8b/8c provados; falta (a) runtime apertar permissões na origem, (b) export `findings.jsonl`/proof para `status=complete`, (c) chain planner para `chain_edges`.

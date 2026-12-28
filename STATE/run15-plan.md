# Run 15 — plano e auditoria

Path check: OK, registrado em `STATE/path-check.md`; workspace correto. Arquivos herdados Run 14 (relatório, identidades, scoreboard e SCOPE/LAB_AUTHORIZATIONS) foram lidos.

Auditoria: `scripts/run8_engine.py` define credenciais fixas para A/B, usa `STATE=/tmp/opencode/run8`, guarda tokens na instância e seu `main()` registra/loga contas e provisiona objetos antes do loop; não é reutilizado no Run 15. Decisão: criar helper independente `scripts/bb_session.py`, sem persistência de credenciais, estado dentro de `STATE/`, requisições síncronas serializadas e evidência com `EvidenceRecorder`.

Invariantes confirmados no código: `bb_evidence.py` sanitiza e grava 0600 no ato; `bb_finding.confirm_differential` implementa verdicts; `bb_loop.py` declara `execute_via_gate` para browse e importa `bb_context`/RAG. O runner HTTP novo não chamará browse. Antes de classificar algo confirmed, exigir validação class-specific do evidence contract. Anti-overfit: scoreboard somente antes/depois targeted/scored e pós-run blind. Sanitização antes de RAG/provider. Compactação: ledger mínimo e summaries, sem corpos.

Ordem: implementar helper + testes unitários sem tráfego; wiring/bypass local; runner targeted serial com duas contas novas e posse de canário. Provider não será chamado sem inventário validado. Scored/blind somente se restar tempo e o executor puder respeitar Evidence contract e separação de scoreboard. Budget operacional targeted <=300 requests/15m; nenhum teste destrutivo em objeto preexistente.

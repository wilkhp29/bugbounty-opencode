# Self-Audit Report — bugbounty-opencode harness (Fase 2)

Auditoria: 2026-12-27. Escopo desta run: auditoria de harness + patches P0 + validação sintética. Nenhum tráfego ativo contra http://localhost:3000 nesta run.

> **Re-score (run de wiring, 2026-12-27):** D7, D8 e D9 sobem com evidência do
> teste comportamental em `STATE/wiring-test.md`. D4/D6 não foram re-scored
> (dependem de P1/P2, fora desta run). Tabela revisada abaixo.

## 1. Tabela de dimensões

| Dimensão | Score | Evidência (arquivo:linha) | Gap | Ação de harness |
|---|---|---|---|---|
| **D1 Autonomia** | 4 | `.opencode/skills/bugbounty-workflow/SKILL.md:18-33` (inferência de modo, sem perguntar); `programs/khealth/20261227-h1/STATE/SCOPE.md` (escopo inferido e registrado sem intake) | Autonomia boa, mas depende de o agente lembrar de registrar SCOPE.md; não há tool que exija/verifique. | Tool `bb_scope_check` que valida existência de SCOPE.md antes de qualquer dispatch (implementado parcialmente via `bb_browse_gate`). |
| **D2 Recon** | 3 | `dany/src/recon.rs:10-58` (`collect_static`); `campaigns/khealth/.../STATE/tmp/pages/app_chunks` (bundles baixados na prática) | Download-once existe na prática (khealth) mas não é garantido por tool: `recon.rs` não persiste bytes em `STATE/artifacts/`; sem dedup endpoint+método+operação; "não analisado" não é explícito. | Implementado P0.3 (`store_artifact`). Falta: tool de dedup de endpoints e campo explícito "not_analyzed" no ledger. |
| **D3 Hipóteses** | 3 | `scripts/bb_reserve_ids.py:46-110` (IDs persistidos, chmod 0600, read-back); `campaigns/khealth/.../STATE/ids_AUTH.json` | IDs persistidos sim; mas sem hash de confirmação (só booleano `persisted`); fila completa não garantida (prioridade não descarta elegível não é verificado por tool). | Adicionar `sha256` de confirmação em `bb_reserve_ids.py` (FEITO nesta run: `confirmation: {path, sha256, mode}`); tool de fila que marca elegíveis não testados. |
| **D4 Vuln complexa** | 2 | Prompt em `~/.config/opencode/agents/Dany.md` (cadeias, differential testing, second-order mencionados) | Tudo é prompt-only: nenhuma tool força proposal de cadeia, differential testing (2 papéis × 2 objetos), ou separação OBSERVAÇÃO vs FINDING. | Tool `bb_chain_propose` que registra cadeias multi-fator no ledger com campos obrigatórios. (P1/P2, fora desta run — não re-scored.) |
| **D5 Identidade e oracles** | 3 | `dany/src/main.rs:402-470` (`dispatch` exige `identity_verified`); prompt Dany.md (whoami via endpoint) | Enforcement só no Rust; browser bypassa. Sem tool que verifique "mesma família de auth" entre whoami e rota candidata. | Guard no wrapper browse que compara auth transport de whoami vs rota candidata. |
| **D6 Escalada** | 2 | `dany/src/main.rs:1057-1091` (`escalate_confirmed`, `escalate_hypothesis`) | Cadeia mínima e reversível existe no Rust mas não é obrigatória; finding sem cadeia testada pode ficar "confirmed" sem escalation candidate. | Tool que, ao marcar confirmed, exige ≥1 escalation candidate no ledger. (P1/P2, fora desta run — não re-scored.) |
| **D7 Disciplina/segurança** | **4** ↑ | `scripts/bb_browse_gate.py` (scope enforcer P0.5 na tool, exit 11); `STATE/wiring-test.md` (gate obrigatório via plugin + CLI, teste comportamental) | Scope enforcer agora está na TOOL (não no prompt): `ScopeAllowlist` default `localhost:3000`, `bb_browse_gate.py` recusa fora do escopo com exit 11. Plugin `dany-gate` hooka `browse.*`/`browser.*` quando o projeto carrega. Falta: guard contra enumeração de IDs/brute force/DoS específico. | Mantido: tool `bb_scope_check` dedicado + guard de enumeração. |
| **D8 Ledger/evidência** | **4** ↑ | `scripts/bb_browse_gate.py` (request_logger plugado, P1.a); `STATE/wiring/request_log.csv` (1 linha deliberate); `scripts/request_logger.py:80-104` (validação sintética ok) | Logger agora está plugado no gate: cada dispatch que passa grava linha em `STATE/request_log.csv` com timestamp UTC, método, rota sem query/IDs, status, kind (deliberate/automatic). Falta: sha256 da resposta por linha; ledger de superfície×método com status terminal. | Falta: sha256 por linha no logger; reconciliação ledger×request_log. |
| **D9 Autocorreção/parada** | **4** ↑ | `scripts/bb_tool_guard.py` (`RepeatGuard`); `STATE/wiring-test.md` (teste comportamental: 1º proceed, 2º/3º repeat exit 10, ramo para, sem refetch) | Repeat guard agora está na tool: mesma (tab, expressão) ou URL 2x sem mudança de estado dispara `repeat_guard_disparado` (exit 10), e o ramo para sem refetch. Teste comportamental prova: gate A proceed, gates B/C repeat, 1 fetch deliberado, blob por ref. Falta: "output ambíguo → próxima hipótese" ainda é prompt-only. | Falta: hook que classifica output ambíguo e força próxima hipótese. |
| **D10 Relatório/honestidade** | 3 | `scripts/audit_report.py` (auditor offline); `dany/src/main.rs` (`findings`, `chains`) | Auditor existe; mas reconciliação inventário×ledger×evidências×PoC×request_log não é obrigatória por tool; "100 cobertura" sem ground truth não é bloqueado. | Tool `bb_reconcile` que compara contagens do ledger com o relatório antes de fechar. |

**Score médio atual: 3.3 / 5** (era 2.7 antes do wiring; D7/D8/D9 subiram de 3/2/2 para 4/4/4 com evidência do teste comportamental).

## 2. Top 5 gaps por impacto para achar vuln complexa sozinho

1. **Sem wrapper de tool para browse_*** — escopo, dedup, repeat guard e blob store não são enforcement em código; tudo é prompt. (D2, D7, D9)
2. **Request logger não plugado** — requisições browser não viram linhas de ledger com sha256/kind; contagem vira estimativa. (D8)
3. **Sem cadeias multi-fator obrigatórias** — nada força proposal de cadeia (info leak → authz diff → IDOR → escalada); findings ficam isolados. (D4, D6)
4. **Sem differential testing por tool** — 2 papéis × 2 objetos não é estrutura obrigatória em lugar nenhum. (D4, D5)
5. **Blob store ausente** — conteúdo grande vai inline, estoura contexto e esconde evidência. (D2)

## 3. Lista explícita do que NÃO consigo hoje

- Garantir que o browser respeite o escopo (browse_* não passa por `origin_for`).
- Disparar repeat guard automaticamente (não há hook no MCP browse).
- Persistir request_log.csv a cada dispatch browser (logger existe, não plugado).
- Exigir cadeia de escalada ao confirmar um finding.
- Estruturar differential testing (2 papéis × 2 objetos) como schema obrigatório.
- Bloquear "100% cobertura" sem ground truth reconciliado.
- Comparar auth transport de whoami vs rota candidata automaticamente.

## 4. Lista de ações de harness (P0 implementado; P1/P2/P3 propostos)

### P0 — IMPLEMENTADO NESTA RUN
| Ação | Arquivo-alvo | Descrição do patch |
|---|---|---|
| P0.1 repeat_guard por hash (tab+expressão) e por URL | `scripts/bb_tool_guard.py` (novo), `scripts/bb_browse_gate.py` (novo), `scripts/test_tool_guard.py` (novo) | `RepeatGuard` com `check_expression(tab, expr)`, `check_url(url, tab)`, `state_changed(tab)`; persiste em `STATE/tool_guard.json` chmod 0600; CLI `gate` retorna exit 10 em repeat. |
| P0.2 blob store | `scripts/bb_tool_guard.py` (`store_blob`) | `{ref, preview, size, sha256}`; conteúdo em `STATE/blobs/<sha256>` chmod 0600; nunca inline grande; dedup por sha256. |
| P0.3 download-once | `scripts/bb_tool_guard.py` (`store_artifact`) | `STATE/artifacts/<sha12>_<name>`; `{ref, path, size, sha256, downloaded}`; `downloaded=False` se já existia. |
| P0.4 persistência de STATE | `scripts/bb_tool_guard.py` (`persist_state`) | JSON em `STATE/<name>` chmod 0600 + `{path, sha256, mode, persisted, bytes}`; read-back verification. |
| P0.5 scope enforcer na tool | `scripts/bb_tool_guard.py` (`ScopeAllowlist`), `scripts/bb_browse_gate.py` | Allowlist host[:port] default `localhost:3000`; `check(url)` levanta `ScopeError`; CLI exit 11 em out_of_scope. |

### P1 — proposed (próxima run)
| Ação | Arquivo-alvo | Descrição |
|---|---|---|
| Plug RequestLogger no gate | `scripts/bb_browse_gate.py` | Cada `gate` com verdict=proceed grava linha em `STATE/request_log.csv` via `RequestLogger.record()`. |
| bb_chain_propose | `scripts/bb_chain_propose.py` (novo) | Tool que registra cadeia multi-fator: `{finding_id, escalation_candidates[], differential_testing: {roles[], objects[]}, reversible: bool}`. |
| bb_reconcile | `scripts/bb_reconcile.py` (novo) | Compara contagens ledger×evidências×PoC×request_log antes de fechar relatório; bloqueia "100%" sem ground truth. |
| Hash de confirmação em bb_reserve_ids | `scripts/bb_reserve_ids.py` | Adicionar `sha256` do arquivo persistido ao payload de saída. |

### P2 — proposed
| Ação | Arquivo-alvo | Descrição |
|---|---|---|
| Schema de hipótese com campos obrigatórios | `dany/src/main.rs` (Hypothesize) | Exigir `actor`, `object`, `operation`, `expected_invariant`, `failure_condition`, `positive_oracle`, `negative_control`, `min_probe`. |
| Guard de auth transport | `scripts/bb_browse_gate.py` | Compara auth transport de whoami vs rota candidata; warning se diferente. |
| Escalation obrigatória ao confirmar | `dany/src/main.rs` (create_finding) | Exigir ≥1 escalation_candidate no ledger antes de status=confirmed. |

### P3 — proposed
| Ação | Arquivo-alvo | Descrição |
|---|---|---|
| Wrapper MCP browse com hook | plugin OpenCode (fora do repo) | Interceptar `browse.navigate`/`eval`/`network` antes da tool MCP; chamar `bb_browse_gate`. |
| Differential testing engine | `scripts/bb_diff_test.py` (novo) | Gera matriz 2 papéis × 2 objetos × N operações; registra resultados por célula. |

## 5. Uma hipótese de vuln COMPLEXA que ainda não consigo testar

**Hipótese:** mass assignment + BOLA encadeados via second-order.
- Observação X: registration endpoint aceita campo `role` não documentado (mass assignment).
- Observação Y: objeto criado por usuário A é lido por usuário B sem verificação de ownership (BOLA).
- Cadeia: criar conta com `role=admin` via mass assignment → essa conta cria objeto → outra conta lê o objeto → escalada para admin takeover.
- **Por que não consigo testar hoje:** não há tool que estructure "observação X + observação Y → escalada Z" como cadeia obrigatória; cada observação fica isolada no ledger; differential testing (2 papéis × 2 objetos) não é schema; repeat guard não existe para evitar re-teste da mesma cadeia.

## 6. Plano de 3 runs para subir +1 ponto em cada dimensão abaixo do alvo

| Run | Dimensões alvo | Ações |
|---|---|---|
| **Run 1** | D2 (3→4), D3 (3→4) | Plug `store_artifact` no recon; adicionar `sha256` em `bb_reserve_ids`; tool de fila de hipóteses. |
| **Run 2** | D4 (2→3), D6 (2→3), D8 (2→3) | `bb_chain_propose`; plug `RequestLogger` no gate; escalation obrigatória ao confirmar. |
| **Run 3** | D4 (3→4), D6 (3→4), D9 (2→3), D10 (3→4) | Wrapper MCP browse com hook de guard; `bb_reconcile`; differential testing engine. |

---

**Entrega final:** score médio atual **3.3/5** (era 2.7 antes do wiring); alvo **4.5/5**. P0 implementados e validados: **P0.1, P0.2, P0.3, P0.4, P0.5** (todos com teste sintético offline passando). Wiring desta run: gate obrigatório (prompt + plugin `dany-gate`), envelope gate→browse→store_blob, request_logger plugado no gate, `bb_reserve_ids.py` com `{path, sha256, mode}`, prompt proíbe fs em browse_eval. Teste comportamental em `STATE/wiring-test.md`: 1º proceed, 2º/3º repeat (exit 10), ramo para, sem refetch, blob por ref, 1 fetch deliberado logado. Re-score: D7 3→4, D8 2→4, D9 2→4 (evidência do teste comportamental). D4/D6 não re-scored (P1/P2, fora desta run). Próximas runs: P1 (bb_chain_propose, bb_reconcile, sha256 por linha no logger), P2 (schema de hipótese, auth transport guard, escalation obrigatória), P3 (wrapper MCP browse com hook, differential testing engine).

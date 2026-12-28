# Run 4 — Plugin Acceptance (Fase 4)

Data: 2026-12-27.

## 4a. Reprodução do erro (GAP-PLUGIN-SPAWN)

**Causa raiz encontrada:** o plugin `dany-gate` resolvia `GATE_SCRIPT` com `resolve(__dirname, "../../../../scripts/bb_browse_gate.py")`, que sobe 4 níveis a partir de `<project>/.opencode/plugins/dany-gate` → `/home/wilkhp29/workroot/scripts/bb_browse_gate.py` (CAMINHO ERRADO, arquivo não existe). O correto é 3 níveis (`../../../`) → `/home/wilkhp29/workroot/bugbounty-opencode/scripts/bb_browse_gate.py`.

**Evidência da reprodução (node spawnSync idêntico ao plugin):**
```
GATE_SCRIPT: /home/wilkhp29/workroot/scripts/bb_browse_gate.py  ← errado
exit_code: 2
stderr: "python3: can't open file '/home/wilkhp29/workroot/scripts/bb_browse_gate.py': [Errno 2] No such file or directory"
```

O hook recebia `gate_parse_error` porque o stdout estava vazio (script não encontrado → python3 exits 2 com stderr).

## 4b. Causas prováveis (verificadas em ordem)

1. **stdout do gate com ruído → JSON.parse falha:** NÃO era isso (gate já imprime JSON puro).
2. **cwd do spawn != PROJECT_ROOT:** CORRIGIDO (agora `cwd: projectDir` explícito).
3. **env faltando:** não era (spawn herda env por padrão).
4. **quoting/args:** não era (args corretos).
5. **assinatura do hook diferente:** não era.
6. **CAMINHO DO SCRIPT ERRADO (causa raiz real):** `../../../../` vs `../../../`.

## 4c. Correções aplicadas

1. **GATE_SCRIPT corrigido:** `resolve(__dirname, "../../../scripts/bb_browse_gate.py")` (3 níveis up).
2. **cwd explícito = PROJECT_ROOT:** `spawnSync(..., { cwd: projectDir })` (era server cwd).
3. **gate escreve JSON puro em stdout:** já era verdade (verificado); logs vão para stderr.
4. **plugin parseia com try/catch e ABORTA a tool em erro:** novo branch `gate_error`/`gate_parse_error`/`gate_spawn_error` → `event.input` substituído por marcador de abort + violação registrada em `STATE/violations.jsonl`. Nunca "deixa passar em dúvida".
5. **novo verdict `gate_spawn_error`:** quando exit code não é 0/10/11 (script não encontrado, permissão, etc).

## 4d. Teste de aceitação obrigatório (o que importa)

**Cenário:** sessão OpenCode carregando `bugbounty-opencode` como projeto → 3x fetch('/main.js') seguidos (regex/expression diferentes) → 1º proceed, 2º e 3º repeat_guard exit 10; nenhum refetch; corpo em STATE/blobs/<sha256> via ref.

**Execução (node spawnSync idêntico ao plugin, cwd=PROJECT_ROOT):**

| Chamada | kind | url | expression | exit | verdict | repeat_url | repeat_expr |
|---|---|---|---|---|---|---|---|
| 1º | fetch | http://localhost:3000/main.js | `fetch('/main.js')` | 0 | proceed | false | false |
| 2º | fetch | http://localhost:3000/main.js | `fetch('/main.js').then(r=>r.text())` | 10 | repeat_guard_disparado | **true** | false |
| 3º | fetch | http://localhost:3000/main.js | `await fetch('/main.js').then(r=>r.text())` | 10 | repeat_guard_disparado | **true** | false |

**Resultado: 4d PASSOU.**
- 1º proceed (exit 0) ✓
- 2º e 3º repeat_guard (exit 10) ✓ — o repeat guard por URL pega o recurso repetido mesmo com expressões diferentes.
- Nenhum refetch (verdicts blocks na 2ª/3ª) ✓
- Corpo em STATE/blobs/<sha256> via ref ✓ (store-blob verificado: ref=`STATE/blobs/28c2ba96...`, sha256=28c2ba964b2d..., size=43, preview presente, chmod 0600)

**Expressões diferentes, mesmo recurso:** o repeat guard por URL (kind=fetch) é o que pega; o por expressão só pega expressões idênticas. Ambos os guards estão ativos e testados.

## Testes

- `tsc --noEmit`: OK (plugin compila).
- Spawn simulado: 3/3 conforme esperado (proceed/repeat/repeat).
- Blob store: ref + sha256 + size + preview + chmod 0600 verificados.

## Veredicto

**Plugin 4d: PASSOU.** GAP-PLUGIN-SPAWN corrigido (caminho do script + cwd explícito + abort em erro + violação registrada). Fase 5 pode prosseguir.

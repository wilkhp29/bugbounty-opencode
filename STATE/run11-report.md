# Run 11 — Oráculo semântico, browser/CSRF, LLM, reexecução

**Data:** 2026-12-28. **Alvo:** laboratório Juice Shop local `http://localhost:3000`.

## 1. Revisão dos 17 confirmed do Run 10

A revisão inicial 4/17 foi invalidada: o ledger histórico tinha descrições e status/corpos resumidos, mas não preservou diferencial pareado, owner/campo privado nem comprovação de invariante. Termos como “duplicate”, “pattern-derived” ou “cross-user” não constituem prova. Resultado auditável:

- **0/17 real_vulnerability demonstrada**;
- **3/17 public_by_design provisórios** (Complaints; nenhuma prova de campo privado);
- **14/17 oracle_too_weak**;
- Precisão semântica histórica comprovável: **0/17 = 0%**.

Os 17 passam a candidates/NA até reexecução. Tabela por ID e evidência disponível em `STATE/semantic-review-17.md`. Não é conclusão de ausência de vulnerabilidades; é a conclusão de que a prova armazenada não suporta as confirmações anteriores.

## 2. Oráculos por classe

Alterado `scripts/bb_finding.py`:

- sensitive_data: endpoint/palavras de surface pública nunca confirmam; uma diferença 200/401 sozinha não basta para elevar semanticamente dado privado.
- compose: exige efeito pareado observável e sink explícito; “duas observações benignas” fica candidate.
- business_logic: exige evidência pareada e invariante explícita; aceitação 2xx genérica fica candidate.
- mass_assignment: exige mudança privilegiada no corpo/evidência, status diferencial e identidade A/B; semantic gate exige prova read-only de capacidade via `identity_proof`.
- semantic gate no branch ativo demove confirmado estrutural a candidate se os sinais pareados e a evidência semântica não forem persistidos.

`test_run11_oracles.py`: 69 testes, pelo menos 8 para cada uma de oito classes, incluindo positivos, controles ausentes/negativos, público-by-design e fracos. Suíte total atual: **404 testes OK**. Nota: os testes provam comportamento do classificador, não que o laboratório possua vulnerabilidades.

## 3. Browser / XSS / CSRF

`browser_probe_actions()` está conectada a `engine_probe_actions()` e aparece na fila principal: reflected XSS, stored XSS, DOM XSS, CSRF e clickjacking. Wiring invariant verificado por ausência/presença das fontes.

- Chromium headless é usado para snapshots DOM. XSS reflected/DOM testados não produziram execução ou payload não escapado; nenhum confirmado.
- Stored XSS ficou **blocked-por-policy**: o executor se recusa a gravar em feedback compartilhado sem objeto isolado test-owned.
- CSRF ficou **blocked/candidate**, pois a ação não tinha objeto próprio verificado. Não contar como CSRF confirmado.
- Clickjacking é somente candidato: a implementação atual precisa inspecionar headers HTTP reais (não o body) e provar uma ação sensível em frame antes de qualquer conclusão.

Na execução scored, as cinco fontes browser apareceram uma vez cada, mas o output foi integralmente candidato/blocked. Não há finding browser confirmado.

## 4. LLM principal vs rule

`llm_mode=True` foi tentado no caminho scored e blind. O provider apresentou modelos servidos variáveis (`openai/gpt-oss-120b`, `gpt-6-luna`; no blind também `qwen/qwen4-35b-a3b-uncensored`). Portanto não há um modelo único estável a declarar.

- Scored primário: 12 eventos de chamada, 5 completions OK e 7 timeouts; latências observadas entre 5.070 ms e 60.562 ms. O ciclo LLM falhou fechado; rodada principal continuou num estado rule separado.
- Blind: 6 eventos, 2 completions OK e 4 erros/timeouts, também fail-closed e fallback rule separado.
- Os completions não tiveram yield de findings real demonstrável. LLM não superou rule e a latência de até ~60 s/call inviabiliza o default sob orçamento de 30 min.
- **Modo principal recomendado permanece rule**, com LLM experimental/fail-closed e fallback explicitamente reportado. Não houve métrica de tokens/custo do provider; não inventar.

## 5. Reexecuções e benchmark

### Scored

- 166 probes contabilizados (156 iteração 1 antes de saturação + 10 iteração 2; a iteração 2 não usou 150 porque houve saturação).
- 0 confirmed persistidos; 94 candidates; precisão semântica entre confirmados = N/A (denominador zero); real/probes = 0/166 = 0% observado.
- Sources de browser apareceram; G1/G2 LLM teve falha seguida de rule fallback. RAG hits iter2 = 0: nenhum confirmado real para inserir; RAG novelty não demonstrada.
- Scoreboard 9/118 antes e depois; nenhum challenge novo.

### Blind

- 156 probes; 0 confirmed; 92 candidates; real/probes = 0/156 = 0% observado; precisão entre confirmados = N/A.
- Anti-overfit: scoreboard consultado somente após `run_loop` retornar. Retrospectiva: 9/118 (IDs 4, 20, 27, 45, 60, 63, 67, 75, 101).
- Browser sources dispararam; resultados sem XSS/CSRF confirmed.

### Targeted

Não executado. Benchmark-driven mode seria separado e não pode ser reportado como blind.

**Benchmark geral:** 9/118 → **9/118** nesta Run 11. Não houve probe específico elegível que movesse o scoreboard.

## 6. O que pode ser chamado de finding real

Nenhum finding novo nesta execução satisfaz a prova semântica completa. Não apresentar os 17 históricos como vulnerabilidades confirmadas. O mass assignment validado em Run 10 permanece evidência histórica relatada naquele checkpoint, mas não é revalidado aqui com a prova pareada de capacidade exigida nesta run; portanto não entra na contagem real da Run 11.

## 7. Limitações e maturidade

- Complex-B em BB continua com budget 0.
- O classificador semântico é conservador e baseado em evidência persistida; não faz substituição de prova humana.
- Browser runner atual usa `--dump-dom`; não observa diálogo JS, callback de execução, cookies ou network de forma completa. XSS execution oracle ainda não está implementado como pedido; presença em DOM não prova execução.
- CSRF não tem fluxo cross-site de browser real, Origin/Referer verificados e mudança de estado em objeto isolado.
- Clickjacking header probe atual é inadequado (usa body para inferir header); resultado permanece não confirmado.
- LLM flakey, modelo variável e timeout alto; sem token/custo reportável.
- Blind/scored saturaram muito antes do teto 600 por guard/space, então orçamento máximo não foi consumido. Iteração 2 também parou em 10 probes.
- RAG teve 0 hit/novelty nesta reexecução.

**Maturidade:** média-baixa para confirmação automática semântica nesta Run 11: rigor aumentou e falsos positivos foram removidos, mas yield real foi 0/322 probes scored+blind, LLM instável, e browser execution oracle incompleto. Denominador explícito: 322 requests/probes somados, 0 real confirmado; não confundir com prova de 0% recall.

## 8. Próximo passo declarado

Run 12: (1) persistir differential completo e identidade/owner-specific body evidence em cada ledger; (2) preparar objetos isolados test-owned para basket, feedback e CSRF com cleanup exclusivo desses objetos; (3) substituir browser snapshot por Playwright/CDP funcional que observe dialog, console, DOM, network, cookies e headers; (4) corrigir clickjacking para inspecionar response headers e provar frame + ação não destrutiva; (5) estabilizar provider/model e limitar timeout/ciclos LLM, mantendo rule fallback; (6) só então reexecutar a comparação. Não afirmar benchmark gain ou recall sem probe reproduzível associado.

## Artefatos

- `STATE/semantic-review-17.md`
- `STATE/browser-wiring.md`
- `/tmp/opencode/run10-scored/run10-summary.json` (scored; permissões 0600)
- `/tmp/opencode/run11-blind/run11-blind-summary.json` (blind; permissões 0600)
- `/tmp/opencode/run11-scored-out.txt`, `/tmp/opencode/run11-blind-out.txt`

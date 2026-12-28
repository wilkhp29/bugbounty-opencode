# Run 13 — relatório

**Data:** 2026-12-28. **Escopo:** `http://localhost:3000` (Juice Shop). **Execuções separadas:** retrospectiva, targeted limitado; não foram executados scored/blind novos. **Modo decisório:** rule primário.

## Path check

OK. PWD e PROJECT_ROOT iguais a `/home/wilkhp29/workroot/bugbounty-opencode`. Arquivos requeridos presentes. SHA-256 de `STATE/run12-report.md`: `0b74c6b211b743ca4bc44fbada6b1ba0e4e5d185fbc9528c35582e6156bd4cea`. Registro em `STATE/path-check.md`; invariante permanente em `Dany.md`.

## Mapeamento retrospectivo

Os 3 findings de Run 12 não têm correspondência causal comprovada com challenge específico. `View Basket` (87) é tema próximo aos dois BOLA, mas o scoreboard já estava solved e as provas não demonstram trigger do challenge. `/api/Users` não corresponde diretamente a `Admin Registration` ou `Login Admin`. Detalhes e limitações em `STATE/retrospective-mapping.md`. Mapeamento somente pós-run; não alterou geração de hipóteses.

## Targeted POST / benchmark

Snapshot antes/depois: **10/118 → 10/118**; nenhum challenge novo. `STATE/benchmark-run13-before.json`, `STATE/benchmark-run13-post.json`. Foi feito apenas um controle de login com credenciais deliberadamente inválidas: POST `/rest/user/login`, 401, sem sessão/token. Não se enviou payload SQLi nem houve registro privilegiado. Admin role registration foi bloqueado por regra duvidosa (o escopo não autoriza explicitamente escalada intencional para admin); resets de usuários não foram tentados por serem contas preexistentes; CAPTCHA público-por-design é classe B/0 budget. Logo, targeted está **parcial**, não equivale a lote de 300 requests nem a confirmação negativa dessas classes. Registro em `STATE/targeted-run13.json`.

## Provider

10 chamadas genéricas com prompt curto e schema simples de dois campos: **0/10 schema-válido**, latência observada 3455–5363 ms; modelo servido ficou sem identificação (`null`). Não atingiu >=8/10. Rule permanece principal; não houve comparação G1/G2 contra LLM. Ver `STATE/provider-run13.md` e `STATE/provider-run13.json`.

## Generalização

Pendente (`blocked-por-segundo-lab`): SCOPE lista somente localhost:3000. Sem segundo lab, não há precisão/FP comparável nem medição de queda >30%. Ver `STATE/generalization-run13.md`.

## Scored, Blind e Targeted — contagens separadas

- **Scored Run 12:** 55 iterações; 3 findings ledger/runtime-verificados; scoreboard 10/118→10/118 (fonte: `STATE/run12-scored-summary.json` e `STATE/run12-report.md`).
- **Blind Run 12:** 55 iterações; 3 findings ledger/runtime-verificados; scoreboard consultado apenas depois, 10/118 (`STATE/run12-blind-summary.json`).
- **Targeted Run 12:** 63 iterações; 3 findings ledger/runtime-verificados; scoreboard 10/118→10/118 (`STATE/run12-targeted-summary.json`).
- **Targeted Run 13:** medição limitada; 1 controle negativo, 0 novos challenges, 0 finding novo confirmado.
- **Scored/Blind Run 13:** não executados. Não se misturam com métricas targeted.

## Findings reais preservados

Nenhum finding novo foi confirmado nesta run. As provas de Run 12 foram preservadas no ato, com runtime evidence, identidade e controles, conforme relatório Run 12:
1. `run12-scored-bola-ee79529b43`, `GET /api/BasketItems/39`, BOLA cross-account em item test-owned; `/tmp/opencode/run12-scored/evidence/run12-scored-bola-ee79529b43.json`.
2. `run12-scored-bola-e747bcef25`, `GET /rest/basket/10`, BOLA cross-account em basket test-owned; `/tmp/opencode/run12-scored/evidence/run12-scored-bola-e747bcef25.json`.
3. `run12-scored-sensitive_data-10c7d9338a`, `GET /api/Users`, exposição de dados a usuários autenticados, anônimo negado; `/tmp/opencode/run12-scored/evidence/run12-scored-sensitive_data-10c7d9338a.json`.

São 3 classes/causas reportadas na execução de referência, replicadas nos modos Run 12; contagens não são somadas como vulnerabilidades independentes por repetição. Nenhuma PoC nova ou reprodução adicional foi feita nesta run.

## RAG, cobertura e limitações

RAG health passou (Turso Cloud e embeddings acessíveis); uma query genérica de autorização retornou padrões. Nenhum dado de alvo foi enviado ou ingerido e nenhum finding novo foi aprendido. Evidência em Run 12 segue intacta. Bypass test do RAG bridge não foi executado nesta run, portanto não declaro wiring novo validado.

Não há denominador reconciliado de rotas × classes nesta run; cobertura percentual não calculada. Helper temporário do provider foi criado em `scripts/run13_provider_measure.py`; ausência de comprovação de bypass/wiring impede alegar integração ao critical path. A campanha não atingiu cobertura completa. O request total do Run 13 não é apresentado como contador autoritativo: foram observados snapshot(s) do scoreboard, controle POST e chamadas do provider, mas contador campaign-local por dispatch não estava ativo.

**Nota ofensiva revisada:** não houve brute force, DoS, mutação de objeto preexistente, reset de senha preexistente, nem tentativa de escalada privilegiada. Operações potencialmente ambíguas foram bloqueadas; respostas 401/10→10 não são usadas para declarar controles de segurança completos.

## Próximo passo DECLARADO

Se autorizado em SCOPE, validar em separado um segundo lab explícito para generalização; em paralelo, decidir formalmente se criação de conta com role elevado é permitida em fixture própria. Manter rule como principal até provider atingir ao menos 8/10 schema-valid em medição reproduzível e passar gate de wiring/bypass. Não considerar benchmark movido nem targeted completo.

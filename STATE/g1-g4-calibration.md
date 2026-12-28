# Run 5 — Calibração G1–G4 com dados reais (Fase 2)

Data: 2026-12-28. Fonte de dados: run real `/tmp/opencode/run5` (iter1: 37 dispatches, 16 HTTP reais, 4 findings; iter2: 13 dispatches, 1 HTTP real, 1 finding).

## 2a. Extração por fonte (dados reais)

| Fonte | Hipóteses | Findings (por rota) | Tested-negative válido | Yield |
|---|---|---|---|---|
| G1 | 11 | 4 | 7 | 36% |
| G2 | 29 | 0* | 29 | 0%* |
| matriz | 10 | 2 | 8 | 20% |
| G3 | 0 próprias | (alimenta G1/G2) | — | — |
| RAG | 0 (cold start) | — | — | — |

*G2 duplica rotas que G1/matriz cobrem; atribuição por rota subestima G2. Correlação por rota é aproximada (múltiplas fontes sondam a mesma rota).

Rotas com finding (5): /api/Quantitys, /api/SecurityQuestions, /api/Feedbacks, /rest/memories, /rest/continue-code-fixIt.

## 2b. Ajustes de prior aplicados (regras)

Implementado em `scripts/bb_calibration.py` (testes: `scripts/test_calibration.py`, 8 OK):
- premissa que rendeu finding → prior ×2 → 0,99 (FINDING_BOOST, bb_calibration.py:38)
- premissa tested-negative válido → prior ×0,5 → 0,25 (NEGATIVE_DECAY, :39)
- 5+ falhas da mesma premissa no mesmo domínio → low_yield_no_domain → prior 0,05 (LOW_YIELD_THRESHOLD=5, :40)
- RAG update_score +1/-1 com dados reais (`rag_feedback()`, bb_calibration.py:139)

Integração no loop: `scripts/bb_loop.py:280-288` (carrega calibration.json), `:396-405` (prior calibrado sobrescreve o default; flag `calibrated: true`).

## Antes → depois (tabela real: 18 entradas)

**Boosted ×2 (rendeu finding): 5 entradas**
- [G1] "Assume que o role vem do servidor, não do body?" 0,50 → **0,99**
- [G1] "O autor assume que quantity/valor é positivo?" 0,50 → **0,99**
- [G1] "Assume que cupom/desconto não acumula?" 0,50 → **0,99**
- [matriz] "GET /rest/memories valida negative" 0,50 → **0,99**
- [matriz] "GET /rest/continue-code-fixIt valida boundary" 0,50 → **0,99**

**Decayed ×0,5 (tested-negative válido): 12 entradas** (amostra)
- [G1] "Assume que a UI esconde uma regra que a API não esconde?" 0,50 → 0,25 (3 negativas)
- [G1] "Assume que a rota irmã valida e esta também?" 0,50 → 0,25 (2 negativas)
- [G2] "invariante inferida para /rest/web3" 0,75 → 0,25 (2 negativas; perdeu o bônus ×1,5)
- [matriz] 8 entradas de rotas 401/500 → 0,25

**low_yield_no_domain: 1 entrada**
- [G2] "invariante inferida para /api/Addresss" → prior 0,05 (5 falhas no domínio auth; era top-1 do ranking sem calibração)

**RAG feedback real:** +4/-0 (4 padrões de finding, score 2,0 → 3,0; nenhum padrão tested-negative no corpus local da run).

## 2c/2d. O ajuste altera o ranking: SIM (evidência)

Comparação determinística no mesmo conjunto de candidatos (`/tmp/opencode/run5/ranking-comparison.json`):
- **Sem calibração, top-1:** "G2|invariante inferida para /api/Addresss" — posteriormente marcada low_yield_no_domain.
- **Com calibração, top-1:** "G1|Assume que o role vem do servidor, não do body?" (0,99) — premissa que rendeu finding.
- ranking completo mudou: True; top-1 mudou: True.

**Re-run real (iter3, 50 req, com calibration.json ativo):** 10 iterações, distribuição de fontes mudou — G2 caiu de 6→1, G1 priorizado (5/10). 0 findings novos (rotas remanescentes são 401/500 — honesto). O ajuste altera o ranking E o comportamento do loop (g_sources iter3: G1=5, matriz=4, G2=1 vs iter2: G2=6, G1=3, matriz=4).

## G3 (invariantes de domínio)

G3 não gera hipóteses próprias (alimenta G1/G2 por design). Auto-detecção classificou a mistura /api/+/rest/ como domínio "auth" — imprecisão conhecida: detecção por substring pesa rotas /rest/user. Não calibrado por falta de dados separáveis; declarado como limitação.

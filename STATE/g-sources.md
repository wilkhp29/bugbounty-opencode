# G-sources: hipóteses por fonte por run

## Run E2E (e2e-run1 + e2e-run2, /tmp/opencode/e2e)
- domain detectado: ecommerce (auto-detecção de /api/items, /api/orders)
- total de hipóteses com trace (G4): 15
- **matriz**: 2
- **G1**: 3
- **G2**: 10

## Run loop-g2 (g1234b, /tmp/opencode/loop-g2)
- domain detectado: ecommerce
- total de hipóteses: 12
- **G2**: 9, **G1**: 1, **matriz**: 2

## Legenda das fontes
- **matriz**: fila rota×método×classe×limite (bb_matrix_generate)
- **G1**: perguntas de premissa do autor (bb_adversarial_intent)
- **G2**: extração de intenção WB/BB, prior ×1.5 (bb_intent_extract)
- **G3**: invariantes de domínio (bb_domains) — alimentam G1/G2
- **G4**: trace obrigatório em hypotheses.jsonl (bb_hypotheses)
- **anomalia**: observação fora do esperado (futuro)
- **composicao**: combinação de 2+ padrões (futuro)
- **rag**: padrão recuperado do corpus RAG (futuro, cross-target)

---
description: Gera STATE/report.md apenas com findings confirmados (web/API/mobile/cloud), com apêndices de cobertura, fora de escopo e limitações.
agent: bugbounty
---

Rode `python3 scripts/bb_lint.py` primeiro. Se houver pendência bloqueante,
avise e pergunte se quero mesmo um relatório parcial (nesse caso, isso vai
explícito no relatório). Delegue ao subagente `reporter` a geração de
`STATE/report.md` a partir de `STATE/findings.jsonl`, com os apêndices de
cobertura (`STATE/checklist.md` x `STATE/assets.jsonl`), fora de escopo e
limitações. Não inclua candidatos não verificados no corpo do relatório.

Ao terminar, avise que o relatório está pronto para revisão humana antes de
qualquer submissão ao programa.

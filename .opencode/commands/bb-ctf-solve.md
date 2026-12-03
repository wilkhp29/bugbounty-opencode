---
description: Resolve o desafio de CTF registrado em STATE/SCOPE.md — loop rápido de hipótese/PoC/flag, sem o overhead de escopo multi-ativo.
agent: ctf-solver
---

Confirme que `STATE/SCOPE.md` tem o modo `ctf` preenchido (categoria,
arquivos/conexão, formato da flag). Se não, rode `/bb-ctf-init` primeiro.
Rode o loop descrito no seu próprio prompt até achar a flag ou esgotar o
checklist da categoria sem sucesso — nesse segundo caso, pare e me diga
exatamente o que foi tentado e descartado, em vez de ficar repetindo a
mesma coisa.

Foco específico, se eu quiser direcionar (ex. "acho que é um format
string", opcional): $ARGUMENTS

Ao final, mostre a flag encontrada (se achou) e cole o resumo do
`python3 scripts/bb_lint.py`.

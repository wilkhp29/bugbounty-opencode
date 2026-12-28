# Run 20 — plano

Path check OK; lidos Run19 report, browser launcher, XSS evidence/DOM, Run17 plan e SCOPE. OPÇÃO ESTRITA permanece: só fixtures criadas na run podem ser alteradas.

A Fase 1 diagnóstica será somente leitura de artefatos Run19 para evitar recuperar/manipular objetos antigos. A Fase 2 usa bypass sintético e prova runtime ligada; um bypass real será tentado com uma interface opcional no helper, sem repetir mutações em pré-existentes. Para #54 só criar/curtir review próprio se endpoint e objeto novo forem observáveis em código/runtime; budget <=50. Attempt-based #66/#2 podem ser medidos pelo scoreboard somente em rota/payload benignamente controlados, mas evitar payload XSS de impacto em conteúdo público/preexistente. Challenges que envolvam preexistentes ficam blocked-por-regra. Não usar budget para brute force, DoS, payment ou mass enumeration.

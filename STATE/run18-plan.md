# Run 18 — plano e decisão

Path check OK; Run17 report/plan/challenge snapshot e SCOPE lidos. Opção estrita ativa: somente objetos/contas criados nesta run podem ser mutados.

Browser check: interface browser/browse não disponível nesta sessão, gate obrigatório impede uso de browser alternativo. Stored XSS e CSRF/clickjacking bloqueados-por-browser; nenhuma interação browser será simulada.

EvidenceRecorder bypass: testes sintéticos serão executados. Eles validam fail-closed em wrapper, não substituem bypass test do caminho ativo; limitação a registrar.

Prosseguir serialmente com fase business logic somente nos basket/items de A/B criados nesta run, se o oracle de estado e controle puder ser obtido sem ação financeira. Não aplicar cupom desconhecido, forged coupon, pagamento/checkout, nem mutar preexistentes. Antes/depois scoreboard e evidência runtime. Se endpoint exigir estado ou capacidade não comprovada, parar esse ramo como blocked/unresolved. Stored XSS fica deferred.

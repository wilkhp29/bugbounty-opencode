# Run 24 — relatório

## Path/scope

PWD igual ao projeto; SHA-256 de `STATE/run12-report.md` = `0b74c6b211b743ca4bc44fbada6b1ba0e4e5d185fbc9528c35582e6156bd4cea`. Scope ESTRITA explícita em `STATE/SCOPE.md`.

## Regressão BOLA

Diagnóstico em `STATE/regression-diagnosis-run24.md`. Run16 evidence guardou A/B IDs distintos e o marcador `BasketId` dentro do objeto positivo; Run23 preservou só status e usou chaves de IDs diferentes do schema. `confirm_differential` concluiu confirmed com A/B HTTP 200 e anon 401, mas EvidenceRecorder/validator corretamente fez downgrade por falta de `owner_marker`, `attacker_id`, `owner_id`. Não foi early-return. O caminho ainda não captura resposta sanitizada do item/cesta.

As duas live revalidações após a análise continuaram candidate (artefatos acceptance iniciais Run23 `cf514...` e `eb39...`, e wiring/real outputs Run23 já registrados). No Run24, nenhuma evidence nova foi elevada a confirmed, porque a correção completa exigiria capturar/extrair o BasketId real da resposta nova e comprovar que aparece na leitura A-on-B. Não foi permitido forjar esse campo; portanto Fase 2 classificada blocked-por-oracle, registry classes BOLA revertidas a unresolved.

## sensitive_data_api_users

Não implementada/não ready nesta run. Fase 2 não atingiu critério de veredito confirmado; Fase 3 explicitamente depende dela. Não houve tri-response, nenhum endpoint adicional foi consultado.

## Autopilot/wiring/budget

Wiring e autopilot real não foram reexecutados após falha do oracle; executar piloto com classes em estado candidate/reclassificadas unresolved não provaria a meta. Budget Run24: 0 requests do autopilot; nenhuma chamada adicional de scoreboard; nenhuma fixture criada nesta run. Último benchmark medido continua 12/118, delta Run24 não medido. Nenhum desafio novo.

## Contagens

Findings confirmados novos: 0. Candidates novos Run24: 0 (candidates históricos Run23 não recontados como novos). Tested-negative novo: 0. Unresolved: regressão de evidence/oracle para BOLA basket item e basket; sensitive data não implementado. Registry foi reconciliado com 0 ready, 7 unresolved, 2 outcomes históricos não vulneráveis/tested-negative, 8 not implemented, 0 scope mismatch.

## Limitações/nota ofensiva/próximo passo

Sem mutação em objeto preexistente, sem tráfego novo, sem payload, browser, reset, pagamento ou enumeração. Próximo passo Run25: corrigir de modo testável a captura sanitizada dos campos de ownership na fixture nova e passar validação sem falsificar IDs; somente então revalidar BOLA. Em seguida implementar sensitive_data tri-response com objetos próprios e controle anônimo; só marcar ready após >=4 unit tests, live acceptance e wiring. Manter ESTRITA.

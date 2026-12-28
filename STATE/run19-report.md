# Run 19 — relatório

Data 2026-12-28. Escopo local Juice Shop `http://localhost:3000`; OPÇÃO ESTRITA ativa. Path check OK, PWD=PROJECT_ROOT e hash de Run12 `0b74c6b211b743ca4bc44fbada6b1ba0e4e5d185fbc9528c35582e6156bd4cea` (`STATE/path-check.md`). Lidos Run18, Run17 plan/challenge map e SCOPE.

## Browser launcher e gate

Browser helper comprovado por `python3 -m unittest scripts.test_run12_browser -v`: 12/12 pass, 25.709 s. `scripts/test_run12_browser.py:19,26-28` cria `BrowserOracle`; `scripts/bb_browser.py:194-228` Selenium Chrome headless, binários `/usr/bin/chromium` e `/usr/bin/chromedriver`; `xss_observe` linhas 290+ monitora dialog/callback/DOM. Detalhe em `STATE/browser-launcher.md`. Não houve browser.* dispatch; runner usa somente helper host-side do projeto, portanto gate MCP browse não foi invocado. Isso não equivale a gate para browser namespace externo.

## EvidenceRecorder bypass

`STATE/evidence-bypass-run19.md`: parcial. Evidência ligada gravou no ato nos probes reais; desligar recorder no caminho ativo não foi demonstrado. Teste sintético Run18 não substitui bypass do runner.

## Stored XSS

Runner `scripts/run19_xss.py` criou feedbacks novos e test-owned sob A (POST 201 para payload e controle benigno), validou ownership e abriu `/#/administration` via BrowserOracle do projeto autenticado como A. Browser disponível, sem erro. Resultado: nenhuma execução observada no feedback payload nem no controle. Verdict unresolved. Evidência `STATE/evidence/run19-xss-feedback.json`, valid schema; confirmed_ok false por `xss:no_observed_execution`. Artefatos sanitizados/privados screenshot/DOM em `STATE/evidence/run19-browser/`. Não houve movimento de #77/#18. Não testar registros alheios.

## Diagnóstico quantity Run18

`STATE/business-logic-run19.md`: 500 de POST negative quantity observado, mas body original e ID exato do objeto não foram preservados. Nenhum GET foi feito (não reconstruir ID); não reenviar mutação. Classificação unresolved, não tested-negative nem vuln de erro.

## #25 Empty User Registration

Teste serial posterior com conta A nova, control de registration válido (201) e POST de campos vazios (400; nenhum id). Evidence `STATE/evidence/run19-input_validation-empty-registration.json`, runtime persisted; candidate/controle, não finding. Challenge #25 foi marcado solved após a tentativa vazia. O scoreboard final confirma mudança 11/118→12/118 com #25; a transição foi observada na janela após o probe e associada ao POST vazio pelo oracle do challenge. Snapshot pré `STATE/benchmark-run19-before.json`, pós `STATE/benchmark-run19-after.json`.

## #54 Multiple Likes

Não executado. Não foi criado review test-owned nem provada rota segura de like; nenhum endpoint de objeto existente foi tocado. Status: deferred.

## Contagens, verdicts e limites

Requests registrados: XSS runner 11, empty registration runner 7; os números não somam setup/testes do browser suite (que usa páginas locais), e cada runner tem ledger próprio. Confirmados novos de segurança: 0. XSS unresolved; empty registration candidate (challenge completion não é vuln). Tested-negative: 0 nesta run. Challenge completions: #25 sim; #77/#18 não. Benchmark final **11/118→12/118**, #25 novo.

Nota ofensiva revisada: somente contas e feedbacks novos; nenhum registro preexistente alterado/apagado, sem brute force, DoS, reset, pagamento ou cupom. Payload XSS foi isolado a feedback recém-criado e não executou. Browser artefatos com mode privado. Bodies autenticados não foram arquivados integralmente. Sem novo finding confirmado; sem alegação de cobertura completa.

## Próximo passo DECLARADO

Run20: implementar #54 Multiple Likes somente se for possível criar review novo test-owned e mapear endpoint/owner controls antes de tocar; em paralelo, implementar bypass runtime verdadeiro desligando o EvidenceRecorder no runner e demonstrar que probe não pode ser confirmed. Se qualquer dependência exigir objeto preexistente, marcar blocked por regra e seguir sem mutação.

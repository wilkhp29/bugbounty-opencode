# Run 18 — relatório

Data 2026-12-28. Escopo `http://localhost:3000`, OPÇÃO ESTRITA: apenas objetos/contas criados nesta run podem sofrer mutação. Path check OK, hash de Run12 `0b74c6b211b743ca4bc44fbada6b1ba0e4e5d185fbc9528c35582e6156bd4cea` (`STATE/path-check.md`). Run17 artifacts e SCOPE lidos; regra estrita mantida.

## Browser e EvidenceRecorder bypass

`STATE/browser-run18-check.md`: namespace browser/browse não disponível nesta sessão; gate obrigatório não pode ser satisfeito por dispatch. Stored XSS, CSRF e clickjacking blocked-por-browser; sem browser actions, não tested-negative.

`STATE/evidence-bypass-run18.md`: 4/4 testes synthetic passaram. Desligado, wrapper não persiste e não retorna confirmed; ligado, grava evidence file; candidate continua candidate. Isso não é bypass do runner ativo com EvidenceRecorder removido: wiring invariant de runtime permanece parcial, explicitamente não declarado completo.

## Stored XSS

Não executado; bloqueado por browser ausente/gate não aplicável. Sem payload, sem evidência de execução, sem finding e sem movimento dos desafios #77/#18.

## Business logic

Runner real `scripts/run18_business_logic.py`, A test-owned, uma quantidade normal em item recém-criado e tentativa `quantity=-1` em outro POST para item novo (nenhum preexistente alterado). Resultado: create normal/item read 200; POST negativo 500; leitura negativa não feita (0). Nenhum estado/preço/total anômalo observado. Verdict `unresolved`, não tested-negative. EvidenceRecorder persistiu no ato: `STATE/evidence/run18-business_logic-negative-quantity.json`; 10 requests no runner. Scoreboard na janela desta fase 11/118→11/118, nenhum desafio novo. O #28/#31 cupom não foi tentado: não há endpoint/cupom permitido comprovado, e qualquer desconto/checkout poderia afetar estado financeiro. #52 Manipulate Basket não foi repetido por BOLA já demonstrada em Run16, e reexecutá-lo não era necessário para esta classe. Nenhuma mutação de cupom foi enviada.

## Benchmark e verdicts

Último estado global: **11/118→11/118**; sem challenges novos. Snapshots `STATE/benchmark-run18-before.json`/`after.json`. Confirmados de segurança novos: 0. Candidates novos: 0; business logic unresolved. Run17 #94 permaneceu solved. Não há associação de XSS/negócio a challenges não acionados.

## Limitações e nota ofensiva

Sem brute force, DoS, checkout, pagamento, reset, mutação de preexistentes ou payload XSS. Browser gate indisponível; EvidenceRecorder bypass só sintético. A classe negativa ficou inconclusiva por HTTP 500 e nenhum alternate path foi tentado. Request count campaign file registra 10 para o runner business; browser=0. Não executar scored/blind nem RAG/provider nesta continuação limitada.

## Próximo passo DECLARADO

Disponibilizar/validar browser namespace com gate e wiring real antes de XSS. Em paralelo, revisar a causa do 500 de quantity com uma única leitura diagnóstica sanitizada apenas se não implicar retry da mutação; caso contrário encerrar como unresolved. Próxima classe recomendada: stored XSS test-owned depois que browser+gate puderem ser comprovados; não testar objetos compartilhados.

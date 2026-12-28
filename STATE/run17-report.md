# Run 17 — relatório

Data 2026-12-28. Escopo Juice Shop local `http://localhost:3000`, opção estrita: nenhuma mutação de preexistente. Path check OK; hash Run 12 `0b74c6b211b743ca4bc44fbada6b1ba0e4e5d185fbc9528c35582e6156bd4cea`, registrado em `STATE/path-check.md`.

## Mapa de desafios

Snapshot completo dos 118 desafios: `STATE/benchmark-run17-challenges.json` (10 solved, 108 não-solved). Mapa e classificação conservadora de alcançabilidade: `STATE/run17-plan.md`. Potenciais sob fixture própria incluem #2 API-only XSS (perigoso em Docker; browser e payload); #25 Empty User Registration; #28 Expired Coupon/#31 Forged Coupon com basket/cupom sintético; #52 Manipulate Basket apenas contra basket novo de B; #54 Multiple Likes apenas em review novo; #66 Reflected XSS (browser e potencialmente perigoso); #77/#18 XSS em feedback próprio; #94 Zero Stars; #100 CSRF só em conta criada nesta run; #107 Mass Dispel se notificações test-owned. São candidatos de mapa, não garantias de solvibilidade. Desafios de contas/users/recursos preexistentes e classes DoS/RCE, reset de usuários existentes, Product Tampering e exfil global ficaram blocked-por-regra/incompatíveis, detalhados no plano.

## Classe escolhida

Zero-star feedback test-owned (#94, previamente não-solved). A seleção foi baseada em fixture própria e oracle simples, sem editar/remover registros preexistentes. O controle foi feedback próprio de 1 estrela. Isto mede completion do challenge; não demonstra por si só vulnerabilidade de segurança.

## Implementação, testes e wiring

Runner `scripts/run17_targeted.py` usa `bb_session.Session` no mesmo processo; autentica A/B via whoami; usa fluxo ordinário de CAPTCHA (não bypass); cria duas linhas novas, lê somente os IDs próprios recém-retornados e valida `UserId` de A. `confirm_differential` executado; verdict candidate porque nenhum invariante de segurança foi violado. EvidenceRecorder gravou no ato.

`run17_probe.py` tem classificador sintético e `test_run17_probe.py` passou 4/4 antes de tráfego. Wiring real: runner importa e chama Session, request e EvidenceRecorder; a evidência persistida prova integração no caminho ativo. Não houve browser dispatch, então browser gate não aplicável. Limitação: não foi desligado EvidenceRecorder numa segunda execução real; o unit test de classe não substitui um bypass runtime completo. O evidence validator registrou `confirmed_ok=false` (esperado; verdict candidate) e erro `business_logic:invariant_not_identified`.

## Execução e benchmark

Runner: 16 requests, serial, abaixo do limite 100–150. Primeiro lote criou rating 0/controle 1 e scoreboard observou #94 solved. Para seguir a regra da execução condicional, foi feita uma execução final separada com objetos novos para a evidência: scoreboard inicial específico dessa segunda execução já estava em **11/118**, terminou 11/118, sem challenge adicional. Em reconciliação do run inteiro, pré-run global 10/118 → pós-run 11/118; novo #94 `Zero Stars`. Evidência: `STATE/evidence/run17-business_logic-zero-star.json`. Dois registros da rodada final: id 33 rating 0, dono A; id 34 rating 1, dono A; ambos 201 e ownership verificado. O primeiro lote também era de objetos novos e próprio, não houve mutação de objeto antigo.

A associação causal do desafio #94 ao probe é forte pelo seu oracle descritivo (feedback rating zero), sequência temporal e mudança de solved; ainda assim, desafio concluído não é finding confirmado. Finding de segurança: nenhum nesta classe; resultado candidate/no security invariant. Confirmados reais novos: 0. Não declarar BOLA de Run16 como descoberta desta run.

Motivo do scoreboard final 11/118: o primeiro probe de rating zero completou #94. O snapshot interno seguinte já encontrou 11/118; essa diferença de janela foi reconciliada com o snapshot pré-run 10/118. Nenhuma hipótese não executada é considerada testada-negative.

## Classes diferidas

Seis classes remanescentes: login_sqli, admin_registration, reset_password_test_owned, business_logic_quantity/coupon, xss_browser, csrf_browser/clickjacking (o runner focou exclusivamente no #94 zero-star; as seis capacidades/classe families não foram executadas). CAPTCHA bypass não executado; CAPTCHA ordinário usado no fixture. Sem payloads dessas classes.

## Limitações e nota ofensiva

Somente contas e feedbacks test-owned novos; nenhum item preexistente alterado/apagado. Sem brute force, DoS, reset, pagamento, browser dispatch ou enumeração de IDs. O browser path e evidence-recorder-off bypass não foram comprovados runtime nesta run. Não houve RAG/provider, scored/blind ou generalização; sem segundo lab. Artefatos sanitizados e curtos; nenhum token/senha salvo. Não há medida de precisão geral.

## Próximo passo DECLARADO — Run 18

Implementar stored XSS em feedback test-owned somente após validar browser namespace e gate antes de qualquer browser dispatch; payload benigno, callback/control e isolamento de objeto novo, respeitando riscos do lab. Se browser integration não estiver disponível, escolher business logic quantity apenas com estado de cesta próprio e oracle de invariável seguro. Não testar stored XSS em registros de outros usuários.

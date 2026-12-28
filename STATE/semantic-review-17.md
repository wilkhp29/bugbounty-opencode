# Revisão semântica dos 17 confirmed do Run 10 — reavaliação de evidência

Data: 2026-12-28. Revisão conservadora após verificar que o ledger Run 10 não
persistiu o objeto differential (`pos_status`, `neg_status`, evidência pareada)
e não tem prova de identidade/impacto por achado. `200` e tamanho de corpo não
são prova de vazamento. A classificação abaixo não promove alegações com base
em nomes de endpoints ou descrições genéricas.

## Tabela

| ID | Endpoint | Classe informada | Veredito semântico | Motivo / evidência disponível |
|---|---|---|---|---|
| find-f8fe5300 | /api/Users | sensitive_data | oracle_too_weak | 200/10653 bytes para A; sem campos privados identificados, resultado pareado anon/B ou owner IDs no ledger. |
| find-6371aff0 | /api/Complaints | sensitive_data | public_by_design (provisório) | Endpoint de complaints classificado como público no review anterior; sem dado privado ou owner differential demonstrado. |
| find-afe016b2 | /api/Addresss | compose | oracle_too_weak | “mutation on one surface readable on the other”; sem antes/depois sanitizado nem efeito cross-surface mensurável. |
| find-0656c8e8 | /api/BasketItems | race | oracle_too_weak | POST aceito não prova duplicação/invariante; contagem pareada concurrent vs sequential não foi persistida. |
| find-92b297c8 | /api/Users | sensitive_data | oracle_too_weak | “pattern-derived surface” não é impacto; sem objeto/dado não público identificado. |
| find-c93dbfe2 | /api/Users | sensitive_data | oracle_too_weak | Status/body genéricos; sem differential salvo. |
| find-92320e46 | /api/Complaints | sensitive_data | public_by_design (provisório) | Nenhum campo privado demonstrado; route classificada como pública no review anterior. |
| find-dfdf5de8 | /api/Complaints | compose | public_by_design (provisório) | Sem sink nem efeito privado; route pública conforme review anterior. |
| find-0976fc68 | /api/Addresss | compose | oracle_too_weak | Sem diferencial verificável no ledger. |
| find-2640d068 | /api/Addresss | compose | oracle_too_weak | Sem diferencial verificável no ledger. |
| find-48e02d0c | /api/BasketItems | sensitive_data | oracle_too_weak | “pattern-derived surface” não demonstra dado de outro dono ou violação de invariante. |
| find-bf58a2fc | /api/BasketItems | compose | oracle_too_weak | Sem estado pareado ou efeito cross-surface demonstrado. |
| find-c8eb6fc0 | /api/Cards | compose | oracle_too_weak | Sem conteúdo de cartão privado, owner differential ou controle pareado salvo. |
| find-b38b73ea | /api/SecurityAnswers | compose | oracle_too_weak | Sem prova de respostas privadas expostas; endpoint exige revisão por dado, não só status. |
| find-8a9c9b1d | /rest/user/whoami | compose | oracle_too_weak | Endpoint de identidade própria; sem acesso a identidade/dado de B demonstrado. |
| find-fb334dc1 | /rest/saveLoginIp | compose | oracle_too_weak | Sem estado antes/depois mensurado e sem impacto explícito. |
| find-d7067fda | /rest/user/authentication-details/ | sensitive_data | oracle_too_weak | Nome sugere dado sensível, mas nenhum campo/dono/controle pareado foi preservado. |

## Resultado e limite de evidência

- Reclassificação dos 17 registros estruturais: **0 real_vulnerability demonstrada**, **3 public_by_design provisórios**, **14 oracle_too_weak**.
- **Precisão semântica auditável no conjunto histórico: 0/17 = 0%.** Este é um limite inferior de achados efetivamente provados pelo material preservado, não afirmação de que o serviço não tenha vulnerabilidades.
- Todos os 17 devem sair do conjunto de confirmed histórico e ser tratados como candidates/NA até reexecução que grave controle, identidade/owner, efeito e reprodução sanitizada.
- A contagem 4/17 citada em uma primeira triagem foi retirada: ela derivava de termos descritivos (“duplicate”, “pattern-derived”, “role”) e não de evidência pareada armazenada, logo não satisfaz o bar exigido.

`classify_semantic()` agora só aceita sinais pareados explícitos; mesmo assim, o classificador não substitui revisão humana da semântica do dado/invariante. A ausência de differential no ledger antigo impede reconstruir ou elevar esses casos retroativamente.

# Fechamento BOLA v2 — Run25

## Testes pós-alterações

- `cargo test` (após as alterações): 37 passed, 0 failed, 1 ignored.
- Contract tests: `python3 -m unittest scripts.test_run25_bola_contract -v`: 8/8 OK. Quatro cenários por wrapper: marker presente, allowlist sem body/campos indevidos, marker ausente não confirma e controle inválido produz candidate.
- Suíte Python ampla após as mudanças: 495/495 OK.

## Contrato A-on-B

Contrato coberto nos testes mockados e evidence writer persiste marker em shape allowlisted. Isso prova o contrato do writer com entradas sintéticas, enquanto live acceptance fornece a observação do alvo para as duas rotas testadas.

## Live acceptance serial

| Wrapper | Verdict | Requests | Evidence | SHA-256 | A-on-B | B-on-B | A-on-A | Anon-on-B |
|---|---|---:|---|---|---:|---:|---:|---:|
| basket item | confirmed, evidência válida | 18 | `STATE/evidence/run25-bola_basket_item-322e3eefdc.json` | `650c71acd627be273655da90ee67c74b06bc2832f6fb40fd613ad978388a7c79` | 200 | 200 | 200 | 401 |
| basket | confirmed, evidência válida | 20 | `STATE/evidence/run25-bola_basket-7a4c95fb41.json` | `6cc7849610a02470f86442bd8107107fdb3a63137e7bbcf617fedd11f74e5b6f` | 200 | 200 | 200 | 401 |

As duas execuções foram serializadas, cada uma abaixo de 30 requests; fixtures A/B foram criadas durante a execução. Evidence recorder registrou validação e confirmed_ok verdadeiros. O resultado é provisório para revisão humana e ainda requer PoC/reprodução independente antes de submissão.

## Registry e scoreboard

`STATE/class-registry.json` foi atualizado: `bola_basket_item` e `bola_basket` agora `ready`, ambos com verdict confirmado em live acceptance; contagens: ready 2, unresolved 4, tested_negative 2, not_implemented 9. Nenhum challenge ID moveu. Scoreboard: antes 118/12; após basket item 118/12; após basket 118/12. Uma reprodução serial adicional também confirmou os mesmos quatro status e verdicts; os artefatos adicionais e hashes constam em `STATE/bola-live-acceptance.md`.

## Commit

Commit local criado após stage explícito dos arquivos do ciclo e evidências sanitizadas; arquivos preexistentes não relacionados permaneceram unstaged/untracked. Hash final informado no fechamento da sessão para evitar autorreferência no próprio commit. Nenhum push executado.

## Pendências e próximo passo

- Fatia 7 browser ainda pendente; iniciar em sessão nova com `DANY_CHROME_PATH=/usr/bin/chromium`.
- Fatias 8–13 e 15–18 seguem incompletas/parciais.
- Reexecução de PoC independente e revisão humana dos dois comportamentos BOLA.
- Criar commit somente após reconciliar/stagear os arquivos explicitamente listados, sem incluir outros untracked.

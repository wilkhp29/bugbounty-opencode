# Fatia 7 v5 — cookie status via Network response events

Campanha persistida: `campaigns/fatia7-v5-verified/0123b308-f22b-419f-a6a4-50694c50d48b`.

- Harness localhost: `/shell` faz fetch de `/api/check`; API responde 401 sem cookie e 200 com `session` válido.
- Sem cookie: `browser-get <campanha> http://127.0.0.1:<porta>/shell`; exit 0; status `[200, 200, 401]` (shell, favicon, API). Artefato `STATE/evidence/browser-e5a47a44-6500-41de-85c2-09b323d053c1.json`; SHA-256 `b73b90bc9a9727124a0e7ac45dffef6984fedd9d68693cf55176a4e7440794e9`.
- Com cookie via `--cookie-env DANY_TEST_COOKIE`: exit 0; status `[200, 200, 200, 200, 200, 200, 200]` (todos 200, incluindo API). Artefato `STATE/evidence/browser-ad618dd5-7564-4195-9ec8-eaa4ab56dcba.json`; SHA-256 `596913c0396c5bda14a9e995f6d79fa4fd71520345fdd6be823d18ef23fc375f`.
- Grep/in-memory string count do valor canário no stdout/stderr e em cada artefato: 0. Valor não registrado neste arquivo.
- Nota: `http_statuses` contém todos os códigos; a evidência da ausência do cookie é o 401 no terceiro status, enquanto o caso autenticado contém exclusivamente 200.
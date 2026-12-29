# Fatia 7 v4 — interception pre-dispatch (validada localmente)

- Harness com Chromium fallback, campanha em A e listeners B/C fora de scope.
- Interception on: B=0, C=0. Artefato `browser-f273dbb4-b85e-4ccb-bc3d-596829270112.json`, `blocked_requests=2` (workspace temporário `/tmp/opencode/fatia7-current/ae1f0c19-7d82-410c-bf90-6cfa0fd5eb71`).
- Bypass off via `DANY_BROWSER_INTERCEPT=0`: B=1, C=1. Re-enable: deltas B=0, C=0; artifact `browser-1831726e-a058-43e9-97be-59d76ad40582.json` reports two blocks.
- Saída real observada: três chamadas browse retornaram exit 0; enabled `deltaB=0 deltaC=0`; disabled `deltaB=1 deltaC=1`; re-enabled `deltaB=0 deltaC=0`.
- Evidência reside em workspace local temporário; hashes finais ainda precisam ser calculados no STATE do repo. Não há tráfego externo. Contador/evento e bypass dependem da flag de teste; padrão habilitado.

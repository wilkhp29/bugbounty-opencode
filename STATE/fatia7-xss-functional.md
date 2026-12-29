# Fatia 7 v4 — XSS funcional local

Harness local same-origin em A. Versão final corrigida: `client_confirmed` exige canary no corpo e request de callback `/cb` ou `/xss-callback` observado; canary em HTML sozinho não basta.

- Reflected positivo: callback observado `danyreflectedproof`; artefato `/tmp/opencode/fatia7-last/b6ed2788-c242-462d-9188-ff4b31c5299c/STATE/evidence/browser-32b6be63-1d8c-47f6-ad10-8ab4ad4cf9d8.json`; SHA-256 `caafd23428888f5b6bb45ff553434e263de00989ad49cf818c109d50f13356dd`; `client_confirmed=true`, callback_hits=1.
- Reflected negativo benigno: 0 callback; `client_confirmed=false`; artefato browser-84724d8f-3c4f-45a0-9e5e-e2b84e713049.json; SHA-256 `20193c1c62f2a68c4edf558c05b7015c589b8d8d2530961f0a6f54b7bf2c9cd0`.
- DOM positivo: callback `danydomproof`; artefato `browser-5730d5b2-b02e-4973-adb9-29ceabe4e831.json`; SHA-256 `4134e34dff091bee3337aeb92b136b9efb4dee39315feca9590d8769d9cc75aa`; `client_confirmed=true`, callback_hits=1.
- DOM negativo benigno: 0 callback; `client_confirmed=false`; artefato browser-08b9131c-b7b7-4e0b-9754-6562f50cda12.json; SHA-256 `aab6f5f1a1a98b717b74458fd8185d1b76c6ba93c9ca3813223ab629e9919b82`.

Limite: artefatos estão em `/tmp/opencode`, não copiados para evidence do repositório/campanha versionada. `xss-check` ainda reexecuta URL anterior e não tem contrato auditado de finding ledger. Portanto prova técnica local de execução existe, mas critério de finding CLIENT_CONFIRMED no ledger não está fechado.

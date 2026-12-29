# Fatia 7 v5 — validação browser/ledger

Campanha local durável: `campaigns/fatia7-v5-verified/0123b308-f22b-419f-a6a4-50694c50d48b` (diretórios privados). O comando `browse` persiste artefatos em `STATE/evidence/browser-<id>.json` e observações no SQLite.

Execução reproduzida (servidor apenas localhost; Chromium fallback):
- `dany-runtime confirm <campanha> browser-template.json`: exit 1; stderr `Error: browser confirmation requires a valid artifact-id from this campaign`.
- `dany-runtime browse <campanha> <URL reflected callback> --canary dany_v5_confirm`: exit 0; artifact `browser-543efee5-106b-4f9a-834a-f859eeb63102.json`, `client_confirmed=true`, `callback_hits=1`, SHA-256 `e22b14ccffb0d3a3614dce316ac20cec751f46afcb560a7d62388f9d2f0cb8f9`.
- `dany-runtime confirm <campanha> browser-template.json --artifact-id 543efee5-106b-4f9a-834a-f859eeb63102`: exit 0; `CLIENT_CONFIRMED finding=...`; label visual `🟠 MÉDIO`. Finding e evento persistidos no SQLite da campanha; artefato persistido no path acima.
- HTML-only: artifact persistido, `client_confirmed=false`, `callback_hits=0`; `confirm` exit 1 com `browser artifact did not confirm execution; candidate remains unconfirmed`.
- Template HTTP normal, sem artifact: exit 0, `HTTP confirmation accepted ... (no browser artifact required)`.

Cobertura unitária encontrada em `dany/src/main.rs`: erro tipado, positivo/persistência/label, artefato negativo, HTML-only, template HTTP e status metadata. Cargo reportou 48 passed, 0 failed, 1 ignored antes de ajuste posterior somente no audit Python. Saída CLI acima é evidência real; teste DOM positivo não foi repetido (gate 1–4 não refeito).
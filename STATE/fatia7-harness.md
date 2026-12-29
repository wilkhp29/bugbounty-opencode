# Fatia 7 v4 — harness local

Servidor efêmero Python em 127.0.0.1 abriu A (página), B/C (contadores). Comando executado foi um driver Python local que iniciou servidores, `dany-runtime init`, depois `dany-runtime browse` sem DANY_CHROME_PATH (fallback Chromium), coletou callbacks e SHA-256 dos artefatos. Workspace/campanha de prova: `/tmp/opencode/fatia7-current/ae1f0c19-7d82-410c-bf90-6cfa0fd5eb71`.

Saída observada de interception: enabled exit 0, delta B=0 C=0; disable via `DANY_BROWSER_INTERCEPT=0`, exit 0, delta B=1 C=1; enabled novamente exit 0, delta B=0 C=0. Eventos bloqueados gravados no artefato `browser-f273dbb4-b85e-4ccb-bc3d-596829270112.json` e re-enable `browser-1831726e-a058-43e9-97be-59d76ad40582.json` (duas solicitações externas cada).

Os callbacks reflected/DOM foram vistos no servidor, controles negativos não registraram callbacks. A confirmação client-side e os digests funcionais finais serão registrados após a repetição na versão atual corrigida. A evidência está em workspace temporário, não no repo; o arquivo/artefato não foi copiado ainda. Não se afirma commit.

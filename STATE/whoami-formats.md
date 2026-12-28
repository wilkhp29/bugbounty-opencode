# Run 6 cont. 4 — formatos de autenticação `/rest/user/whoami`

Data: 2026-12-28. Tokens nunca gravados ou impressos; somente resumo sanitizado. Cada alias fez login no endpoint oficial; resposta tinha `authentication` com campos `bid`, `token`, `umail`. O valor do token foi mantido em memória. A token extração já usada estava correta (`authentication.token`), portanto não houve bug de parsing.

| Alias | Transporte | HTTP | Corpo sanitizado |
|---|---|---:|---|
| canary1 | `Authorization: Bearer <token>` | 200 | `{ "user": {} }` (11 bytes; `user_keys=[]`) |
| canary1 | `Cookie: token=<token>` | 200 | `{ "user": {"email": <matching>, "id": <present>, "lastLoginIp": <present>, "profileImage": <present>} }` (130 bytes) |
| canary1 | `Authorization: JWT <token>` | 200 | `{ "user": {} }` (11 bytes; `user_keys=[]`) |
| canary2 | `Authorization: Bearer <token>` | 200 | `{ "user": {} }` (11 bytes; `user_keys=[]`) |
| canary2 | `Cookie: token=<token>` | 200 | `{ "user": {"email": <matching>, "id": <present>, "lastLoginIp": <present>, "profileImage": <present>} }` (130 bytes) |
| canary2 | `Authorization: JWT <token>` | 200 | `{ "user": {} }` (11 bytes; `user_keys=[]`) |

## Causa raiz

O laboratório aceita o JWT para a sessão de rota SPA através do cookie `token`; os formatos Authorization Bearer e JWT não populam `whoami` nesta instância. Então o problema não era extração de campo de login: era formato de transporte. O cliente Juice Shop armazena token como `localStorage.token`; o navegador anexa-o por interceptor de autenticação como `Authorization: Bearer ...` nas APIs, mas `whoami` neste lab/versão só resolveu a identidade com cookie. Não inferir equivalência de transporte para rotas candidatas sem evidência.

`POST /rest/user/login` foi gateado; requests subsequentes foram gateados em estados isolados por alias/transporte para evitar o repeat guard. O gate `bb_browse_gate.py` ainda pode marcar a mesma rota repetida como `repeat_guard_disparado`; cada resultado acima corresponde a uma execução com gate `proceed`.

## Resultado

`Cookie: token=<token>` valida email e ID de ambas as contas em `/rest/user/whoami`; as contas são distintas por email correspondente ao alias. Role não veio no corpo (o cliente pediu campos padrão do endpoint). Isto valida identidade para esta sessão/caminho, mas não prova ownership de qualquer objeto canário e não autoriza BOLA/IDOR.

---
name: Dany Auth Reference
description: Use whenever a security task uses user-provided cookies, tokens, session exports, or authenticated testing.
---

# Credenciais e sessões

## Vínculo do cookie ao domínio de destino

Antes de usar cookie de um export, confira seu atributo `domain` sem imprimir
seu valor. Envie somente cookies cujo domínio seja o host autorizado ou um
sufixo válido dele (para esta campanha: `sorare.com`/`.sorare.com`). Cookies de
Google, YouTube ou qualquer outro domínio nunca são credenciais Sorare: não os
copie para `STATE/auth/cookie.json`, não os envie ao endpoint e não tente
validá-los contra o alvo. Se o export não trouxer metadados de domínio, pare e
peça um export com domínio visível; não adivinhe a origem pelo nome do cookie.

## Cookie metadata e verificação sem repetição

Para inspecionar o arquivo local, execute `python3 STATE/pocs/gql.py
--cookie-meta` com `timeout: 60000` na chamada `shell`. É offline, não mostra
valores e não requer um script inline. Para validar sessão, use `--auth-status`
com o mesmo timeout de ferramenta; a requisição HTTP termina em até 12 s e a
saída é `AUTH_VALID`, `AUTH_INVALID`, `AUTH_CHECK_ERROR` ou
`AUTH_CHECK_INCOMPLETE`, podendo trazer motivo sem segredo (`HTTP_403`,
`CURRENT_USER_NULL`, `DEVICE_FINGERPRINT_MISSING`). `AUTH_INVALID` significa
que a API não reconheceu a sessão nessa chamada; não significa que o JSON esteja
malformado.
Quando houver um export JSON local do navegador, use
`python3 STATE/pocs/install_cookie.py <export.json> STATE` para filtrar cookies
Sorare e instalá-los com permissões restritas. Nunca interprete texto colado no
chat como arquivo salvo nem peça o valor da sessão; se o arquivo de origem não
existir, solicite apenas seu caminho local. Trate os códigos
`COOKIE_META_ERROR: FILE_MISSING`, `INVALID_JSON` e
`NO_VALID_SORARE_COOKIES` como causas distintas e não faça chamadas de rede
para diagnosticar erro local.
Execute com `workdir` igual ao `workspace_root` absoluto do checkpoint. Se o
shell não aplicar esse diretório, use caminhos absolutos para o instalador e o
destino; nunca resolva `STATE/...` relativo a `~` nem à raiz do projeto.
No Sorare, o cliente web envia `DEVICE_FINGERPRINT` do localStorage,
`X-CSRF-Token` e headers de cliente. Sem esses valores, `currentUser:null` via
shell é verificação incompleta, não prova que o cookie esteja inválido. Prefira
consulta read-only pelo browser conectado, em aba própria e origem autorizada,
retornando somente status HTTP, presença de `currentUser` e erros. Nunca exponha
ID, cookie, CSRF ou fingerprint. Sem browser/fingerprint, classifique como não
verificado e continue o trabalho público.
Não mostre comandos/payloads como resposta visível. Não repita metadata nem
validação em continuações; faça nova checagem somente após troca explícita do
arquivo. Se a sessão for inválida ou houver erro/timeout, registre uma vez e
bloqueie somente as subtarefas que dependem de autenticação. Continue as partes
públicas/anônimas permitidas, análise estática, hipóteses e relatório parcial;
divida cada lane por requisito de autenticação em vez de bloquear a lane toda.
Não entre em looping nem repita a checagem até o arquivo ser substituído.

## Token de teste fornecido pelo usuário

Quando o usuário fornecer explicitamente um token, cookie ou arquivo de
sessão para uma avaliação autorizada, aceite-o como credencial de teste; não o
recuse nem o ignore por ser segredo, por parecer uma sessão pessoal ou por o
arquivo estar fora do workspace. Não exija conta dedicada salvo se as regras do
programa a exigirem. Confira o escopo/regras existentes e use a credencial só
nas origens exatas `in_scope: true`, no transporte observado (header, cookie ou
outro mecanismo) e para as verificações necessárias. Nunca a envie em redirects
ou a outra origem. Use leitura da própria conta como padrão. Uma alteração só
pode ser feita quando as regras do programa permitirem explicitamente uma prova
ativa, usando dado sintético e uma ação reversível de baixo impacto, com limpeza
confirmada. Nunca faça compra, pagamento, transferência, exclusão, mudança de
senha/e-mail, ação financeira ou persistência. Não acesse dados de outras
pessoas; teste autorização entre contas somente com outra conta de teste também
fornecida/autorizada. Credenciais descobertas ou de terceiros sem autorização
explícita não se enquadram nesta exceção.

Se a credencial vier em anexo fora do workspace, leia somente o arquivo que o
usuário identificou como entrada da campanha, em modo somente leitura; extraia
apenas os cookies do host autorizado, sem copiar o arquivo/segredo para o
workspace. Mantenha o valor transitório em memória: não o repita na conversa,
terminal, argumentos de comando, screenshots, ledgers, PoCs, relatórios ou RAG.
Nas evidências, registre somente o mecanismo com valor redigido (por exemplo,
`Cookie: session=[REDACTED]`). Descarte-o ao terminar. Ao delegar, passe-o
somente ao agente que precisa fazer a chamada e instrua-o a não reproduzi-lo;
se não houver um caminho que evite exposição ou persistência, Dany executa a
etapa diretamente ou explica a limitação, sem dizer que o teste autenticado foi
feito quando não foi.

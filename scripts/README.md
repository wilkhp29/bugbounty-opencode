# Utilitários locais

O diagnóstico retorna `diagnostic_status` com `ok`, `warning` ou `incomplete`
para os códigos 0, 1 e 2. Uma execução sem confirmação ou uma sessão
principal sem resultado conhecido gera alerta no modo completo.

Ao alterar uma ficha de correção, inclusive ao restaurar uma versão antiga,
use uma nova referência de revisão humana ou salve o parecer como
`pendente` com `revisao` nula. A referência é única no histórico da ficha.

## Consultas ao caderno em português

Na raiz do projeto, execute `python3 scripts/study_notes.py perguntar`
e digite um pedido. Também é possível passar uma frase entre aspas.

~~~sh
python3 scripts/study_notes.py "Dany, liste minhas notas"
python3 scripts/study_notes.py "Leia a nota Banco"
python3 scripts/study_notes.py "Mostre o histórico da nota Banco"
python3 scripts/study_notes.py "Verifique a integridade do caderno"
python3 scripts/study_notes.py "Mostre os indicadores de correções"
python3 scripts/study_notes.py "Mostre o catálogo por CWE-122"
~~~

Use o título exato da nota, inclusive maiúsculas e acentos. A interpretação
usa regras locais para essas consultas e não envia a frase a um modelo.
Pedidos desconhecidos exibem uma mensagem de ajuda.

Os exemplos do README principal partem da raiz do repositório. Dentro de
qualquer subpasta deste clone, localize os arquivos com estes comandos.

```sh
git rev-parse --show-toplevel
git ls-tree --name-only HEAD:scripts
```

O primeiro comando mostra a raiz. O segundo lista os arquivos da pasta
incluídos no commit atual. Arquivos locais sem commit não aparecem nessa
lista. Se o Git informar que não encontrou um repositório, abra o terminal
na pasta do projeto.

Por padrão, o diagnóstico busca a sessão principal da Dany mais recente
que não esteja arquivada e corresponda exatamente ao diretório de trabalho.
Para consultar a raiz do projeto a partir de uma subpasta, informe a raiz
também no filtro.

~~~sh
raiz_projeto="$(git rev-parse --show-toplevel)"
python3 "$raiz_projeto/scripts/dany_health.py" --context-only --directory "$raiz_projeto"
~~~

Dentro de `scripts/`, o equivalente é
`python3 dany_health.py --context-only --directory ..`.
Se a sessão foi iniciada em outra pasta, passe essa pasta a `--directory`.
Use `--all-directories` para selecionar a sessão mais recente entre todos
os projetos. O filtro de diretório não se aplica ao histórico global do
9Router no diagnóstico completo.

O diagnóstico completo sinaliza `session_metrics_unavailable` e retorna
código 2 quando não consegue consultar os resultados das sessões ou os
erros das ferramentas. O modo de contexto dispensa essas consultas.

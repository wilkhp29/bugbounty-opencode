# Utilitários locais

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

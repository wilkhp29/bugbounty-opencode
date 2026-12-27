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

Para executar o diagnóstico de contexto a partir de qualquer subpasta do clone,
use `python3 "$(git rev-parse --show-toplevel)/scripts/dany_health.py" --context-only`.
Se já estiver em `scripts/`, use `python3 dany_health.py --context-only`.

O diagnóstico completo sinaliza `session_metrics_unavailable` e retorna
código 2 quando não consegue consultar os resultados das sessões ou os
erros das ferramentas. O modo de contexto dispensa essas consultas.

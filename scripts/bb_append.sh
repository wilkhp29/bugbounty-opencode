#!/usr/bin/env bash
# Append atômico e seguro para concorrência em arquivos JSONL compartilhados.
#
# Uso: scripts/bb_append.sh STATE/hypotheses.jsonl '{"id":"HYPO-1", ...}'
#
# Por que isso existe: quando 3 subagents rodam em paralelo (ex. 3 instâncias
# do agente `hypothesis` testando hipóteses diferentes ao mesmo tempo), todos
# podem tentar escrever no mesmo arquivo .jsonl no mesmo instante. Um `echo
# "..." >> arquivo` direto de dois processos ao mesmo tempo PODE intercalar
# bytes e corromper uma linha JSON. Este script usa `flock` (lock de arquivo
# no nível do kernel) para garantir que cada append aconteça por inteiro,
# um de cada vez — mesmo com múltiplos agentes escrevendo ao mesmo tempo.
#
# Modelo de dados: NUNCA reescreva um arquivo .jsonl para "atualizar" um
# registro existente. Para atualizar o estado de um ativo/hipótese/finding,
# dê APPEND de uma nova linha com o mesmo "id" e os campos atualizados —
# scripts/bb_lint.py sempre considera a ÚLTIMA linha de cada id como o
# estado atual (padrão event-sourcing). Isso é o que torna seguro rodar
# vários agentes em paralelo sem lock de escrita complexo.

set -euo pipefail

if [ "$#" -ne 2 ]; then
  echo "uso: $0 <arquivo.jsonl> '<linha json>'" >&2
  exit 2
fi

FILE="$1"
LINE="$2"
LOCKDIR="$(dirname "$FILE")/.locks"
mkdir -p "$LOCKDIR"
LOCKFILE="$LOCKDIR/$(basename "$FILE").lock"

# Valida que é JSON antes de gravar (evita corromper o arquivo com lixo)
python3 -c "import json,sys; json.loads(sys.argv[1])" "$LINE"

(
  flock -x 200
  echo "$LINE" >> "$FILE"
) 200>"$LOCKFILE"

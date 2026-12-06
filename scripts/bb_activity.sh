#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 4 ]]; then
  echo "Uso: $0 <asset_id> <item_exato_do_checklist> <ran|failed|blocked:motivo|n/a:structurally_not_applicable:motivo> <ferramenta_e_evidencia_curta>" >&2
  exit 2
fi
asset_id=$1
item=$2
result=$3
tool=$4

# Accept both the documented 4-field form (result + evidence) and the older
# common form where agents put a short explanation after `ran:`/`failed:`.
case "$result" in
  ran:*) tool="$tool; ${result#ran:}"; result=ran ;;
  failed:*) tool="$tool; ${result#failed:}"; result=failed ;;
esac
case "$result" in
  ran|failed) ;;
  blocked:*) [[ ${#result} -gt 8 ]] || { echo "blocked precisa de justificativa" >&2; exit 2; } ;;
  n/a:structurally_not_applicable:*) [[ ${#result} -gt 35 ]] || { echo "n/a estrutural precisa de justificativa" >&2; exit 2; } ;;
  *) echo "Resultado inválido: use ran, failed, blocked:motivo ou n/a:structurally_not_applicable:motivo" >&2; exit 2 ;;
esac
for field in "$asset_id" "$item" "$result" "$tool"; do
  if [[ "$field" == *"|"* || "$field" == *$'\n'* ]]; then
    echo "Campos não podem conter pipe ou nova linha" >&2
    exit 2
  fi
done

repo_root=$(cd "$(dirname "$0")/.." && pwd)
state_dir="${BB_STATE_DIR:-$repo_root/STATE}"
mkdir -p "$state_dir/.locks"
timestamp=$(date -u '+%Y-%m-%dT%H:%M:%SZ')
line="[$timestamp] recon | $asset_id | $item | $result | $tool"
printf '%s\n' "$line" | flock -x "$state_dir/.locks/activity.log.lock" tee -a "$state_dir/activity.log" >/dev/null

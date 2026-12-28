#!/usr/bin/env bash
# bb_activity.sh — registro de itens do checklist de cobertura por campanha.
#
# Uso:
#   BB_STATE_DIR="$state_dir" ./scripts/bb_activity.sh record <item-texto> <status> [--reason <motivo>] [--evidence <id>]
#
# Status validos:
#   attempted                 tentativa registrada
#   evidence-observed         evidencia observada (apenas com --evidence)
#   structurally-not-applicable  item incompatível com a arquitetura (apenas com --reason)
#   blocked                   tentativa impedida (apenas com --reason)
#   untested                  item não testado (default)
#   n/a nunca usado genericamente para mascarar bloqueio.
#
# Grava em $BB_STATE_DIR/activity.jsonl (uma linha por item), sem credenciais,
# tokens, corpos completos ou dados pessoais.
set -euo pipefail

STATE_DIR="${BB_STATE_DIR:?BB_STATE_DIR deve apontar para o STATE da campanha}"
ACTIVITY_FILE="$STATE_DIR/activity.jsonl"

cmd="${1:-}"
shift || true

record() {
  local item="$1" status="$2" reason="${3:-}" evidence="${4:-}"
  local ts
  ts=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  # item e reason são texto livre do usuário; credenciais/tokens são de responsabilidade de quem chama.
  # Não persistem valores secretos aqui; apenas o texto do item e metadados.
  python3 - "$item" "$status" "$reason" "$evidence" "$ts" "$ACTIVITY_FILE" <<'PY'
import json, sys, os
item, status, reason, evidence, ts, path = sys.argv[1:7]
valid = {"attempted","evidence-observed","structurally-not-applicable","blocked","untested"}
if status not in valid:
    print(json.dumps({"status":"invalid","reason":f"status invalido: {status}"}))
    sys.exit(2)
if status == "evidence-observed" and not evidence:
    print(json.dumps({"status":"invalid","reason":"evidence-observed requer --evidence"}))
    sys.exit(2)
if status in ("structurally-not-applicable","blocked") and not reason:
    print(json.dumps({"status":"invalid","reason":f"{status} requer --reason"}))
    sys.exit(2)
if status == "evidence-observed":
    note = {"evidence_id": evidence}
elif reason:
    note = {"reason": reason}
else:
    note = {}
row = {"ts": ts, "item": item, "status": status}
row.update(note)
with open(path, "a", encoding="utf-8") as fh:
    fh.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
print(json.dumps({"status":"ok","recorded":row}))
PY
}

case "$cmd" in
  record)
    status=""
    reason=""
    evidence=""
    item=""
    while [ $# -gt 0 ]; do
      case "$1" in
        --status) shift; status="$1";;
        --reason) shift; reason="$1";;
        --evidence) shift; evidence="$1";;
        *) if [ -z "$item" ]; then item="$1"; else echo "argumento inesperado: $1" >&2; exit 2; fi;;
      esac
      shift
    done
    [ -z "${item:-}" ] && { echo "uso: bb_activity.sh record <item> --status <st> [--reason <motivo>] [--evidence <id>]" >&2; exit 2; }
    record "$item" "$status" "$reason" "$evidence"
    ;;
  summary)
    python3 - "$ACTIVITY_FILE" <<'PY'
import json, sys
path = sys.argv[1]
try:
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
except FileNotFoundError:
    rows = []
counts = {}
for r in rows:
    counts[r.get("status","untested")] = counts.get(r.get("status","untested"),0) + 1
print(json.dumps({"total": len(rows), "counts": counts}, ensure_ascii=False))
PY
    ;;
  *)
    echo "uso: bb_activity.sh record <item> [--status <st>] [--reason <motivo>] [--evidence <id>]" >&2
    echo "       bb_activity.sh summary" >&2
    exit 2
    ;;
esac

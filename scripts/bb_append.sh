#!/usr/bin/env bash
# Safely append/merge one JSONL snapshot inside BB_STATE_DIR.
set -euo pipefail
if [ "$#" -ne 2 ]; then
  echo "usage: BB_STATE_DIR=/run/STATE $0 <ledger.jsonl|STATE/ledger.jsonl> '<json>'" >&2
  exit 2
fi
STATE_DIR="${BB_STATE_DIR:-}"
if [ -z "$STATE_DIR" ]; then
  echo "BB_STATE_DIR must point at the current run's STATE directory" >&2
  exit 2
fi
STATE_DIR="$(realpath -m "$STATE_DIR")"
FILE="$1"
case "$FILE" in
  STATE/*) FILE="${FILE#STATE/}" ;;
esac
case "$FILE" in
  */*|..|../*) echo "pass only a ledger filename inside STATE/" >&2; exit 2 ;;
esac
case "$FILE" in
  *.jsonl) ;;
  *) echo "ledger must end in .jsonl" >&2; exit 2 ;;
esac
mkdir -p "$STATE_DIR/.locks"
exec 9>"$STATE_DIR/.locks/$FILE.lock"
flock -x 9
python3 - "$STATE_DIR/$FILE" "$2" <<'PY'
import json, os, sys
path, raw = sys.argv[1:]
patch = json.loads(raw)
if not isinstance(patch, dict) or not patch.get('id'):
    raise SystemExit('record must be a JSON object with a non-empty id')
record = {}
if os.path.exists(path):
    with open(path, encoding='utf-8') as stream:
        for number, line in enumerate(stream, 1):
            if line.strip():
                try:
                    row = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise SystemExit(f'{path}:{number}: invalid existing JSONL: {exc}')
                if row.get('id') == patch['id']:
                    record.update(row)
record.update(patch)
with open(path, 'a', encoding='utf-8') as stream:
    stream.write(json.dumps(record, ensure_ascii=False) + '\n')
PY

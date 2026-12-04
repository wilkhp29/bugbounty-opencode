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
from datetime import datetime, timezone
path, raw = sys.argv[1:]
patch = json.loads(raw)
if not isinstance(patch, dict) or not patch.get('id'):
    raise SystemExit('record must be a JSON object with a non-empty id')
now = datetime.now(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')
patch['system_recorded_at'] = now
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
# Evidence is an audit record: once written, a finding's proof and conclusion
# cannot be rewritten later to make a linter pass. Correct the candidate's
# status/reason instead and preserve the original finding record.
if os.path.basename(path) == 'findings.jsonl':
    immutable = ('evidence', 'impact', 'repro_steps', 'stability_runs', 'poc_path')
    for key in immutable:
        if key in record and key in patch and record[key] != patch[key]:
            raise SystemExit(
                f"{path}: refusing to rewrite immutable finding field {key!r}; "
                "keep the original evidence and update candidate status/reason"
            )
record.update(patch)
if os.path.basename(path) == 'candidates.jsonl' and patch.get('status') == 'verified':
    if record.get('status') != 'verified' or not record.get('verified_at_system'):
        record['verified_at_system'] = now
with open(path, 'a', encoding='utf-8') as stream:
    stream.write(json.dumps(record, ensure_ascii=False) + '\n')
PY

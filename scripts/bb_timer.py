#!/usr/bin/env python3
"""Write a real UTC start/deadline into the current run's SCOPE.md."""
import argparse
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('--minutes', type=int, required=True)
args = parser.parse_args()
if args.minutes < 1 or args.minutes > 1440:
    raise SystemExit('--minutes must be between 1 and 1440')
state_dir = os.environ.get('BB_STATE_DIR')
if not state_dir:
    raise SystemExit('Set BB_STATE_DIR to the current run STATE directory')
scope = Path(state_dir).resolve() / 'SCOPE.md'
if not scope.is_file():
    raise SystemExit(f'SCOPE.md not found: {scope}')
start = datetime.now(timezone.utc).replace(microsecond=0)
deadline = start + timedelta(minutes=args.minutes)
start_s = start.strftime('%Y-%m-%dT%H:%M:%SZ')
deadline_s = deadline.strftime('%Y-%m-%dT%H:%M:%SZ')
text = scope.read_text(encoding='utf-8')
for key, value in [('started_at', start_s), ('deadline', deadline_s)]:
    pattern = re.compile(rf'(?im)^\s*(?:[-*]\s*)?(?:\*\*)?{key}(?:\*\*)?\s*[:=].*$')
    line = f'- **{key}**: {value}'
    if pattern.search(text):
        text = pattern.sub(line, text, count=1)
    else:
        text = text.rstrip() + '\n' + line + '\n'
scope.write_text(text, encoding='utf-8')
print(f'started_at={start_s}')
print(f'deadline={deadline_s}')

#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"
BIN="$PROJECT_DIR/rag/target/release/dany-rag"
if [[ -x "$BIN" ]]; then
  export DANY_RAG_ENV_FILE="${DANY_RAG_ENV_FILE:-$PROJECT_DIR/rag/.env}"
  exec "$BIN" "$@"
fi
printf 'Dany RAG is not built. Build it before the campaign with: %s/scripts/build-dany-rag.sh\n' "$PROJECT_DIR" >&2
exit 127

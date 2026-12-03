#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"
MANIFEST="$PROJECT_DIR/rag/Cargo.toml"
BIN="$PROJECT_DIR/rag/target/release/dany-rag"
if [[ -x "$BIN" ]]; then
  exec "$BIN" "$@"
fi
exec cargo run --quiet --release --manifest-path "$MANIFEST" -- "$@"

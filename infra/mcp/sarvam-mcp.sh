#!/bin/sh
# Starts the Sarvam MCP server with SARVAM_API_KEY read from the repo's .env.
# Only that one variable is read; .env is not executed.
set -eu
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
KEY="$(sed -n 's/^SARVAM_API_KEY=//p' "$ROOT/.env" | tail -n 1 | sed 's/[[:space:]]*#.*$//; s/^["'\'']//; s/["'\'']$//')"
if [ -z "$KEY" ]; then
  echo "SARVAM_API_KEY missing in $ROOT/.env" >&2
  exit 1
fi
export SARVAM_API_KEY="$KEY"
exec uvx sarvam-mcp

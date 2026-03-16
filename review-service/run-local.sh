#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8611}"

cd "$ROOT"
exec env HOST="$HOST" PORT="$PORT" python3 review-service/server.py

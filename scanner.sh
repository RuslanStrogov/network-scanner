#!/usr/bin/env bash
# =============================================================================
#  scanner.sh — cron-обёртка network-scanner
#  Сканирует все подсети, синхронизирует с реестром network-map, шлёт алерты.
# =============================================================================
set -uo pipefail
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

# токен Telegram (алерты) — из общего env Hermes
if [ -f ${HOME}/.hermes/.env ]; then
  set -a; . ${HOME}/.hermes/.env 2>/dev/null; set +a
fi

PROJ="~/network-scanner"
# интерпретатор с зависимостями (yaml, requests, fastapi)
PY="/usr/local/lib/hermes-agent/venv/bin/python3"
[ -x "$PY" ] || PY="$(command -v python3)"

cd "$PROJ" || exit 1
mkdir -p logs
exec "$PY" sync.py --quiet "$@"
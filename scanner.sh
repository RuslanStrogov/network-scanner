#!/usr/bin/env bash
# =============================================================================
#  scanner.sh — запуск network-scanner (cron/вручную).
#  Настройки — в окружении или в .env (см. .env.example).
# =============================================================================
set -uo pipefail
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ -f "$PROJ/.env" ]; then
  set -a; . "$PROJ/.env"; set +a
fi

PY="${SCANNER_PYTHON:-$(command -v python3)}"
cd "$PROJ" || exit 1
mkdir -p logs
exec "$PY" sync.py --quiet "$@"

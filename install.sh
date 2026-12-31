#!/usr/bin/env bash
# =============================================================================
#  install.sh — установка network-scanner как сервиса / таймера.
#
#  Использование:
#    ./install.sh systemd [--interval 5] [--api]   # Debian/Ubuntu (systemd --user)
#    ./install.sh cron    [--interval 5]           # Linux с cron
#    ./install.sh termux  [--interval 5]           # Android (Termux)
#    ./install.sh uninstall [systemd|cron|termux]  # всё или выбранное
#
#  Параметры:
#    --interval N   период запуска в минутах (по умолчанию 5)
#    --api          дополнительно установить сервис API/дашборда (systemd)
# =============================================================================
set -euo pipefail

PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODE="${1:-}"
shift || true

INTERVAL=5
WITH_API=0
while [ $# -gt 0 ]; do
  case "$1" in
    --interval) INTERVAL="${2:-5}"; shift 2 ;;
    --api)      WITH_API=1; shift ;;
    *) echo "Неизвестный параметр: $1" >&2; exit 2 ;;
  esac
done

say()  { printf '\033[1;36m▸\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31m✗\033[0m %s\n' "$*" >&2; exit 1; }

# ------------------------------------------------------------------ deps
ensure_venv() {
  if [ ! -x "$PROJ/.venv/bin/python" ]; then
    command -v python3 >/dev/null || die "Нет python3"
    say "Создаю .venv"
    python3 -m venv "$PROJ/.venv" || die "Не удалось создать venv (Debian/Ubuntu: apt install python3-venv)"
  fi
  if ! "$PROJ/.venv/bin/python" -c "import fastapi, yaml, requests" >/dev/null 2>&1; then
    say "Устанавливаю зависимости"
    "$PROJ/.venv/bin/pip" install -q -r "$PROJ/requirements.txt"
  fi
  command -v nmap >/dev/null || warn "nmap не найден — установите его (apt install nmap / pkg install nmap)"
}

# ------------------------------------------------------------------ systemd
install_systemd() {
  ensure_venv
  local unit_dir="$HOME/.config/systemd/user"
  mkdir -p "$unit_dir"

  say "Пишу systemd user units в $unit_dir"
  cat > "$unit_dir/network-scanner.service" <<EOF
[Unit]
Description=network-scanner — скан локальной сети и алерты
After=network-online.target

[Service]
Type=oneshot
WorkingDirectory=$PROJ
ExecStart=$PROJ/scanner.sh
EOF

  cat > "$unit_dir/network-scanner.timer" <<EOF
[Unit]
Description=network-scanner — запуск каждые ${INTERVAL} мин

[Timer]
OnBootSec=1min
OnUnitActiveSec=${INTERVAL}min
AccuracySec=30s

[Install]
WantedBy=timers.target
EOF

  systemctl --user daemon-reload
  systemctl --user enable --now network-scanner.timer
  loginctl enable-linger "$USER" 2>/dev/null || warn "enable-linger не удался — таймер остановится после выхода из сессии"
  say "Таймер включён:"
  systemctl --user --no-pager list-timers network-scanner.timer || true

  if [ "$WITH_API" = 1 ]; then
    cat > "$unit_dir/network-scanner-api.service" <<EOF
[Unit]
Description=network-scanner API + дашборд
After=network-online.target

[Service]
Type=simple
WorkingDirectory=$PROJ
ExecStart=$PROJ/.venv/bin/python -m api.rest
Restart=on-failure

[Install]
WantedBy=default.target
EOF
    systemctl --user daemon-reload
    systemctl --user enable --now network-scanner-api.service
    say "API включён: $(grep -E '^API_HOST|^API_PORT' "$PROJ/.env" 2>/dev/null | tr '\n' ' ' || echo 'http://127.0.0.1:8090')"
  fi
}

uninstall_systemd() {
  local unit_dir="$HOME/.config/systemd/user"
  systemctl --user disable --now network-scanner.timer 2>/dev/null || true
  systemctl --user disable --now network-scanner-api.service 2>/dev/null || true
  rm -f "$unit_dir/network-scanner.service" "$unit_dir/network-scanner.timer" \
        "$unit_dir/network-scanner-api.service"
  systemctl --user daemon-reload 2>/dev/null || true
  say "systemd units удалены"
}

# ------------------------------------------------------------------ cron
install_cron() {
  ensure_venv
  command -v crontab >/dev/null || die "crontab не найден (apt install cron)"
  local line="*/${INTERVAL%%.*} * * * * $PROJ/scanner.sh >> $PROJ/logs/cron.log 2>&1"
  mkdir -p "$PROJ/logs"
  local cur
  cur="$(crontab -l 2>/dev/null || true)"
  printf '%s\n' "$cur" | grep -v "network-scanner/scanner.sh" > /tmp/.ns-cron.$$ || true
  printf '%s\n' "$line" >> /tmp/.ns-cron.$$
  crontab /tmp/.ns-cron.$$
  rm -f /tmp/.ns-cron.$$
  if [ $((60 % INTERVAL)) -ne 0 ]; then
    warn "cron умеет только N, делящее 60 (1, 2, 3, 4, 5, 6, 10, 12, 15, 20, 30). Сейчас */${INTERVAL}."
  fi
  say "Запись в crontab добавлена:"
  crontab -l | grep "network-scanner/scanner.sh" || true
}

uninstall_cron() {
  local cur
  cur="$(crontab -l 2>/dev/null || true)"
  [ -n "$cur" ] || { say "crontab пуст"; return; }
  printf '%s\n' "$cur" | grep -v "network-scanner/scanner.sh" | crontab -
  say "Запись network-scanner удалена из crontab"
}

# ------------------------------------------------------------------ termux (Android)
install_termux() {
  command -v pkg >/dev/null || die "Это не Termux (нет pkg)"
  say "Termux: ставлю python, nmap, cronie"
  pkg install -y python nmap cronie || true
  ensure_venv
  mkdir -p "$PROJ/logs"

  local line="*/${INTERVAL%%.*} * * * * $PROJ/scanner.sh >> $PROJ/logs/cron.log 2>&1"
  local cur
  cur="$(crontab -l 2>/dev/null || true)"
  printf '%s\n' "$cur" | grep -v "network-scanner/scanner.sh" > /tmp/.ns-cron.$$ || true
  printf '%s\n' "$line" >> /tmp/.ns-cron.$$
  crontab /tmp/.ns-cron.$$
  rm -f /tmp/.ns-cron.$$

  # crond: через termux-services (sv), иначе просто фоном
  if command -v sv >/dev/null 2>&1; then
    sv-enable crond 2>/dev/null || true
  elif ! pgrep -x crond >/dev/null 2>&1; then
    nohup crond >/dev/null 2>&1 &
  fi

  say "Готово. Не забудьте: termux-wake-lock (чтобы Android не усыплял cron)."
  crontab -l | grep "network-scanner/scanner.sh" || true
}

uninstall_termux() {
  local cur
  cur="$(crontab -l 2>/dev/null || true)"
  [ -n "$cur" ] && printf '%s\n' "$cur" | grep -v "network-scanner/scanner.sh" | crontab - || true
  say "Запись network-scanner удалена из crontab"
}

# ------------------------------------------------------------------ dispatch
case "$MODE" in
  systemd)   install_systemd ;;
  cron)      install_cron ;;
  termux)    install_termux ;;
  uninstall)
    uninstall_systemd
    uninstall_cron
    uninstall_termux
    ;;
  *)
    sed -n '2,14p' "$0"
    exit 2
    ;;
esac

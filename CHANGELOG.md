# Changelog

## [0.4.1] - 2026-12-31 — установка сервисом, публикация
### Added
- `install.sh` — установка как сервиса/крона: `systemd --user` (с таймером), `cron`,
  `termux` (Android), `uninstall`; опции `--interval N`, `--api`.
- `deploy/windows/install.ps1`, `uninstall.ps1` — задача Windows Task Scheduler.
- CI (`.github/workflows/ci.yml`), шаблоны issue, `CONTRIBUTING.md`, `SECURITY.md`.
- Качественный README: установка, конфигурация, сервисы (Linux/Windows/Android), MCP, API.

## [0.4.0] - 2026-12-31 — конфигурация через окружение + MCP
### Added
- `config.py` — конфигурация только из переменных окружения (`.env` рядом с проектом),
  без личных файлов; все параметры описаны в `.env.example`.
- `mcp_server.py` — MCP-сервер (stdio): `network_health`, `network_devices`, `network_device`,
  `network_device_history`, `network_events`, `network_scan`.
- `sync.run_scan()` — вызываемая функция сканирования (используется CLI и MCP).
- `.env.example` — шаблон конфигурации.
### Changed
- `sync.py`, `api/rest.py` — читают конфиг через `config.load_config()` вместо `config.yaml`.
- `scanner.sh` — обёртка без привязки к внешним путям: подхватывает проектный `.env`.
- Убраны `config.yaml` / `config.example.yaml` из дерева (заменены `.env.example`).
- Убраны упоминания личной инфраструктуры/брендинга из README и кода.

## [0.3.0] - 2026-11-07 — умный алертинг
### Added
- `scanner/identity.py` — стабильный fingerprint устройства (MAC → composite → weak),
  детект локально-администрируемого (рандом) MAC. IP больше не идентификатор.
- `scanner/alerting.py` — классификация событий: `first_ever`, `foreign_persistent`,
  `critical_offline`, `resident_come/go`, `identity_change`, `new_random`, `no_identity`,
  `burst`; решение о канале instant / digest / silent.
- `notifications/telegram.py` — ретраи с backoff и корректная обработка 429; `alert_event()`,
  `alert_digest()`.
- SQLite: колонки `fingerprint`, `mac_random`, `household`, `first_seen_ip`, `urgency`;
  таблицы `alerts` (cooldown), `digest_buffer` (сводка), авто-миграция старой БД.
- `tests/test_alerting.py` — 9 юнит-тестов (идентичность + классификация).
- `sync.py --dry-run` — прогон без отправки в Telegram.
### Changed
- `sync.py` — маршрутизация алертов: мгновенно только реально новое / чужое / critical;
  обычное — дайджестом раз в час; устройства без признаков идентичности — молча (только запись).
  Пустая сводка не отправляется. Cooldown на fingerprint, тихие часы.
- `scanner/core.py` — reverse DNS (убран `-n`) → hostname в алертах; добор MAC из
  ARP-кэша ядра (`/proc/net/arp`); расчёт fingerprint при обогащении.
- `config.yaml` — блок `notifications.mode/digest_interval_minutes/min_seen_for_foreign_alert/`
  `alert_cooldown_minutes/quiet_hours/burst_threshold`, `scanner.reverse_dns/arp_fill`.
### Fixed
- Причины «тип неизвестен / MAC не определён» из `docs/ALERTING-PLAN.md` §1.

## [Unreleased] — план умного алертинга
### Added
- `docs/ALERTING-PLAN.md` — план v0.3: fingerprint-идентичность, классы событий
  (silent / digest / instant), антишум, детект «житель пришёл-ушёл» и «чужое устройство
  в сети» (Wi-Fi compromise). Диагностика причин «тип неизвестен / MAC не определён».
### Changed
- README roadmap переразмечен под v0.3 (умный алертинг) → v0.3.1 (baseline) → v0.4 (WS) → v0.5 (граф) → v0.6 (агенты).

## [0.2.0] - 2026-10-25
### Added
- Мультиподсеть: `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` (config.yaml).
- `scanner/oui.py` — определение производителя по MAC (IEEE oui/mam/oui36, офлайн CSV в `data/ieee/`).
- `scanner/registry.py` — загрузка канонического реестра `network-map/registry/devices.yaml`.
- `scanner/core.py` — переписан: разбор `nmap -sn`, MAC/hostname, слияние с реестром, fallback MAC/вендор из реестра.
- `storage/sqlite_storage.py` — история наблюдений и событий (SQLite).
- `storage/file_storage.py` — `data/state.json` + snapshots.
- `sync.py` — единая точка запуска: скан → реестр → state → SQLite → Telegram-алерты → diff.
- `api/rest.py` — FastAPI: `/api/health|subnets|state|devices|devices/{ip}|history|events`, `POST /api/scan` + встроенный дашборд.
- `tools/oui_lookup.py` — CLI-резолвер вендоров; `tools/fetch_oui.sh` — обновление базы IEEE.
- `scanner.sh` — cron-обёртка (подхват `TELEGRAM_BOT_TOKEN`, выбор интерпретатора).
- systemd user unit `network-scanner-api.service`.

### Changed
- `config.yaml` — новая схема (subnets[], registry, storage, notifications.token_env, api).
- `network-scan.py` — делегирует в `sync.py` (обратная совместимость).
- `notifications/telegram.py` — токен из env, свойство `enabled`.

## [0.1.0] - 2026-06-28
### Added
- Initial project structure (architecture blueprint)
- config.yaml, requirements.txt, README.md
- scanner/core.py (Device + NetworkScanner), notifications/telegram.py
- Legacy shell script preserved as network-scan-legacy.sh
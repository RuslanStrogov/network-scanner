# Changelog

## [Unreleased] — план умного алертинга
### Added
- `docs/ALERTING-PLAN.md` — план v0.3: fingerprint-идентичность, классы событий
  (silent / digest / instant), антишум, детект «житель пришёл-ушёл» и «чужое устройство
  в сети» (Wi-Fi compromise). Диагностика причин «тип неизвестен / MAC не определён».
### Changed
- README roadmap переразмечен под v0.3 (умный алертинг) → v0.3.1 (baseline) → v0.4 (WS) → v0.5 (граф) → v0.6 (агенты).

## [0.2.0] - 2026-10-25
### Added
- Мультиподсеть: `198.51.100.0/24`, `198.51.100.0/24`, `203.0.113.0/24` (config.yaml).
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
<div align="center">

  <h1>🛰️ Network Scanner</h1>

  <p>Сканер локальной сети с детектом изменений: nmap → OUI → реестр устройств → diff → Telegram-алерты.</p>
  <p>SQLite-история · REST API и дашборд · MCP-сервер для AI-агентов · запуск как сервис на Linux, Windows и Android.</p>

  [![CI](https://github.com/RuslanStrogov/network-scanner/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)
  [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
  ![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)
  ![nmap](https://img.shields.io/badge/nmap-required-green.svg)
  ![MCP](https://img.shields.io/badge/MCP-server-6E56CF.svg)

</div>

---

## Что это

**network-scanner** — self-hosted мониторинг сети: раз в N минут обходит подсети `nmap -sn`,
резолвит производителей по MAC (IEEE OUI офлайн), сливает с реестром устройств, считает
разницу с прошлым сканом, пишет историю в SQLite и присылает в Telegram только то, что
действительно важно: новое устройство, пропажу критичного, всплеск новых MAC.

Плюс к этому — **REST API с веб-дашбордом** и **MCP-сервер**, через который AI-агент
(Hermes Agent, Claude Code, Cursor и др.) умеет спрашивать «что в сети» и запускать скан.

Личные адреса и токены в репозиторий не попадают: конфигурация — только из переменных
окружения (`.env`), шаблон — [`.env.example`](.env.example).

---

## Возможности

| | |
|---|---|
| 🔍 **Мультиподсеть** | Обход нескольких подсетей за один проход (`nmap -sn`) |
| 🏷️ **Производитель по MAC** | IEEE OUI офлайн (`data/ieee/`), пометка рандомных MAC |
| 📇 **Реестр устройств** | Опциональный YAML: IP, MAC, вендор, тип, роль, criticality, порты |
| 📊 **Diff** | Новые / пропавшие / сменившие IP относительно прошлого скана |
| 💾 **История** | `state.json` (текущее состояние) + SQLite (отпечатки, события, алерты) |
| 🧬 **Fingerprint** | Стабильный `device_id` (MAC → composite), устойчив к смене IP |
| 🔕 **Умный алертинг** | `instant` / `digest` / `silent`, cooldown, тихие часы, антишум |
| 🚨 **Детект чужого** | Всплеск новичков, foreign-persistent, рандом-MAC |
| 📢 **Telegram** | Новые устройства, offline критичных, суточная сводка |
| 🌐 **API + дашборд** | FastAPI + встроенная веб-панель на `:8090` |
| 🤖 **MCP-сервер** | 6 инструментов для AI-агента (stdio, FastMCP) |

---

## Как это работает

```
$ ./scanner.sh

[01:38:12] Реестр: ~/network-map/registry/devices.yaml (12 устройств)
[01:38:51] Найдено up: 34 | в реестре: 34 | вне реестра: 0
[01:38:51] state → data/state.json
[01:38:51] Изменения: +2 новых, -1 пропавших; алертов: 1
```

```
┌──────────────┐   ┌──────────────┐   ┌──────────────┐   ┌──────────────┐
│  nmap scan   │──▶│ OUI resolver │──▶│   registry   │──▶│  state.json  │
│ (LAN/VPN)    │   │  (IEEE OUI)  │   │  merge       │   │  + SQLite    │
└──────────────┘   └──────────────┘   └──────┬───────┘   └──────┬───────┘
                                             │                  │
                                     ┌───────▼───────┐   ┌──────▼───────┐
                                     │ diff → Telegram│   │  FastAPI +   │
                                     │   alerts       │   │  dashboard   │
                                     └────────────────┘   └──────────────┘
```

---

## Установка

Требования: **Python 3.10+**, системный **nmap** (`apt install nmap` / `brew install nmap` /
`pkg install nmap` в Termux), `git`.

```bash
git clone https://github.com/RuslanStrogov/network-scanner.git
cd network-scanner

python3 -m venv .venv
. .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

cp .env.example .env
$EDITOR .env                  # подсети, Telegram, интервал
```

Минимум для старта — задать `SCANNER_SUBNETS`:

```dotenv
SCANNER_SUBNETS=192.0.2.0/24
```

Проверка:

```bash
./scanner.sh --dry-run
```

---

## Конфигурация

Все настройки — переменные окружения или файл `.env` в корне проекта (в `.gitignore`).
Полный список с комментариями — [`.env.example`](.env.example).

| Переменная | По умолчанию | Описание |
|---|---|---|
| `SCANNER_SUBNETS` | `192.0.2.0/24` | Подсети через запятую |
| `SCANNER_SUBNET_LABELS` | `{}` | Названия подсетей, JSON |
| `SCANNER_INTERVAL_MINUTES` | `5` | Период (информативно, для cron/таймера) |
| `SCANNER_TIMEOUT` | `180` | Таймаут nmap, сек |
| `SCANNER_REVERSE_DNS` | `true` | Обратный DNS → hostname |
| `SCANNER_ARP_FILL` | `true` | Добор MAC из ARP-кэша (`/proc/net/arp`, `ip neigh`) |
| `SCANNER_REGISTRY_PATH` | — | YAML-реестр устройств (опционально) |
| `SCANNER_STATE_PATH` | `./data/state.json` | Файл текущего состояния |
| `SCANNER_SQLITE` | `true` | Вести историю в SQLite |
| `SCANNER_SQLITE_PATH` | `./data/scanner.db` | Путь к БД |
| `TELEGRAM_ENABLED` | `false` | Включить Telegram-алерты |
| `TELEGRAM_BOT_TOKEN` | — | Токен бота (`@BotFather`) |
| `TELEGRAM_CHAT_ID` | — | Чат/канал (число, для канала с `-100…`) |
| `TELEGRAM_TOPIC_ID` | — | Топик в супергруппе (опционально) |
| `NOTIFY_MODE` | `hybrid` | `instant` / `digest` / `hybrid` |
| `NOTIFY_DIGEST_AT` | `21:00` | Время суточной сводки |
| `NOTIFY_MIN_SEEN_FOREIGN` | `3` | Сколько раз «чужое» устройство должно появиться для алерта |
| `NOTIFY_COOLDOWN_MINUTES` | `180` | Cooldown по fingerprint |
| `NOTIFY_QUIET_UNKNOWN` | `true` | Молчать по устройствам без признаков идентичности |
| `NOTIFY_QUIET_HOURS` | `23:00-08:00` | Тихие часы (instant-алерты копятся до утра, critical — сразу) |
| `NOTIFY_BURST_THRESHOLD` | `5` | Кол-во новичков за прокс → «возможна компрометация» |
| `NOTIFY_CRITICAL_DEVICES` | — | IP критичных устройств через запятую |
| `API_HOST` / `API_PORT` | `127.0.0.1` / `8090` | Адрес API и дашборда |
| `SCANNER_PYTHON` | — | Явный интерпретатор для `scanner.sh` (если нужен venv) |

> ⚠️ `TELEGRAM_BOT_TOKEN`, адреса подсетей и пути к реестру — личные данные:
> держите их только в `.env` (в `.gitignore`) или в окружении сервиса.

---

## Запуск вручную

```bash
./scanner.sh                 # один проход по всем подсетям
./scanner.sh --dry-run       # без отправки в Telegram
./scanner.sh --quiet         # без вывода (удобно для cron/таймера)

python3 sync.py              # то же самое напрямую
python3 -m api.rest          # API + дашборд → http://127.0.0.1:8090
```

---

## Запуск как сервис и по расписанию

В репозитории есть готовый установщик — он создаёт venv, ставит зависимости и настраивает
периодический запуск под вашу ОС.

### Debian / Ubuntu (systemd --user, рекомендовано)

```bash
./install.sh systemd                 # каждые 5 минут
./install.sh systemd --interval 15   # другой интервал
./install.sh systemd --api           # + сервис API/дашборда
```

Что делает: создаёт `~/.config/systemd/user/network-scanner.{service,timer}`, включает
таймер и `loginctl enable-linger`. Управление:

```bash
systemctl --user list-timers network-scanner.timer
systemctl --user start network-scanner.service        # запустить сейчас
journalctl --user -u network-scanner.service -n 50    # логи
```

### Debian / Ubuntu / любой Linux с cron

```bash
./install.sh cron --interval 5
```

Скрипт аккуратно добавляет строку в `crontab` (прочие записи не трогает) и складывает
вывод в `logs/cron.log`. Существующий крон у вас остаётся как есть.

### Windows (Task Scheduler, PowerShell от админа/пользователя)

```powershell
# зависимости (один раз)
py -3 -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# регистрация задачи: каждые 5 минут
powershell -ExecutionPolicy Bypass -File .\deploy\windows\install.ps1

# опции
powershell -ExecutionPolicy Bypass -File .\deploy\windows\install.ps1 -IntervalMinutes 15
powershell -ExecutionPolicy Bypass -File .\deploy\windows\install.ps1 -Api

# удалить
.\deploy\windows\uninstall.ps1
```

Задача `network-scanner` запускает `python.exe sync.py --quiet` в папке проекта;
работает от текущего пользователя, подхватывает `.env`. Требуется установленный
[nmap для Windows](https://nmap.org/download.html).

### Android (Termux)

```bash
pkg update && pkg upgrade
./install.sh termux          # поставит python, nmap, cronie и добавит запись в crontab
termux-wake-lock             # чтобы Android не усыплял cron
```

Дальше — как обычно: `./scanner.sh --dry-run`. Для стабильного фонового cron используйте
`termux-services` (`pkg install termux-services`, затем `sv-enable crond`).

### Удалить сервис/крон

```bash
./install.sh uninstall
```

---

## MCP-сервер

`mcp_server.py` — stdio MCP-сервер: отдаёт агенту сводку по сети, устройства, историю,
события и умеет запускать скан.

```bash
# Hermes Agent
hermes mcp add network-scanner -- /path/to/network-scanner/.venv/bin/python \
                                /path/to/network-scanner/mcp_server.py
```

```jsonc
// Claude Desktop / Claude Code / Cursor (mcpServers)
{
  "network-scanner": {
    "command": "/path/to/network-scanner/.venv/bin/python",
    "args": ["/path/to/network-scanner/mcp_server.py"]
  }
}
```

| Инструмент | Что делает |
|---|---|
| `network_health` | Время последнего скана, счётчики (всего/online/известные/новые) |
| `network_devices` | Список устройств; фильтры `subnet`, `status`, `known`, `query` |
| `network_device` | Карточка устройства по IP |
| `network_device_history` | История up/down по IP (из SQLite) |
| `network_events` | Последние события (новые, пропавшие, алерты) |
| `network_scan` | Запустить скан сейчас (`dry_run=True` по умолчанию) |

---

## REST API и дашборд

```bash
python3 -m api.rest      # http://127.0.0.1:8090/
```

| Метод | Endpoint | Назначение |
|---|---|---|
| GET | `/` | веб-дашборд |
| GET | `/api/health` | живость + сводка |
| GET | `/api/subnets` | список подсетей |
| GET | `/api/state` | всё состояние (для дашборда) |
| GET | `/api/devices?subnet=&status=&known=&criticality=&q=` | фильтры |
| GET | `/api/devices/{ip}` | карточка устройства |
| GET | `/api/devices/{ip}/history` | история up/down |
| GET | `/api/events` | лента событий |
| POST | `/api/scan` | ручной скан |

---

## Реестр устройств (опционально)

Если `SCANNER_REGISTRY_PATH` указывает на YAML-файл, сканер обогащает данные и делит
устройства на «свои» и «чужие»:

```yaml
devices:
  - ip: 192.0.2.1
    mac: "aa:bb:cc:dd:ee:01"
    vendor: Router
    type: router
    role: main gateway
    criticality: critical
    ports: [22, 443]
```

- Устройство матчится по `ip`, при смене IP — по `mac`.
- Файл опционален: без него сканер работает в режиме «всё незнакомое — новое».
- Менять реестр сканер не умеет — только читает.

---

## Структура проекта

```
network-scanner/
├── scanner/
│   ├── core.py         # скан подсетей, разбор nmap, слияние с реестром
│   ├── models.py       # Device / ScanResult
│   ├── oui.py          # производитель по MAC (IEEE oui/mam/oui36)
│   ├── identity.py     # fingerprint устройства
│   ├── alerting.py     # классификация событий и маршрутизация алертов
│   └── registry.py     # загрузка YAML-реестра
├── storage/
│   ├── file_storage.py   # state.json + snapshots сканов
│   └── sqlite_storage.py # observations / devices / events
├── notifications/telegram.py
├── api/rest.py         # FastAPI + встроенный дашборд
├── tools/
│   ├── oui_lookup.py   # CLI-резолвер вендоров
│   └── fetch_oui.sh    # обновление базы IEEE
├── deploy/windows/     # install.ps1 / uninstall.ps1 (Task Scheduler)
├── data/ieee/          # офлайн-база OUI
├── docs/ALERTING-PLAN.md
├── tests/
├── config.py           # конфигурация из env/.env
├── sync.py             # главная точка входа (cron / сервис / MCP)
├── mcp_server.py       # MCP-сервер (stdio)
├── scanner.sh          # обёртка для cron/таймера
├── install.sh          # systemd / cron / termux
├── .env.example
└── requirements.txt
```

---

## Тесты

```bash
pip install pytest
python -m pytest -q tests/
```

CI (GitHub Actions) гоняет тесты на Python 3.11 и 3.12 — см. [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

---

## Roadmap

- [x] v0.2 — мультиподсеть, OUI, реестр, SQLite, Telegram, REST, дашборд
- [x] v0.3 — умный алертинг: fingerprint-идентичность, silent/digest/instant → [`docs/ALERTING-PLAN.md`](docs/ALERTING-PLAN.md)
- [x] v0.4 — конфигурация через env/.env, MCP-сервер, установка сервисом (systemd / cron / Windows / Termux)
- [ ] v0.5 — WebSocket `/ws/live`, граф топологии
- [ ] v0.6 — агенты (node_exporter), DHCP-лизы/ARP роутера
- [ ] v1.0 — Prometheus/Grafana, пассивный анализ (ntopng)

---

## Лицензия

[MIT](LICENSE) © Ruslan Strogov

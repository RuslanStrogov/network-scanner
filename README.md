<div align="center">

  <h1>🛰️ Network Scanner</h1>
  <p>Мониторинг сети и обнаружение изменений: nmap · OUI · реестр устройств · Telegram-алерты · SQLite · REST API · MCP.</p>

  <p>
    <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>
    <img src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI"/>
    <img src="https://img.shields.io/badge/nmap-00A86B?style=for-the-badge&logoColor=white" alt="nmap"/>
    <img src="https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite"/>
    <img src="https://img.shields.io/badge/Telegram-26A5E4?style=for-the-badge&logo=telegram&logoColor=white" alt="Telegram"/>
    <img src="https://img.shields.io/badge/License-MIT-22C55E?style=for-the-badge" alt="MIT"/>
    <img src="https://img.shields.io/badge/MCP-server-6E56CF?style=for-the-badge" alt="MCP"/>
  </p>

</div>

---

## ✨ Возможности

| Фича | Описание |
|------|----------|
| 🔍 Мультиподсеть | Обход нескольких подсетей (LAN, гостевые, удалённые), `nmap -sn` |
| 🏷️ Производитель по MAC | Резолв вендора по IEEE OUI (офлайн CSV), отметка рандом-MAC |
| 📇 Реестр устройств | Опциональное слияние с YAML-реестром известных устройств |
| 📊 Сравнение | Diff с предыдущим сканом: новые / пропавшие |
| 💾 Хранение | `data/state.json` (текущее) + SQLite (история, события) |
| 📢 Уведомления | Telegram при новых устройствах / offline критичных |
| 🧬 Fingerprint | Стабильный `device_id` (MAC → composite), устойчивый к смене IP |
| 🔕 Умный алертинг | Классы silent / digest / instant, антишум, cooldown, тихие часы |
| 🚨 Детект чужого | Всплеск новичков, foreign-persistent, рандом-MAC |
| 🌐 API + дашборд | FastAPI + встроенный веб-дашборд на `:8090` |
| 🤖 MCP-сервер | Инструменты для AI-агента (`mcp_server.py`, stdio) |

---

## 🎯 Как работает

```
$ ./scanner.sh

[01:38:51] Реестр: ~/network-map/registry/devices.yaml (12 устройств)
[01:38:14] Найдено up: 34 | в реестре: 34 | вне реестра: 0
[01:38:14] state → data/state.json
[01:38:14] Изменения: +2 новых, -1 пропавших; алертов: 1
```

Каждый запуск: `nmap -sn` по всем подсетям → MAC/hostname → резолв вендора по OUI →
слияние с реестром (если задан) → запись состояния и истории → diff → Telegram-алерты.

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

## 🛠️ Технологии

| Компонент | Технология |
|-----------|------------|
| Сканирование | `nmap` (CLI: `-sn`) |
| OUI/вендоры | IEEE `oui.csv` / `mam.csv` / `oui36.csv` (офлайн) |
| REST API | `FastAPI` + `uvicorn` |
| Хранение | `SQLite` (история) + JSON (состояние) |
| Уведомления | Telegram Bot API |
| MCP | `mcp` (stdio-сервер) |

---

## 📦 Установка

```bash
git clone https://github.com/<your-account>/network-scanner.git
cd network-scanner
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
# требуется системный nmap
cp .env.example .env
$EDITOR .env        # подсети, пути, Telegram — всё в переменных окружения
```

---

## ⚙️ Конфигурация

Все параметры — переменные окружения (или файл `.env` рядом с проектом, он в `.gitignore`).
Полный список с дефолтами — в [`.env.example`](.env.example).

| Переменная | Назначение | Дефолт |
|------------|------------|--------|
| `SCANNER_SUBNETS` | Подсети через запятую | `192.0.2.0/24` |
| `SCANNER_SUBNET_LABELS` | Названия подсетей (JSON) | `{}` |
| `SCANNER_INTERVAL_MINUTES` | Интервал (для cron) | `5` |
| `SCANNER_TIMEOUT` | Таймаут nmap, сек | `180` |
| `SCANNER_REVERSE_DNS` | Обратный DNS → hostname | `true` |
| `SCANNER_ARP_FILL` | Добор MAC из ARP-кэша | `true` |
| `SCANNER_REGISTRY_PATH` | YAML-реестр устройств (опционально) | — |
| `SCANNER_STATE_PATH` | Файл состояния | `./data/state.json` |
| `SCANNER_SQLITE` / `SCANNER_SQLITE_PATH` | История в SQLite | `true` / `./data/scanner.db` |
| `TELEGRAM_ENABLED` | Включить Telegram-алерты | `false` |
| `TELEGRAM_BOT_TOKEN` | Токен бота | — |
| `TELEGRAM_CHAT_ID` / `TELEGRAM_TOPIC_ID` | Чат / топик | — |
| `NOTIFY_MODE` | `instant` / `digest` / `hybrid` | `hybrid` |
| `NOTIFY_DIGEST_AT` | Время суточной сводки | `21:00` |
| `NOTIFY_COOLDOWN_MINUTES` | Cooldown по fingerprint | `180` |
| `NOTIFY_QUIET_HOURS` | Тихие часы для instant | `23:00-08:00` |
| `NOTIFY_CRITICAL_DEVICES` | Критичные IP через запятую | — |
| `API_HOST` / `API_PORT` | Адрес дашборда/API | `127.0.0.1` / `8090` |

---

## 🚀 Запуск

```bash
./scanner.sh              # один проход
./scanner.sh --dry-run    # без отправки в Telegram

# API + дашборд
python3 -m api.rest       # http://127.0.0.1:8090
# или: uvicorn api.rest:app --host 127.0.0.1 --port 8090
```

**Cron** (`crontab -e`):

```cron
*/15 * * * * /path/to/network-scanner/scanner.sh >> /path/to/network-scanner/logs/cron.log 2>&1
```

---

## 🤖 MCP-сервер

`mcp_server.py` — stdio MCP-сервер, даёт агенту доступ к сканеру и его данным.

```bash
# пример подключения (Hermes Agent)
hermes mcp add network-scanner -- python3 /path/to/network-scanner/mcp_server.py
```

Инструменты:

| Инструмент | Что делает |
|------------|------------|
| `network_health` | Сводка: время скана, счётчики (всего/online/новые) |
| `network_devices` | Список устройств (фильтры: subnet, status, known, query) |
| `network_device` | Карточка устройства по IP |
| `network_device_history` | История up/down по IP (SQLite) |
| `network_events` | Последние события (новые/пропавшие/алерты) |
| `network_scan` | Запустить скан сейчас (по умолчанию `dry_run=True`) |

---

## 🔌 API

| Метод | Endpoint | Назначение |
|-------|----------|------------|
| GET  | `/` | дашборд |
| GET  | `/api/health` | живость + сводка |
| GET  | `/api/subnets` | список подсетей |
| GET  | `/api/state` | всё состояние (для дашборда) |
| GET  | `/api/devices?subnet=&status=&known=&criticality=&q=` | фильтры |
| GET  | `/api/devices/{ip}` | карточка устройства |
| GET  | `/api/devices/{ip}/history` | история up/down |
| GET  | `/api/events` | лента событий |
| POST | `/api/scan` | ручной скан |

---

## 📇 Реестр устройств (опционально)

Если `SCANNER_REGISTRY_PATH` указывает на YAML-файл, сканер обогатит данные и посчитает
«свои/чужие» устройства:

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

Учёт ведётся по `ip`, при смене — по `mac`.

---

## 🗂 Структура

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
├── api/rest.py         # FastAPI + встроенный дашборд (HTML/JS)
├── tools/
│   ├── oui_lookup.py   # CLI-резолвер вендоров
│   └── fetch_oui.sh    # обновление базы IEEE
├── data/ieee/          # offline-база OUI
├── config.py           # загрузка конфигурации из env/.env
├── sync.py             # ⭐ главная точка запуска (cron/ручной/MCP)
├── mcp_server.py       # MCP-сервер (stdio)
├── scanner.sh          # cron-обёртка
└── .env.example        # пример переменных окружения
```

---

## 🧪 Тесты

```bash
python3 -m pytest -q tests/
```

---

## 🗺️ Roadmap

- [x] v0.2 — мультиподсеть, OUI, реестр, SQLite, Telegram, REST, дашборд
- [x] v0.3 — умный алертинг: fingerprint-идентичность, silent/digest/instant → [`docs/ALERTING-PLAN.md`](docs/ALERTING-PLAN.md)
- [x] v0.4 — конфигурация через env/.env, MCP-сервер
- [ ] v0.5 — WebSocket `/ws/live`, граф топологии
- [ ] v0.6 — агенты (node_exporter), DHCP-лизы/ARP роутера
- [ ] v1.0 — Prometheus/Grafana, пассивный анализ (ntopng)

---

## 📄 Лицензия

MIT. См. [LICENSE](LICENSE).

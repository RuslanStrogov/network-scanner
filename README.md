<div align="center">

  <img src="https://capsule-render.vercel.app/api?type=waving&color=gradient&customColorList=12,9,5,3,1&height=120&section=header&text=Network%20Scanner&fontSize=42&fontColor=fff&animation=twinkling&fontAlignY=25" />

  <p>
    <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>
    <img src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI"/>
    <img src="https://img.shields.io/badge/nmap-00A86B?style=for-the-badge&logo=data:image/svg+xml;base64,&logoColor=white" alt="nmap"/>
    <img src="https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite"/>
    <img src="https://img.shields.io/badge/Telegram-26A5E4?style=for-the-badge&logo=telegram&logoColor=white" alt="Telegram"/>
    <img src="https://img.shields.io/badge/License-MIT-22C55E?style=for-the-badge" alt="MIT"/>
  </p>

  <h3>Мониторинг сети и обнаружение изменений</h3>
  <p>Мультиподсеть · OUI · реестр устройств · уведомления · API/дашборд. Часть инфраструктуры network-scanner.</p>

  <p><sub>🎨 Designed by <a href="https://example.com/">design</a></sub></p>

</div>

---

## 📋 Содержание

- [Возможности](#-возможности)
- [Как работает](#-как-работает)
- [Технологии](#-технологии)
- [Структура](#-структура)
- [Установка](#-установка)
- [Настройка](#-настройка)
- [Запуск](#-запуск)
- [API](#-api)
- [Связь с network-map](#-связь-с-network-map)
- [Архитектура](#-архитектура)
- [Roadmap](#-roadmap)
- [Связанные проекты](#-связанные-проекты)
- [Лицензия](#-лицензия)

---

## ✨ Возможности

| Фича | Описание | Статус |
|------|----------|:------:|
| 🔍 Мультиподсеть | Обход подсетей (`10.x`, `10.x`), `nmap -sn` | ✅ |
| 🏷️ Производитель по MAC | Резолв вендора по IEEE OUI (офлайн-CSV), отметка рандом-MAC | ✅ |
| 📇 Реестр устройств | Слияние с каноническим `network-map/registry/devices.yaml` | ✅ |
| 📊 Сравнение | Diff с предыдущим сканом: новые / пропавшие | ✅ |
| 💾 Хранение | `data/state.json` (текущее) + SQLite (история, события) | ✅ |
| 📢 Уведомления | Telegram при новых устройствах / offline критичных | ✅ |
| 🧬 Fingerprint-идентичность | стабильный `device_id` (MAC → composite), устойчив к смене IP | ✅ |
| 🔕 Умный алертинг | классы silent / digest / instant, антишум, cooldown, тихие часы | ✅ |
| 🚨 Детект чужого | всплеск новичков, foreign-persistent, рандом-MAC | ✅ |
| 🌐 API + дашборд | FastAPI + интерактивный веб-дашборд на `:8090` | ✅ |
| 🧩 WebSocket live-push | push изменений в реальном времени | ⬜ план |
| 🕸️ Граф топологии | визуализация «живого» состояния сети | ⬜ план |

---

## 🎯 Как работает

```
$ ./scanner.sh

[01:38:51] Реестр: ~/network-map/registry/devices.yaml (12 устройств)
[01:38:14] Найдено up: 34 | в реестре: 34 | вне реестра: 0
[01:38:14] state → data/state.json
[01:38:14] Изменения: +2 новых, -1 пропавших; алертов: 1
```

Каждые 15 минут: `nmap -sn` по всем подсетям → MAC/hostname → резолв вендора по MAC →
слияние с реестром → запись состояния и истории → diff → Telegram-алерты.

---

## 🛠️ Технологии

| Компонент | Технология |
|-----------|------------|
| Сканирование | `nmap` (CLI: `-sn`, `-sT -sV`) |
| OUI/вендоры | IEEE `oui.csv` / `mam.csv` / `oui36.csv` (офлайн) |
| REST API | `FastAPI` + `uvicorn` |
| Хранение | `SQLite` (история) + JSON (состояние) |
| Конфигурация | `PyYAML` |
| Уведомления | Telegram Bot API |
| Планировщик | cron (`*/15 * * * *`) |

---

## 🗂 Структура

```
network-scanner/
├── scanner/
│   ├── core.py         # мультиподсеть-скан, разбор nmap, слияние с реестром
│   ├── models.py       # Device / ScanResult
│   ├── oui.py          # производитель по MAC (IEEE oui/mam/oui36)
│   └── registry.py     # загрузка registry/devices.yaml
├── storage/
│   ├── file_storage.py   # state.json + snapshots сканов
│   └── sqlite_storage.py # observations / devices / events
├── notifications/telegram.py
├── api/rest.py         # FastAPI + встроенный дашборд (HTML/JS)
├── tools/
│   ├── oui_lookup.py   # CLI-резолвер вендоров
│   └── fetch_oui.sh    # обновление базы IEEE
├── data/ieee/          # offline-база OUI (oui.csv, mam.csv, oui36.csv)
├── data/state.json     # текущее состояние сети
├── data/scanner.db     # история
├── sync.py             # ⭐ главная точка запуска (cron/ручной)
├── scanner.sh          # cron-обёртка (env токена + интерпретатор)
└── config.yaml
```

---

## 📦 Установка

```bash
git clone https://github.com/your-account/network-scanner.git
cd network-scanner
pip install -r requirements.txt
# требуется системный nmap
```

---

## ⚙️ Настройка

```yaml
# config.yaml
network:
  subnets:
    - "198.51.100.0/24"   # upstream удалённый сегмент (провайдер, бывш. 10.x)
    - "203.0.113.0/24"   # HOME (бывший транзит сведён сюда)
    - "192.0.2.0/24"    # сегмент за роутер (192.0.2.1), подключён по WireGuard (wg0)
  scan_interval_minutes: 15

registry:
  path: "~/network-map/registry/devices.yaml"

notifications:
  telegram:
    enabled: true
    token_env: "TELEGRAM_BOT_TOKEN"   # токен — из env, не в репозитории
    chat_id: "-1001234567890"
    topic_id: ""
  critical_devices: ["203.0.113.1", "203.0.113.66", "203.0.113.10"]
```

**Токен Telegram** — из `~/.hermes/.env` (`TELEGRAM_BOT_TOKEN`), подхватывается `scanner.sh`.

---

## 🚀 Запуск

```bash
# один проход (все подсети)
./scanner.sh            # или: python3 sync.py
./scanner.sh --quiet    # для cron

# API + дашборд
systemctl --user start network-scanner-api      # http://<host>:8090
```

**Cron** (`crontab -e`):
```cron
*/15 * * * * ~/network-scanner/scanner.sh >> ~/network-scanner/logs/cron.log 2>&1
```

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

## 🔗 Связь с network-map

Канонический реестр устройств живёт в **`network-map/registry/devices.yaml`** — там учёт IP, MAC,
производителя, типа, роли, портов и правил. Сканер его читает (`config.yaml → registry.path`) и
дополняет динамикой (up/down, first/last seen). Мэтчинг: по IP, при смене — по MAC.

---

## 🏗️ Архитектура

```
┌──────────────┐   ┌──────────────┐   ┌──────────────┐   ┌──────────────┐
│  nmap scan   │──▶│ OUI resolver │──▶│   registry   │──▶│  state.json  │
│ (15/5/10.x)  │   │  (IEEE OUI)  │   │  merge       │   │  + SQLite    │
└──────────────┘   └──────────────┘   └──────┬───────┘   └──────┬───────┘
                                             │                  │
                                     ┌───────▼───────┐   ┌──────▼───────┐
                                     │ diff → Telegram│   │  FastAPI +   │
                                     │   alerts       │   │  dashboard   │
                                     └────────────────┘   └──────────────┘
```

---

## 🗺️ Roadmap

- [x] v0.2 — мультиподсеть, OUI, реестр, SQLite, Telegram, REST, дашборд
- [x] v0.3 — **умный алертинг**: fingerprint-идентичность, silent/digest/instant, антишум → см. [`docs/ALERTING-PLAN.md`](docs/ALERTING-PLAN.md)
- [ ] v0.3.1 — baseline присутствия: «житель пришёл/ушёл», household-модель (события come/go уже есть, нужен baseline)
- [ ] v0.4 — WebSocket `/ws/live`
- [ ] v0.5 — граф топологии
- [ ] v0.6 — агенты (node_exporter) + съём с прошивок (OpenWrt ubus/nlbwmon), DHCP-лизы/ARP роутера
- [ ] v1.0 — Prometheus/Grafana, пассивный анализ (ntopng)

---

## 🔗 Связанные проекты

| Проект | Описание |
|--------|----------|
| [Network Map](https://github.com/your-account/network-map) | Документация инфраструктуры + реестр устройств |
| [network-scanner Dashboard](https://github.com/your-account/brom-ai-dashboard) | Мониторинг AI-агентов |
| [Chrome New Page UI](https://github.com/your-account/chrome-new-page-ui) | AI Dashboard для Chrome |

---

## 📄 Лицензия

MIT License. См. [LICENSE](LICENSE).

---

<div align="center">

  <sub>🇷🇺 Опенсорс — **Поддержи наш продукт** · <a href="https://example.com/">design</a></sub>

</div>

<div align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=gradient&customColorList=12,9,5,3,1&height=80&section=footer" width="100%"/>
  <sub>🎨 <a href="https://example.com/">design</a> · 🤖 <a href="https://github.com/your-account">network-scanner</a></sub>
</div>
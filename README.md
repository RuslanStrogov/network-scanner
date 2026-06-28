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
  <p>Сканирование сети. Обнаружение изменений. Уведомления. Часть инфраструктуры network-scanner.</p>

  <p><sub>🎨 Designed by <a href="https://example.com/">design</a></sub></p>

</div>

---

## 📋 Содержание

- [Возможности](#-возможности)
- [Как работает](#-как-работает)
- [Технологии](#-технологии)
- [Установка](#-установка)
- [Настройка](#-настройка)
- [Запуск](#-запуск)
- [Формат вывода](#-формат-вывода)
- [Архитектура](#-архитектура)
- [Связанные проекты](#-связанные-проекты)
- [Лицензия](#-лицензия)

---

## ✨ Возможности

| Фича | Описание |
|------|----------|
| 🔍 Сканирование | `nmap -sn` ping sweep каждый час |
| 📊 Сравнение | Diff с предыдущим сканом |
| 📢 Уведомления | Telegram при обнаружении изменений |
| 💾 Хранение | Все сканы в `network-map/network-scans/` |
| 🌐 API | FastAPI endpoint для дашборда |
| 🗄️ База | SQLite для истории сканов |

---

## 🎯 Как работает

```
$ python -m scanner run

[*] Scanning 203.0.113.0/24 ...
[+] Found 12 hosts in 4.2s

  IP              MAC                  Status    Since
  203.0.113.1    aa:bb:cc:dd:ee:01    UP        47d
  203.0.113.10   aa:bb:cc:dd:ee:02    UP        12d
  203.0.113.66   aa:bb:cc:dd:ee:03    UP        47d
  203.0.113.44   aa:bb:cc:dd:ee:04    UP        3d
  ...

[!] CHANGES DETECTED:
    + 203.0.113.77  (NEW)
    - 203.0.113.22  (GONE)

[*] Sending Telegram alert...
[*] Saved to storage/scans/2026-06-28_180000.json
```

---

## 🛠️ Технологии

| Компонент | Технология |
|-----------|------------|
| Сканирование | `python-nmap` |
| REST API | `FastAPI` |
| Хранение | `aiosqlite` |
| Конфигурация | `PyYAML` |
| Уведомления | Telegram Bot API |
| Планировщик | `schedule` / cron |

---

## 📦 Установка

```bash
# Клонирование
git clone https://github.com/your-account/network-scanner.git
cd network-scanner

# Установка зависимостей
pip install -r requirements.txt

# Настройка
cp config.yaml.example config.yaml
# Отредактируйте config.yaml с вашим Telegram токеном
```

## ⚙️ Настройка

```yaml
# config.yaml
network: 203.0.113.0/24
interval_minutes: 60
telegram:
  bot_token: "YOUR_TOKEN"
  chat_id: -1001234567890
  thread_id: 289
storage:
  path: ~/network-scans/
  push_to_github: true
```

## 🚀 Запуск

```bash
# Одно сканирование
python -m scanner run

# Режим демона (каждый час)
python -m scanner daemon

# API сервер
python -m api
```

---

## 📊 Формат вывода

```json
{
  "timestamp": "2026-06-28T18:00:00",
  "network": "203.0.113.0/24",
  "hosts_total": 12,
  "hosts_up": 10,
  "changes": {
    "added": ["203.0.113.77"],
    "removed": ["203.0.113.22"]
  }
}
```

---

## 🏗️ Архитектура

```
┌────────────┐    ┌────────────┐    ┌────────────┐
│   nmap     │───▶│  Diff      │───▶│  Telegram  │
│  scanner   │    │  engine    │    │  notifier  │
└────────────┘    └─────┬──────┘    └────────────┘
                        │
                  ┌─────▼──────┐
                  │  SQLite +  │
                  │  JSON logs │
                  └────────────┘
```

---

## 🔗 Связанные проекты

| Проект | Описание |
|--------|----------|
| [network-scanner Dashboard](https://github.com/your-account/brom-ai-dashboard) | Мониторинг AI-агентов |
| [Network Map](https://github.com/your-account/network-map) | Документация инфраструктуры |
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

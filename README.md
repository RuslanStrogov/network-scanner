# 🔍 Network Scanner — Сканер сети network-scanner

## Архитектура проекта

```
network-scanner/
├── scanner/
│   ├── __init__.py
│   ├── core.py              # Основной модуль сканирования (nmap wrapper)
│   ├── diff.py              # Сравнение сканов, обнаружение новых/пропавших устройств
│   ├── models.py            # Модели данных (Device, ScanResult)
│   └── config.py            # Конфигурация (подсети, интервалы)
├── storage/
│   ├── __init__.py
│   ├── file_storage.py      # Сохранение результатов в файлы (JSON/text)
│   └── sqlite_storage.py    # Хранение истории в SQLite (опционально)
├── notifications/
│   ├── __init__.py
│   ├── telegram.py          # Отправка алертов в Telegram
│   └── email.py             # Email-уведомления (опционально)
├── api/
│   ├── __init__.py
│   └── rest.py              # REST API (FastAPI) для внешних запросов
├── tests/
│   ├── __init__.py
│   ├── test_scanner.py
│   └── test_diff.py
├── network-scan.sh          # Bash-скрипт для cron (обёртка)
├── requirements.txt
├── README.md
├── CHANGELOG.md
└── config.yaml              # Конфигурация по умолчанию
```

## Принципы работы

1. **Сканирование** — `nmap -sn <subnet>` каждый час (через cron)
2. **Сравнение** — diff с предыдущим сканом → новые / пропавшие устройства
3. **Хранение** — JSON-файлы с таймстампом + SQLite для истории
4. **Уведомления** → Telegram при изменениях (новые устройства, offline критичных)
5. **API** — FastAPI endpoint для запроса текущего статуса сети

## Оркестрация

- **Cron**: `0 * * * *` — запуск сканера
- **Бот-ответственный**: @bromAiSecondBot (S1, 24/7)
- **Алерты**: топик [🔧 Технические](https://t.me/c/4326911611/3811) в network-scanner
- **Реестр устройств**: `known_devices.yaml` — имя, MAC, IP, тип, критичность

## Roadmap

- [x] v0.1 — bash-скрипт + nmap + хранение в файлах
- [ ] v0.2 — Python обёртка + diff-сравнение
- [ ] v0.3 — Telegram алерты при изменениях
- [ ] v0.4 — SQLite хранение истории
- [ ] v0.5 — FastAPI endpoint для статуса
- [ ] v1.0 — Dashboard UI (интеграция с network-scanner Dashboard)

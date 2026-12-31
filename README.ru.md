```
  _   _      _                      ____                                 
 | \ | | ___| |___  ___  _ __     / ___|  ___ __ _ _ __  _ __   ___ _ __ 
 |  \| |/ _ \ / __|/ _ \| '_ \    \___ \ / __/ _` | '_ \| '_ \ / _ \ '__|
 | |\  |  __/ \__ \ (_) | | | |    ___) | (_| (_| | | | | | | |  __/ |   
 |_| \_|\___||___/\___/|_| |_|   |____/ \___\__,_|_| |_|_| |_|\___|_|   
                                                                         
  network-scanner — Мониторинг сети и обнаружение изменений
```

Мониторинг сети. Обнаружение изменений. Уведомления.

---

## Как работает

```
$ python -m scanner run

[*] Сканирование 192.0.2.0/24 ...
[+] Найдено 12 хостов за 4.2s

  IP              MAC                  Статус   С какого момента
  192.0.2.1    aa:bb:cc:dd:ee:01    UP       47д
  192.0.2.10   aa:bb:cc:dd:ee:02    UP       12д
  192.0.2.66   aa:bb:cc:dd:ee:03    UP       47д
  192.0.2.44   aa:bb:cc:dd:ee:04    UP       3д
  ...

[!] ОБНАРУЖЕНЫ ИЗМЕНЕНИЯ:
    + 192.0.2.77  (НОВЫЙ)
    - 192.0.2.22  (ИСЧЕЗ)

[*] Отправка Telegram-уведомления...
[*] Сохранено в storage/scans/2026-06-28_180000.json
```

## Возможности

| Функция | Описание |
|---------|----------|
| `nmap -sn` | Ping-сканирование каждый час |
| Дифф | Сравнение с прошлым сканом |
| Алерты | Telegram при изменениях |
| Архив | Все сканы в `network-map/network-scans/` |
| API | FastAPI для дашборда |
| SQLite | Локальная БД для истории |

## Установка

```bash
git clone https://github.com/your-account/network-scanner.git
cd network-scanner
pip install -r requirements.txt
cp config.yaml.example config.yaml
# отредактируйте config.yaml — укажите токен Telegram
```

## Конфигурация

```yaml
# config.yaml
network: 192.0.2.0/24
interval_minutes: 60
telegram:
  bot_token: "ВАШ_ТОКЕН"
  chat_id: -1001234567890
  thread_id: 1
storage:
  path: ~/network-scans/
  push_to_github: true
```

## Запуск

```bash
# Однократный скан
python -m scanner run

# Режим демона (каждый час)
python -m scanner daemon

# API-сервер
python -m api
```

## Формат вывода

```json
{
  "timestamp": "2026-06-28T18:00:00",
  "network": "192.0.2.0/24",
  "hosts_total": 12,
  "hosts_up": 10,
  "changes": {
    "added": ["192.0.2.77"],
    "removed": ["192.0.2.22"]
  }
}
```

## Архитектура

```
┌────────────┐    ┌────────────┐    ┌────────────┐
│   nmap     │───▶│  Дифф     │───▶│  Telegram  │
│  сканер    │    │  движок    │    │  нотификатор│
└────────────┘    └─────┬──────┘    └────────────┘
                        │
                  ┌─────▼──────┐
                  │  SQLite +  │
                  │  JSON логи │
                  └────────────┘
```

## Стек

- `python-nmap` — сканирование сети
- `FastAPI` — REST API для дашборда
- `aiosqlite` — локальное хранилище
- `PyYAML` — конфигурация

---

🇬🇧 [English version](README.md)

<p align="center"><sub>часть инфраструктуры <a href="https://github.com/your-account">network-scanner</a></sub></p>

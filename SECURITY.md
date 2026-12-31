# Security Policy

## Supported Versions

| Version | Supported |
|---------|-----------|
| 0.4.x   | ✅ |

## Reporting a Vulnerability

Откройте private security advisory на GitHub:
https://github.com/RuslanStrogov/network-scanner/security/advisories/new
или напишите на ruslan@strogov.com.

## Модель безопасности

- Сервис только читает сеть (`nmap -sn`) и пишет локальные файлы состояния — внешних портов не открывает.
- Токены Telegram и адреса подсетей — **только в `.env`** или переменных окружения; в репозитории их нет.
- REST API по умолчанию слушает `127.0.0.1`. Не выставляйте дашборд в интернет без прокси/аутентификации.
- `data/state.json`, `data/*.db`, `logs/` содержат реальные IP/MAC — они в `.gitignore`, не коммитьте их.

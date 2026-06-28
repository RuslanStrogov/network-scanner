```
  _   _      _                      ____                                
 | \ | | ___| |___  ___  _ __     / ___|  ___ __ _ _ __  _ __   ___ _ __ 
 |  \| |/ _ \ / __|/ _ \| '_ \    \___ \ / __/ _` | '_ \| '_ \ / _ \ '__|
 | |\  |  __/ \__ \ (_) | | | |    ___) | (_| (_| | | | | | | |  __/ |   
 |_| \_|\___||___/\___/|_| |_|   |____/ \___\__,_|_| |_|_| |_|\___|_|   
                                                                         
  network-scanner — Network Monitoring & Change Detection
```

Monitor your network. Detect changes. Get alerted.

---

## What it does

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

## Features

| Feature | Description |
|---------|-------------|
| `nmap -sn` | Ping sweep every hour |
| Diff | Compare with previous scan |
| Alerts | Telegram on change |
| Storage | All scans archived to `network-map/network-scans/` |
| API | FastAPI endpoint for dashboard |
| SQLite | Local database for history |

## Install

```bash
git clone https://github.com/your-account/network-scanner.git
cd network-scanner
pip install -r requirements.txt
cp config.yaml.example config.yaml
# edit config.yaml with your Telegram bot token
```

## Config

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

## Run

```bash
# One-shot scan
python -m scanner run

# Daemon mode (hourly)
python -m scanner daemon

# API server
python -m api
```

## Output Format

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

## Architecture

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

## Tech

- `python-nmap` — network scanning
- `FastAPI` — REST API for dashboard
- `aiosqlite` — local storage
- `PyYAML` — configuration

---

[🇷🇺 Русская версия](README.ru.md)

<p align="center"><sub>part of <a href="https://github.com/your-account">network-scanner</a> infrastructure</sub></p>

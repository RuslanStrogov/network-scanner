"""Конфигурация network-scanner — только переменные окружения (или .env).

Все параметры читаются из окружения; локальные значения можно положить в
`.env` рядом с проектом (см. `.env.example`). Файл `.env` в git не попадает.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
DOTENV = PROJECT / ".env"


def _load_dotenv(path: Path = DOTENV) -> None:
    """Простой .env-парсер (KEY=VALUE, комментарии #), без внешних зависимостей."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key, val = key.strip(), val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
            val = val[1:-1]
        if key:
            os.environ.setdefault(key, val)


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _bool(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    if v is None or not v.strip():
        return default
    return v.strip().lower() in ("1", "true", "yes", "on", "y")


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def _list(name: str) -> list[str]:
    return [x.strip() for x in os.environ.get(name, "").split(",") if x.strip()]


def _json_dict(name: str) -> dict:
    v = os.environ.get(name, "").strip()
    if not v:
        return {}
    try:
        data = json.loads(v)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def load_config() -> dict:
    """Собрать конфигурацию в структуре, совместимой с прежним config.yaml."""
    _load_dotenv()
    subnets = _list("SCANNER_SUBNETS") or ["192.0.2.0/24"]
    return {
        "network": {
            "subnets": subnets,
            "subnet_labels": _json_dict("SCANNER_SUBNET_LABELS"),
            "scan_interval_minutes": _int("SCANNER_INTERVAL_MINUTES", 5),
        },
        "scanner": {
            "tool": "nmap",
            "timeout": _int("SCANNER_TIMEOUT", 180),
            "reverse_dns": _bool("SCANNER_REVERSE_DNS", True),
            "arp_fill": _bool("SCANNER_ARP_FILL", True),
        },
        "registry": {
            "path": os.path.expanduser(
                _env("SCANNER_REGISTRY_PATH", "~/network-map/registry/devices.yaml")),
            "autowrite": False,
        },
        "storage": {
            "format": "json",
            "path": "./data/scans/",
            "sqlite": _bool("SCANNER_SQLITE", True),
            "sqlite_path": _env("SCANNER_SQLITE_PATH", "./data/scanner.db"),
            "state_path": _env("SCANNER_STATE_PATH", "./data/state.json"),
        },
        "notifications": {
            "telegram": {
                "enabled": _bool("TELEGRAM_ENABLED", False),
                "token_env": "TELEGRAM_BOT_TOKEN",
                "chat_id": _env("TELEGRAM_CHAT_ID"),
                "topic_id": _env("TELEGRAM_TOPIC_ID"),
            },
            "mode": _env("NOTIFY_MODE", "hybrid"),
            "digest_enabled": _bool("NOTIFY_DIGEST_ENABLED", True),
            "digest_at": _env("NOTIFY_DIGEST_AT", "21:00"),
            "digest_interval_minutes": _int("NOTIFY_DIGEST_INTERVAL_MINUTES", 60),
            "min_seen_for_foreign_alert": _int("NOTIFY_MIN_SEEN_FOREIGN", 3),
            "alert_cooldown_minutes": _int("NOTIFY_COOLDOWN_MINUTES", 180),
            "quiet_unknown": _bool("NOTIFY_QUIET_UNKNOWN", True),
            "quiet_hours": _env("NOTIFY_QUIET_HOURS", "23:00-08:00"),
            "burst_threshold": _int("NOTIFY_BURST_THRESHOLD", 5),
            "on_new_device": _bool("NOTIFY_ON_NEW_DEVICE", True),
            "on_device_offline": _bool("NOTIFY_ON_DEVICE_OFFLINE", True),
            "critical_devices": _list("NOTIFY_CRITICAL_DEVICES"),
        },
        "api": {
            "host": _env("API_HOST", "127.0.0.1"),
            "port": _int("API_PORT", 8090),
        },
    }

#!/usr/bin/env python3
"""network-scanner — единая точка запуска (cron/ручной/API).

Сканирует все подсети, сливает с каноническим реестром network-map,
пишет state.json + историю в SQLite, шлёт алерты в Telegram при изменениях.

Использование:
    python3 sync.py            # один проход по всем подсетям
    python3 sync.py --quiet    # без вывода (для cron)
"""
import argparse, json, os, sys
from datetime import datetime
from pathlib import Path

import yaml

PROJECT = Path(__file__).parent.resolve()
sys.path.insert(0, str(PROJECT))

from scanner.core import NetworkScanner
from scanner.registry import Registry
from storage.file_storage import FileStorage
from storage.sqlite_storage import SqliteStorage
from notifications.telegram import TelegramNotifier


def log(msg: str):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def load_cfg():
    with open(PROJECT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    emit = (lambda *a: None) if args.quiet else log

    cfg = load_cfg()
    subnets = cfg["network"]["subnets"]
    reg_path = os.path.expanduser(cfg["registry"]["path"])
    registry = Registry(reg_path)
    emit(f"Реестр: {reg_path} ({len(registry.devices)} устройств)")

    scan = NetworkScanner(subnets, registry=registry, timeout=cfg["scanner"].get("timeout", 180))
    results = scan.scan_all()
    devices = [d for r in results for d in r.devices]
    devices += scan.known_but_down(results)
    for d in devices:
        if not d.first_seen:
            d.first_seen = None
        d.last_seen = d.last_seen if d.status == "up" else None

    up = [d for d in devices if d.status == "up"]
    unknown = [d for d in up if not d.known]
    emit(f"Найдено up: {len(up)} | в реестре: {len([d for d in up if d.known])} | вне реестра: {len(unknown)}")

    storage = FileStorage(str(PROJECT / "data" / "scans"))
    state_path = str(PROJECT / cfg["storage"].get("state_path", "./data/state.json"))
    prev = storage.load_state(state_path)

    ts = datetime.now().isoformat(timespec="seconds")
    state = {
        "ts": ts,
        "subnets": subnets,
        "registry": reg_path,
        "counts": {
            "total": len(devices), "up": len(up),
            "known": sum(1 for d in up if d.known),
            "unknown": len(unknown),
            "critical_up": sum(1 for d in up if d.criticality == "critical"),
        },
        "devices": [d.to_dict() for d in devices],
    }
    storage.save_state(state_path, state)
    emit(f"state → {state_path}")

    db: "SqliteStorage | None" = None
    if cfg["storage"].get("sqlite"):
        db = SqliteStorage(str(PROJECT / cfg["storage"].get("sqlite_path", "./data/scanner.db")))
        db.record([d.to_dict() for d in devices], ts)

    # diff с прошлым состоянием
    prev_ips = {d["ip"] for d in prev.get("devices", []) if d.get("status") == "up"}
    now_ips = {d.ip for d in up}
    new_ips = sorted(now_ips - prev_ips)
    gone_ips = sorted(prev_ips - now_ips)

    # алерты
    tg_cfg = cfg["notifications"].get("telegram", {})
    token = os.environ.get(tg_cfg.get("token_env", "TELEGRAM_BOT_TOKEN"))
    notifier = None
    if tg_cfg.get("enabled") and token:
        notifier = TelegramNotifier(token, str(tg_cfg["chat_id"]), str(tg_cfg.get("topic_id") or ""))

    critical = set(cfg["notifications"].get("critical_devices", []))
    events = []
    if prev:  # не алертить на первом прогоне
        if cfg["notifications"].get("on_new_device"):
            for ip in new_ips:
                d = next((x for x in up if x.ip == ip), None)
                detail = f"{getattr(d, 'vendor', '') or ''} {getattr(d, 'role', '') or ''}".strip() if d else ""
                events.append(("new", ip, detail))
                if notifier:
                    notifier.alert_new_device(ip, d.hostname if d else None)
        if cfg["notifications"].get("on_device_offline"):
            for ip in gone_ips:
                if ip in critical:
                    events.append(("offline", ip, "критичное"))
                    if notifier:
                        notifier.alert_device_offline(ip)
    if prev and db:
        for kind, ip, det in events:
            db.event(kind, ip, det)
    if db:
        db.close()

    emit(f"Изменения: +{len(new_ips)} новых, -{len(gone_ips)} пропавших; алертов: {len(events)}")
    if unknown:
        emit("⚠️  Вне реестра: " + ", ".join(d.ip for d in unknown))
    return state


if __name__ == "__main__":
    main()
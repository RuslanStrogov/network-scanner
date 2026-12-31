#!/usr/bin/env python3
"""network-scanner — единая точка запуска (cron/ручной/API/MCP).

Сканирует все подсети, сливает с реестром устройств (если задан),
пишет state.json + историю в SQLite, шлёт УМНЫЕ алерты (instant / digest / silent).
Конфигурация — переменные окружения / `.env` (см. config.py и .env.example).

Использование:
    python3 sync.py            # один проход по всем подсетям
    python3 sync.py --quiet    # без вывода (для cron)
"""
import argparse, os, sys
from datetime import datetime, timedelta
from pathlib import Path

PROJECT = Path(__file__).parent.resolve()
sys.path.insert(0, str(PROJECT))

from config import load_config
from scanner.core import NetworkScanner
from scanner.registry import Registry
from scanner.alerting import (classify, INSTANT, DIGEST, SILENT, CRITICAL_OFFLINE,
                              Event)
from storage.file_storage import FileStorage
from storage.sqlite_storage import SqliteStorage
from notifications.telegram import TelegramNotifier


def log(msg: str):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def subnet_label_of(subnet: str, labels: dict) -> str:
    """Человекочитаемое название подсети из config.network.subnet_labels."""
    if not subnet:
        return ""
    labels = labels or {}
    if subnet in labels:
        return labels[subnet]
    prefix = ".".join(subnet.split("/")[0].split(".")[:3])
    for cidr, label in labels.items():
        if ".".join(cidr.split("/")[0].split(".")[:3]) == prefix:
            return label
    return ""


def _in_quiet_hours(spec: str, now: datetime) -> bool:
    """spec вида '23:00-08:00'. Поддерживает переход через полночь."""
    try:
        a, b = spec.split("-")
        ah, am = (int(x) for x in a.split(":"))
        bh, bm = (int(x) for x in b.split(":"))
        start = now.replace(hour=ah, minute=am, second=0, microsecond=0)
        end = now.replace(hour=bh, minute=bm, second=0, microsecond=0)
        if start <= end:
            return start <= now <= end
        return now >= start or now <= end
    except Exception:
        return False


def _digest_due(last_ts, at_spec: str, now: datetime) -> bool:
    """Суточная сводка: due, если уже наступило digest_at и сегодня ещё не слали."""
    try:
        hh, mm = (int(x) for x in str(at_spec).split(":"))
    except Exception:
        hh, mm = 21, 0
    target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if now < target:
        return False
    if last_ts:
        try:
            if datetime.fromisoformat(last_ts).date() == now.date():
                return False
        except Exception:
            pass
    return True


def _in_cooldown(db, fp: str, minutes: int, now: datetime) -> bool:
    if not db or not fp or minutes <= 0:
        return False
    la = db.last_alert(fp)
    if not la or not la.get("ts"):
        return False
    try:
        prev = datetime.fromisoformat(la["ts"])
        return (now - prev) < timedelta(minutes=minutes)
    except Exception:
        return False


def run_scan(quiet: bool = False, dry_run: bool = False) -> dict:
    """Один проход сканирования. Возвращает состояние (dict)."""
    emit = (lambda *a: None) if quiet else log

    cfg = load_config()
    ncfg = cfg.get("notifications", {}) or {}
    scfg = cfg.get("scanner", {}) or {}
    subnets = cfg["network"]["subnets"]
    reg_path = os.path.expanduser(cfg["registry"]["path"])
    registry = Registry(reg_path)
    emit(f"Реестр: {reg_path} ({len(registry.devices)} устройств)")

    scan = NetworkScanner(
        subnets, registry=registry,
        timeout=scfg.get("timeout", 180),
        reverse_dns=scfg.get("reverse_dns", True),
        arp_fill=scfg.get("arp_fill", True))
    results = scan.scan_all()
    devices = [d for r in results for d in r.devices]
    devices += scan.known_but_down(results)
    for d in devices:
        d.last_seen = d.last_seen if d.status == "up" else None

    up = [d for d in devices if d.status == "up"]
    down = [d for d in devices if d.status != "up"]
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

    # --- Telegram
    tg_cfg = ncfg.get("telegram", {}) or {}
    token = os.environ.get(tg_cfg.get("token_env", "TELEGRAM_BOT_TOKEN"))
    notifier = None
    if tg_cfg.get("enabled") and token and not dry_run:
        notifier = TelegramNotifier(token, str(tg_cfg["chat_id"]),
                                    str(tg_cfg.get("topic_id") or ""))

    critical = set(ncfg.get("critical_devices", []) or [])
    subnet_labels = cfg.get("network", {}).get("subnet_labels", {}) or {}
    mode = ncfg.get("mode", "hybrid")
    digest_enabled = bool(ncfg.get("digest_enabled", True))  # false → сводку не шлём вовсе
    cooldown = int(ncfg.get("alert_cooldown_minutes", 180))
    digest_interval = int(ncfg.get("digest_interval_minutes", 60))
    digest_at = str(ncfg.get("digest_at", "21:00"))
    quiet_hours = ncfg.get("quiet_hours", "")
    now = datetime.now()

    events = []
    if prev:  # не алертить на самом первом прогоне
        events = classify(up, down, prev.get("devices", []), db, cfg, ts, critical)
        # обогащаем события для рендера
        by_fp = {getattr(d, "fingerprint", None): d for d in up + down}
        for ev in events:
            d = by_fp.get(ev.fp)
            if d:
                ev.device = d.to_dict()
                ev.device["subnet_label"] = subnet_label_of(d.subnet, subnet_labels)
                ev.device["seen_count"] = db.count_by_fingerprint(ev.fp, before_ts=ts) if db else 0
            else:
                ev.device.setdefault("subnet_label",
                                     subnet_label_of(ev.device.get("subnet", ""), subnet_labels))

    # --- маршрутизация
    instant_cnt = digest_cnt = silent_cnt = 0
    for ev in events:
        if db:
            db.event(ev.kind, ev.ip, ev.detail, ts=ts, fingerprint=ev.fp, urgency=ev.urgency)
        if ev.urgency == SILENT:
            silent_cnt += 1            # только запись, без сообщения
            continue
        if mode == "digest":
            hold = True
        elif mode == "instant":
            hold = (ev.urgency != INSTANT)
        else:  # hybrid
            hold = (ev.urgency != INSTANT)
            if ev.urgency == INSTANT and quiet_hours and _in_quiet_hours(quiet_hours, now) \
                    and ev.kind != CRITICAL_OFFLINE:
                hold = True            # в тихие часы придерживаем до утра
            if ev.urgency == INSTANT and _in_cooldown(db, ev.fp, cooldown, now):
                hold = True            # дедуп/cooldown
        if hold:
            if digest_enabled:
                if db:
                    db.buffer_digest(ev.kind, ev.fp, ev.ip, ev.detail, ts=ts)
                digest_cnt += 1
            continue
        ok = True
        if notifier:
            res = notifier.alert_event({"kind": ev.kind, "title": ev.title, "ip": ev.ip,
                                        "detail": ev.detail, "device": ev.device})
            ok = bool(res.get("ok"))
        if db and ok:
            db.set_alert(ev.fp, ev.kind, ts=ts)   # cooldown только при успешной доставке
        instant_cnt += 1

    # --- флаш дайджеста: раз в сутки в digest_at (выключается digest_enabled: false)
    digest_sent = 0
    if db and digest_enabled:
        items = db.pending_digest()
        due = _digest_due(db.last_digest_sent_ts(), digest_at, now) if items else False
        if items and due and notifier:
            payload = [{"kind": i["kind"], "ip": i["ip"], "detail": i["detail"], "ts": i["ts"]}
                       for i in items]
            # человекочитаемые заголовки
            from scanner.alerting import HUMAN
            for p in payload:
                p["title"] = HUMAN.get(p["kind"], p["kind"])
            summary = {
                "ts": ts,
                "online": len(up),
                "known": sum(1 for d in up if d.known),
                "unknown": len(unknown),
                "unknown_ips": [d.ip for d in unknown],
                "critical_offline": sum(1 for e in events if e.kind == CRITICAL_OFFLINE),
            }
            notifier.alert_digest(payload, since_ts=items[0]["ts"], summary=summary)
            db.mark_digest_sent([i["id"] for i in items], ts=ts)
            digest_sent = len(items)

    if db:
        db.close()

    emit(f"События: {len(events)} (instant={instant_cnt}, digest={digest_cnt}, "
         f"silent={silent_cnt}); дайджест отправлен: {digest_sent}")
    if unknown:
        emit("⚠️  Вне реестра: " + ", ".join(d.ip for d in unknown))
    return state


def main():
    ap = argparse.ArgumentParser(description="network-scanner: один проход сканирования")
    ap.add_argument("--quiet", action="store_true", help="без вывода (для cron)")
    ap.add_argument("--dry-run", action="store_true", help="не отправлять в Telegram")
    args = ap.parse_args()
    run_scan(quiet=args.quiet, dry_run=args.dry_run)


if __name__ == "__main__":
    main()

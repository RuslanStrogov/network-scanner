#!/usr/bin/env python3
"""MCP-сервер (stdio) для network-scanner.

Даёт AI-агенту инструменты: скан сети, список/карточка устройств, история, события.

Запуск:
    python3 mcp_server.py

Подключение в Hermes Agent:
    hermes mcp add network-scanner -- python3 /path/to/network-scanner/mcp_server.py

Требуется пакет `mcp` (см. requirements.txt, секция mcp).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT))

from mcp.server.fastmcp import FastMCP  # noqa: E402

from config import load_config  # noqa: E402
from storage.file_storage import FileStorage  # noqa: E402
from storage.sqlite_storage import SqliteStorage  # noqa: E402

mcp = FastMCP("network-scanner")


# --------------------------------------------------------------------- helpers
def _cfg() -> dict:
    return load_config()


def _state_path(cfg: dict | None = None) -> str:
    cfg = cfg or _cfg()
    p = cfg["storage"].get("state_path", "./data/state.json")
    return str(PROJECT / p)


def _db_path(cfg: dict | None = None) -> str:
    cfg = cfg or _cfg()
    p = cfg["storage"].get("sqlite_path", "./data/scanner.db")
    return str(PROJECT / p)


def _load_state() -> dict:
    sp = _state_path()
    if not os.path.exists(sp):
        return {}
    return FileStorage(os.path.dirname(sp)).load_state(sp) or {}


# ---------------------------------------------------------------------- tools
@mcp.tool()
def network_health() -> dict:
    """Сводка состояния сети: время последнего скана и счётчики (всего/online/известные/новые)."""
    st = _load_state()
    return {"ts": st.get("ts"), "counts": st.get("counts", {}), "subnets": st.get("subnets", [])}


@mcp.tool()
def network_devices(subnet: str = "", status: str = "", known: bool | None = None,
                    query: str = "", limit: int = 200) -> dict:
    """Список устройств из последнего скана.

    subnet — точный CIDR (необязательно); status — 'up' или 'down';
    known — True/False (в реестре / вне реестра); query — подстрока по IP/MAC/вендору/имени.
    """
    st = _load_state()
    out = st.get("devices", [])
    if subnet:
        out = [d for d in out if d.get("subnet") == subnet]
    if status:
        out = [d for d in out if d.get("status") == status]
    if known is not None:
        out = [d for d in out if bool(d.get("known")) is bool(known)]
    if query:
        ql = query.lower()
        out = [d for d in out if ql in json.dumps(d, ensure_ascii=False).lower()]
    total = len(out)
    return {"ts": st.get("ts"), "count": total, "devices": out[: max(0, min(limit, 2000))]}


@mcp.tool()
def network_device(ip: str) -> dict:
    """Карточка устройства по IP из последнего скана."""
    for d in _load_state().get("devices", []):
        if d.get("ip") == ip:
            return d
    return {"error": f"device not found: {ip}"}


@mcp.tool()
def network_device_history(ip: str, limit: int = 200) -> dict:
    """История наблюдений устройства (up/down) по IP из SQLite."""
    dbp = _db_path()
    if not os.path.exists(dbp):
        return {"ip": ip, "history": []}
    db = SqliteStorage(dbp)
    try:
        return {"ip": ip, "history": db.device_history(ip, limit)}
    finally:
        db.close()


@mcp.tool()
def network_events(limit: int = 50) -> dict:
    """Последние события сканера (новые/пропавшие устройства, алерты)."""
    dbp = _db_path()
    if not os.path.exists(dbp):
        return {"events": []}
    db = SqliteStorage(dbp)
    try:
        return {"events": db.recent_events(limit)}
    finally:
        db.close()


@mcp.tool()
def network_scan(subnets: str = "", dry_run: bool = True) -> dict:
    """Запустить скан сети сейчас и вернуть сводку.

    subnets — необязательный список подсетей через запятую (по умолчанию из SCANNER_SUBNETS).
    dry_run — не отправлять Telegram-алерты (по умолчанию True).
    """
    if subnets:
        os.environ["SCANNER_SUBNETS"] = subnets
    from sync import run_scan

    state = run_scan(quiet=True, dry_run=dry_run)
    return {"ts": state.get("ts"), "counts": state.get("counts", {})}


if __name__ == "__main__":
    mcp.run()

"""История сканов в SQLite (без внешних зависимостей)."""
import sqlite3, os
from datetime import datetime
from typing import Optional, List

SCHEMA = """
CREATE TABLE IF NOT EXISTS observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    subnet TEXT,
    ip TEXT NOT NULL,
    mac TEXT,
    vendor TEXT,
    hostname TEXT,
    status TEXT,
    vendor_type TEXT,
    role TEXT,
    criticality TEXT,
    known INTEGER
);
CREATE INDEX IF NOT EXISTS idx_obs_ip_ts ON observations(ip, ts);
CREATE INDEX IF NOT EXISTS idx_obs_ts ON observations(ts);

CREATE TABLE IF NOT EXISTS devices (
    ip TEXT PRIMARY KEY,
    mac TEXT,
    vendor TEXT,
    vendor_type TEXT,
    role TEXT,
    criticality TEXT,
    first_seen TEXT,
    last_seen TEXT,
    status TEXT,
    known INTEGER
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    kind TEXT,
    ip TEXT,
    detail TEXT
);
"""


class SqliteStorage:
    def __init__(self, path: str):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def record(self, devices: list, ts: str = None):
        ts = ts or datetime.now().isoformat(timespec="seconds")
        for d in devices:
            self.conn.execute(
                "INSERT INTO observations(ts,subnet,ip,mac,vendor,hostname,status,vendor_type,role,criticality,known)"
                " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (ts, d.get("subnet"), d["ip"], d.get("mac"), d.get("vendor"),
                 d.get("hostname"), d.get("status"), d.get("type"), d.get("role"),
                 d.get("criticality"), 1 if d.get("known") else 0))
            row = self.conn.execute("SELECT first_seen FROM devices WHERE ip=?", (d["ip"],)).fetchone()
            if row is None:
                self.conn.execute(
                    "INSERT INTO devices(ip,mac,vendor,vendor_type,role,criticality,first_seen,last_seen,status,known)"
                    " VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (d["ip"], d.get("mac"), d.get("vendor"), d.get("type"), d.get("role"),
                     d.get("criticality"), d.get("first_seen") or ts, ts, d.get("status"),
                     1 if d.get("known") else 0))
            else:
                self.conn.execute(
                    "UPDATE devices SET mac=?,vendor=?,vendor_type=?,role=?,criticality=?,last_seen=?,status=?,known=? WHERE ip=?",
                    (d.get("mac"), d.get("vendor"), d.get("type"), d.get("role"),
                     d.get("criticality"), ts, d.get("status"), 1 if d.get("known") else 0, d["ip"]))
        self.conn.commit()

    def event(self, kind: str, ip: str, detail: str = "", ts: str = None):
        self.conn.execute("INSERT INTO events(ts,kind,ip,detail) VALUES(?,?,?,?)",
                          (ts or datetime.now().isoformat(timespec="seconds"), kind, ip, detail))
        self.conn.commit()

    def recent_events(self, limit: int = 50):
        cur = self.conn.execute(
            "SELECT ts,kind,ip,detail FROM events ORDER BY id DESC LIMIT ?", (limit,))
        return [{"ts": r[0], "kind": r[1], "ip": r[2], "detail": r[3]} for r in cur.fetchall()]

    def last_seen_by_mac(self, mac: str, before_ts: Optional[str] = None) -> Optional[dict]:
        """Последнее наблюдение устройства с этим MAC (проверка «оно реально новое?»)."""
        if not mac:
            return None
        q = "SELECT ts,ip,vendor,hostname,status FROM observations WHERE mac=?"
        args: list = [mac]
        if before_ts:
            q += " AND ts < ?"
            args.append(before_ts)
        q += " ORDER BY id DESC LIMIT 1"
        r = self.conn.execute(q, args).fetchone()
        if not r:
            return None
        return {"ts": r[0], "ip": r[1], "vendor": r[2], "hostname": r[3], "status": r[4]}

    def count_by_mac(self, mac: str, before_ts: Optional[str] = None) -> int:
        """Сколько раз этот MAC встречался в логах (до указанного момента)."""
        if not mac:
            return 0
        q = "SELECT COUNT(*) FROM observations WHERE mac=?"
        args: list = [mac]
        if before_ts:
            q += " AND ts < ?"
            args.append(before_ts)
        return int(self.conn.execute(q, args).fetchone()[0] or 0)

    def device_history(self, ip: str, limit: int = 200):
        cur = self.conn.execute(
            "SELECT ts,status,mac,vendor FROM observations WHERE ip=? ORDER BY id DESC LIMIT ?", (ip, limit))
        return [{"ts": r[0], "status": r[1], "mac": r[2], "vendor": r[3]} for r in cur.fetchall()]

    def close(self):
        self.conn.close()
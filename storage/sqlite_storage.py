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
    known INTEGER,
    fingerprint TEXT,
    mac_random INTEGER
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
    known INTEGER,
    fingerprint TEXT,
    mac_random INTEGER,
    household TEXT,
    first_seen_ip TEXT
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    kind TEXT,
    ip TEXT,
    detail TEXT,
    fingerprint TEXT,
    urgency TEXT
);

CREATE TABLE IF NOT EXISTS alerts (          -- дедуп/cooldown мгновенных алертов
    fingerprint TEXT PRIMARY KEY,
    last_alert_ts TEXT,
    last_kind    TEXT,
    count        INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS digest_buffer (   -- накопление событий для сводки
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT, kind TEXT, fingerprint TEXT, ip TEXT, detail TEXT, sent INTEGER DEFAULT 0
);
"""

# новые колонки для апгрейда уже существующих БД
OBS_COLS = {"fingerprint": "TEXT", "mac_random": "INTEGER"}
DEV_COLS = {"fingerprint": "TEXT", "mac_random": "INTEGER",
            "household": "TEXT", "first_seen_ip": "TEXT"}
EVT_COLS = {"fingerprint": "TEXT", "urgency": "TEXT"}


class SqliteStorage:
    def __init__(self, path: str):
        self.path = path
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.executescript(SCHEMA)
        self._migrate("observations", OBS_COLS)
        self._migrate("devices", DEV_COLS)
        self._migrate("events", EVT_COLS)
        # индексы по новым колонкам — ПОСЛЕ миграции (иначе падает на старой БД)
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_obs_fp_ts ON observations(fingerprint, ts)")
        self.conn.commit()

    def _migrate(self, table: str, cols: dict):
        have = {r[1] for r in self.conn.execute(f"PRAGMA table_info({table})")}
        for col, typ in cols.items():
            if col not in have:
                self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")

    # ------------------------------------------------------------------ запись
    def record(self, devices: list, ts: str = None):
        ts = ts or datetime.now().isoformat(timespec="seconds")
        for d in devices:
            self.conn.execute(
                "INSERT INTO observations(ts,subnet,ip,mac,vendor,hostname,status,"
                "vendor_type,role,criticality,known,fingerprint,mac_random)"
                " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (ts, d.get("subnet"), d["ip"], d.get("mac"), d.get("vendor"),
                 d.get("hostname"), d.get("status"), d.get("type"), d.get("role"),
                 d.get("criticality"), 1 if d.get("known") else 0,
                 d.get("fingerprint"), 1 if d.get("mac_random") else 0))
            row = self.conn.execute(
                "SELECT first_seen_ip FROM devices WHERE ip=?", (d["ip"],)).fetchone()
            if row is None:
                self.conn.execute(
                    "INSERT INTO devices(ip,mac,vendor,vendor_type,role,criticality,"
                    "first_seen,last_seen,status,known,fingerprint,mac_random,household,first_seen_ip)"
                    " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (d["ip"], d.get("mac"), d.get("vendor"), d.get("type"), d.get("role"),
                     d.get("criticality"), d.get("first_seen") or ts, ts, d.get("status"),
                     1 if d.get("known") else 0, d.get("fingerprint"),
                     1 if d.get("mac_random") else 0, d.get("household"),
                     d.get("first_seen_ip") or d["ip"]))
            else:
                self.conn.execute(
                    "UPDATE devices SET mac=?,vendor=?,vendor_type=?,role=?,criticality=?,"
                    "last_seen=?,status=?,known=?,fingerprint=?,mac_random=?,household=?,"
                    "first_seen_ip=COALESCE(first_seen_ip,?) WHERE ip=?",
                    (d.get("mac"), d.get("vendor"), d.get("type"), d.get("role"),
                     d.get("criticality"), ts, d.get("status"),
                     1 if d.get("known") else 0, d.get("fingerprint"),
                     1 if d.get("mac_random") else 0, d.get("household"),
                     d.get("first_seen_ip") or d["ip"], d["ip"]))
        self.conn.commit()

    def event(self, kind: str, ip: str, detail: str = "", ts: str = None,
              fingerprint: str = None, urgency: str = None):
        self.conn.execute(
            "INSERT INTO events(ts,kind,ip,detail,fingerprint,urgency) VALUES(?,?,?,?,?,?)",
            (ts or datetime.now().isoformat(timespec="seconds"), kind, ip, detail,
             fingerprint, urgency))
        self.conn.commit()

    def recent_events(self, limit: int = 50):
        cur = self.conn.execute(
            "SELECT ts,kind,ip,detail,fingerprint,urgency FROM events ORDER BY id DESC LIMIT ?",
            (limit,))
        return [{"ts": r[0], "kind": r[1], "ip": r[2], "detail": r[3],
                 "fingerprint": r[4], "urgency": r[5]} for r in cur.fetchall()]

    # -------------------------------------------------------------- по MAC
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

    # --------------------------------------------------------- по fingerprint
    def count_by_fingerprint(self, fp: str, before_ts: Optional[str] = None) -> int:
        if not fp:
            return 0
        q = "SELECT COUNT(*) FROM observations WHERE fingerprint=?"
        args: list = [fp]
        if before_ts:
            q += " AND ts < ?"
            args.append(before_ts)
        return int(self.conn.execute(q, args).fetchone()[0] or 0)

    def last_seen_by_fingerprint(self, fp: str, before_ts: Optional[str] = None) -> Optional[dict]:
        if not fp:
            return None
        q = "SELECT ts,ip,vendor,hostname,status FROM observations WHERE fingerprint=?"
        args: list = [fp]
        if before_ts:
            q += " AND ts < ?"
            args.append(before_ts)
        q += " ORDER BY id DESC LIMIT 1"
        r = self.conn.execute(q, args).fetchone()
        if not r:
            return None
        return {"ts": r[0], "ip": r[1], "vendor": r[2], "hostname": r[3], "status": r[4]}

    def fingerprint_ips(self, fp: str) -> List[str]:
        if not fp:
            return []
        cur = self.conn.execute(
            "SELECT DISTINCT ip FROM observations WHERE fingerprint=? ORDER BY id", (fp,))
        return [r[0] for r in cur.fetchall()]

    # ------------------------------------------------------------- алерты
    def last_alert(self, fp: str) -> Optional[dict]:
        if not fp:
            return None
        r = self.conn.execute(
            "SELECT last_alert_ts,last_kind,count FROM alerts WHERE fingerprint=?", (fp,)).fetchone()
        if not r:
            return None
        return {"ts": r[0], "kind": r[1], "count": r[2]}

    def set_alert(self, fp: str, kind: str, ts: str = None):
        if not fp:
            return
        ts = ts or datetime.now().isoformat(timespec="seconds")
        self.conn.execute(
            "INSERT INTO alerts(fingerprint,last_alert_ts,last_kind,count) VALUES(?,?,?,1)"
            " ON CONFLICT(fingerprint) DO UPDATE SET last_alert_ts=excluded.last_alert_ts,"
            " last_kind=excluded.last_kind, count=count+1", (fp, ts, kind))
        self.conn.commit()

    # ------------------------------------------------------------- дайджест
    def buffer_digest(self, kind: str, fp: str, ip: str, detail: str = "", ts: str = None):
        self.conn.execute(
            "INSERT INTO digest_buffer(ts,kind,fingerprint,ip,detail) VALUES(?,?,?,?,?)",
            (ts or datetime.now().isoformat(timespec="seconds"), kind, fp, ip, detail))
        self.conn.commit()

    def pending_digest(self) -> List[dict]:
        cur = self.conn.execute(
            "SELECT id,ts,kind,fingerprint,ip,detail FROM digest_buffer WHERE sent=0 ORDER BY id")
        return [{"id": r[0], "ts": r[1], "kind": r[2], "fingerprint": r[3],
                 "ip": r[4], "detail": r[5]} for r in cur.fetchall()]

    def last_digest_sent_ts(self) -> Optional[str]:
        r = self.conn.execute("SELECT MAX(ts) FROM digest_buffer WHERE sent=1").fetchone()
        return r[0] if r and r[0] else None

    def mark_digest_sent(self, ids: List[int], ts: str = None):
        if not ids:
            return
        ts = ts or datetime.now().isoformat(timespec="seconds")
        q = ",".join("?" for _ in ids)
        self.conn.execute(
            f"UPDATE digest_buffer SET sent=1, ts=? WHERE id IN ({q})", [ts, *ids])
        self.conn.commit()

    def device_history(self, ip: str, limit: int = 200):
        cur = self.conn.execute(
            "SELECT ts,status,mac,vendor FROM observations WHERE ip=? ORDER BY id DESC LIMIT ?", (ip, limit))
        return [{"ts": r[0], "status": r[1], "mac": r[2], "vendor": r[3]} for r in cur.fetchall()]

    def close(self):
        self.conn.close()

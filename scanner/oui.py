"""Определение производителя по MAC (IEEE OUI / MA-M / IAB), офлайн."""
import os, re, csv

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CSV_DIR = os.path.join(ROOT, "data", "ieee")


class OuiResolver:
    def __init__(self, csv_dir: str = CSV_DIR):
        self.db = {}
        self._load(csv_dir)

    def _load(self, csv_dir: str):
        for name in ("oui.csv", "mam.csv", "oui36.csv"):
            p = os.path.join(csv_dir, name)
            if not os.path.exists(p):
                continue
            with open(p, encoding="utf-8", errors="ignore") as f:
                for row in csv.DictReader(f):
                    a = re.sub(r"[^0-9A-Fa-f]", "", row.get("Assignment", "")).upper()
                    if a:
                        self.db[a] = (row.get("Organization Name") or "").strip()
        # фолбэк — локальная база дистрибутива
        for name in ("oui.txt", "mam.txt", "iab.txt"):
            p = os.path.join("/usr/share/ieee-data", name)
            if not os.path.exists(p):
                continue
            with open(p, encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if "(hex)" not in line:
                        continue
                    left, right = line.split("(hex)", 1)
                    a = re.sub(r"[^0-9A-Fa-f]", "", left).upper()
                    if a:
                        self.db.setdefault(a, right.strip())

    def lookup(self, mac):
        if not mac:
            return None
        m = re.sub(r"[^0-9a-fA-F]", "", mac).upper()
        if len(m) < 6:
            return None
        local = int(m[1], 16) & 2 != 0
        for n in (9, 7, 6):
            if m[:n] in self.db:
                return self.db[m[:n]]
        return "приватный MAC (рандомизация ОС)" if local else None
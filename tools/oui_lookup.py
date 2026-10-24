#!/usr/bin/env python3
"""OUI/MAC-анализ устройств network-scanner.

Источник: свежие CSV IEEE (data/ieee/oui.csv=MA-L, mam.csv=MA-M, oui36.csv=IAB).
Фолбэк: /usr/share/ieee-data/*.txt (локальная копия 2022).

Вход:  файл или stdin, строки "subnet ip mac [# комментарий]".
Выход: таблица "subnet | ip | mac | производитель" + сводка.
"""
import os, re, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CSV_DIR = os.path.join(ROOT, "data", "ieee")

def load_csv():
    db = {}
    for name in ("oui.csv", "mam.csv", "oui36.csv"):
        p = os.path.join(CSV_DIR, name)
        if not os.path.exists(p):
            continue
        with open(p, encoding="utf-8", errors="ignore") as f:
            import csv as _csv
            for row in _csv.DictReader(f):
                a = re.sub(r"[^0-9A-Fa-f]", "", (row.get("Assignment") or "")).upper()
                org = (row.get("Organization Name") or "").strip()
                if a:
                    db[a] = org
    return db

def load_txt():
    db = {}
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
                    db.setdefault(a, right.strip())
    return db

DB = load_txt()
DB.update(load_csv())   # свежие CSV перекрывают старую локальную базу

def resolve(mac):
    m = re.sub(r"[^0-9a-fA-F]", "", mac or "").upper()
    if len(m) < 6:
        return "-", False
    local = int(m[1], 16) & 2 != 0
    for n in (9, 7, 6):
        if m[:n] in DB:
            return DB[m[:n]], local
    return ("приватный MAC (рандомизация ОС)" if local else "не в базе IEEE"), local

def main():
    path = sys.argv[1] if len(sys.argv) > 1 else None
    lines = open(path, encoding="utf-8") if path else sys.stdin
    rows = []
    for line in lines:
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        p = line.split()
        if len(p) >= 2:
            rows.append((p[0], p[1], p[2] if len(p) > 2 else p[1]))
    for sub, ip, mac in rows:
        v, loc = resolve(mac)
        tag = "  [случайный MAC]" if (loc and "приватн" in v) else ""
        print(f"{sub:>3} | {ip:<15} | {mac:<17} | {v}{tag}")
    print(f"\nИтого устройств: {len(rows)}")
    print("Производители:")
    for v, c in Counter(resolve(m)[0] for _, _, m in rows).most_common():
        print(f"  {c:>3}  {v}")
    print("Случайных (приватных) MAC:", sum(1 for _, _, m in rows if "приватн" in resolve(m)[0]))

if __name__ == "__main__":
    main()
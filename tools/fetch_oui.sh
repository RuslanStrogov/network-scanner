#!/usr/bin/env bash
# Обновление офлайн-базы IEEE OUI (MA-L / MA-M / IAB) для резолвера вендоров.
# Результат кладём в data/ieee/ (используется scanner/oui.py и tools/oui_lookup.py).
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/data/ieee"
mkdir -p "$DIR"
echo "[oui] загрузка свежих реестров IEEE → $DIR"
curl -fsS --max-time 60 -o "$DIR/oui.csv"    "https://standards-oui.ieee.org/oui/oui.csv"
curl -fsS --max-time 60 -o "$DIR/mam.csv"    "https://standards-oui.ieee.org/oui28/mam.csv"
curl -fsS --max-time 60 -o "$DIR/oui36.csv"  "https://standards-oui.ieee.org/oui36/oui36.csv"
wc -c "$DIR"/*.csv
echo "[oui] готово"
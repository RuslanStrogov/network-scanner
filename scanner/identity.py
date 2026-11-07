"""Идентичность устройства: стабильный fingerprint, устойчивый к смене IP.

IP — не личность: DHCP его меняет (.169 может быть тем же девайсом, что и .166).
Личность устройства = fingerprint, построенный по приоритету источников:

  1. MAC  — самый надёжный, но виден только в своём L2-сегменте;
  2. композит — subnet + hostname + vendor + набор портов (для routed/L3, где MAC недостижим);
  3. weak — subnet + IP (когда вообще нет признаков; такие девайсы НЕ алертим поштучно).

mac_random=True означает локально-администрируемый MAC (рандомизация ОС, приватные Wi-Fi-адреса).
Такие девайсы не мёржатся как «то же устройство» и не считаются «новыми» как угроза.
"""
import hashlib
import re
from typing import Iterable, Optional, Tuple

# уровень достоверности идентичности
LEVEL_MAC = "mac"
LEVEL_COMPOSITE = "composite"
LEVEL_WEAK = "weak"


def normalize_mac(mac: Optional[str]) -> Optional[str]:
    """'3c:0b:4f:f5:c7:b2' → '3C0B4FF5C7B2'; None если не похоже на MAC."""
    if not mac:
        return None
    m = re.sub(r"[^0-9A-Fa-f]", "", str(mac)).upper()
    return m if len(m) == 12 else None


def is_random_mac(mac: Optional[str]) -> bool:
    """True, если MAC локально-администрируемый (2-й бит первого октета)."""
    m = normalize_mac(mac)
    if not m:
        return False
    try:
        return bool(int(m[1], 16) & 2)
    except ValueError:
        return False


def format_mac(mac: Optional[str]) -> Optional[str]:
    m = normalize_mac(mac)
    return ":".join(m[i:i + 2] for i in range(0, 12, 2)) if m else None


def _ports_key(ports: Optional[Iterable]) -> str:
    try:
        return ",".join(sorted(str(int(p)) for p in (ports or []))[:8])
    except Exception:
        return ""


def identify(ip: str = "", mac: Optional[str] = None, hostname: Optional[str] = None,
             vendor: Optional[str] = None, subnet: Optional[str] = None,
             ports: Optional[Iterable] = None) -> Tuple[str, str, bool]:
    """Вернуть (fingerprint, level, mac_random).

    fingerprint — стабильный ключ устройства в виде строки.
    level       — 'mac' | 'composite' | 'weak' (достоверность).
    mac_random  — локально-администрируемый MAC.
    """
    nmac = normalize_mac(mac)
    rnd = is_random_mac(nmac)

    if nmac:
        return f"mac:{nmac}", LEVEL_MAC, rnd

    host = (hostname or "").strip().lower()
    vend = (vendor or "").strip().lower()
    pk = _ports_key(ports)
    if host or vend or pk:
        raw = f"{(subnet or '').strip()}|{host}|{vend}|{pk}"
        h = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]
        return f"comp:{h}", LEVEL_COMPOSITE, False

    # никаких признаков — идентичность слабая (по IP); поштучно не алертим
    raw = f"{(subnet or '').strip()}|{ip}"
    h = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]
    return f"weak:{h}", LEVEL_WEAK, False

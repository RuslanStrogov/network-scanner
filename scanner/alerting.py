"""Классификация событий сети и решение о канале (instant / digest / silent).

Правила (см. docs/ALERTING-PLAN.md):
  • first_ever          — fingerprint не встречался НИКОГДА, постоянный MAC → 🔴 instant
  • foreign_persistent  — вне реестра, держится ≥ N сканов, не рандом-MAC → 🔴 instant
  • critical_offline    — критичное устройство пропало → 🔴 instant
  • resident_come/go    — «своё» устройство вошло/вышло → 🟢 digest
  • identity_change     — тот же fingerprint, сменил IP → 🟢 digest
  • new_random          — новый телефон с рандом-MAC → 🟢 digest
  • no_identity         — нет MAC/hostname/вендора → ⚪ silent (только запись)
  • burst               — всплеск новичков → 🔴 instant (возможна компрометация)
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .identity import LEVEL_WEAK

INSTANT = "instant"
DIGEST = "digest"
SILENT = "silent"

FIRST_EVER = "first_ever"
FOREIGN_PERSISTENT = "foreign_persistent"
CRITICAL_OFFLINE = "critical_offline"
RESIDENT_COME = "resident_come"
RESIDENT_GO = "resident_go"
IDENTITY_CHANGE = "identity_change"
NEW_RANDOM = "new_random"
NO_IDENTITY = "no_identity"
BURST = "burst"

HUMAN = {
    FIRST_EVER: "🆕 новое устройство (никогда не встречалось)",
    FOREIGN_PERSISTENT: "🚨 чужое устройство в сети (вне реестра, уже не раз)",
    CRITICAL_OFFLINE: "⚠️ критичное устройство оффлайн",
    RESIDENT_COME: "→ устройство появилось",
    RESIDENT_GO: "← устройство ушло",
    IDENTITY_CHANGE: "IP сменился (то же устройство)",
    NEW_RANDOM: "появился телефон с приватным (рандом) MAC",
    NO_IDENTITY: "устройство без признаков идентичности",
    BURST: "🚨 всплеск новых устройств — возможна компрометация Wi-Fi",
}


@dataclass
class Event:
    kind: str
    fp: str
    ip: str
    urgency: str
    detail: str = ""
    device: dict = field(default_factory=dict)

    @property
    def title(self) -> str:
        return HUMAN.get(self.kind, self.kind)


def _defaults(cfg: dict) -> dict:
    n = (cfg or {}).get("notifications", {}) or {}
    return {
        "min_seen_for_foreign_alert": int(n.get("min_seen_for_foreign_alert", 3)),
        "burst_threshold": int(n.get("burst_threshold", 5)),
    }


def classify(curr_up: List, curr_down: List, prev_devices: List[dict],
             db, cfg: dict, ts: str,
             critical_devices: Optional[set] = None) -> List[Event]:
    """Сопоставить текущий скан с прошлым состоянием и историей → список Event."""
    c = _defaults(cfg)
    critical = set(critical_devices or [])
    events: List[Event] = []

    prev_by_fp: Dict[str, dict] = {}
    for d in prev_devices or []:
        fp = d.get("fingerprint")
        if fp:
            # предпочитаем запись со статусом up — у застарелых down-дубликатов
            # (старый IP того же устройства в реестре) не должно быть приоритета,
            # иначе каждый скан ложно рапортует «IP сменился».
            cur = prev_by_fp.get(fp)
            if cur is None or (cur.get("status") != "up" and d.get("status") == "up"):
                prev_by_fp[fp] = d
        # совместимость со старыми состояниями без fingerprint — по MAC
        mac = (d.get("mac") or "").lower()
        if mac:
            mkey = f"mac:{mac.replace(':', '').upper()}"
            cur = prev_by_fp.get(mkey)
            if cur is None or (cur.get("status") != "up" and d.get("status") == "up"):
                prev_by_fp[mkey] = d

    # --- текущие online
    new_permanent: List[Event] = []
    curr_fps = set()
    for d in curr_up:
        fp = getattr(d, "fingerprint", None)
        if not fp:
            continue
        curr_fps.add(fp)
        level = getattr(d, "identity_level", None)
        dev = d.to_dict() if hasattr(d, "to_dict") else dict(d)
        ip = getattr(d, "ip", dev.get("ip", ""))
        mac_random = bool(getattr(d, "mac_random", False))
        known = bool(getattr(d, "known", False))

        if level == LEVEL_WEAK:
            events.append(Event(NO_IDENTITY, fp, ip, SILENT,
                                "нет MAC/hostname/вендора", dev))
            continue

        count = db.count_by_fingerprint(fp, before_ts=ts) if db else 0
        was_up = prev_by_fp.get(fp, {}).get("status") == "up"

        if count == 0 and fp not in prev_by_fp:
            if mac_random and not known:
                events.append(Event(NEW_RANDOM, fp, ip, DIGEST,
                                    "приватный MAC (рандомизация ОС)", dev))
            else:
                new_permanent.append(Event(FIRST_EVER, fp, ip, INSTANT,
                                           "постоянный MAC, в истории не было", dev))
        elif not known and not mac_random and count >= c["min_seen_for_foreign_alert"]:
            events.append(Event(FOREIGN_PERSISTENT, fp, ip, INSTANT,
                                f"вне реестра, замечено {count} раз(а)", dev))
        else:
            if not was_up:  # вернулось в сеть
                events.append(Event(RESIDENT_COME, fp, ip, DIGEST, "", dev))
            old_ip = prev_by_fp.get(fp, {}).get("ip")
            if old_ip and old_ip != ip:
                events.append(Event(IDENTITY_CHANGE, fp, ip, DIGEST,
                                    f"был {old_ip}", dev))

    # --- всплеск новичков
    if len(new_permanent) >= c["burst_threshold"]:
        ips = ", ".join(e.ip for e in new_permanent)
        events.append(Event(BURST, "", "", INSTANT,
                            f"{len(new_permanent)} новых постоянных MAC: {ips}",
                            {"ips": [e.ip for e in new_permanent]}))
    else:
        events.extend(new_permanent)

    # --- оффлайн / уход
    for d in curr_down:
        fp = getattr(d, "fingerprint", None)
        dev = d.to_dict() if hasattr(d, "to_dict") else dict(d)
        ip = getattr(d, "ip", dev.get("ip", ""))
        if fp and fp in curr_fps:
            continue
        prev = prev_by_fp.get(fp, {}) if fp else {}
        was_up = prev.get("status") == "up"
        if ip in critical:
            if was_up:
                events.append(Event(CRITICAL_OFFLINE, fp or f"ip:{ip}", ip, INSTANT, "критичное", dev))
        elif was_up:
            events.append(Event(RESIDENT_GO, fp or f"ip:{ip}", ip, DIGEST, "", dev))

    return events

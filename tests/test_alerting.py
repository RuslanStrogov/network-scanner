"""Юнит-тесты идентичности и классификации (без сети и без Telegram)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scanner.models import Device
from scanner.identity import (identify, is_random_mac, normalize_mac,
                              LEVEL_MAC, LEVEL_COMPOSITE, LEVEL_WEAK)
from scanner.alerting import (classify, FIRST_EVER, FOREIGN_PERSISTENT,
                              CRITICAL_OFFLINE, NO_IDENTITY, IDENTITY_CHANGE,
                              RESIDENT_COME, BURST, INSTANT, DIGEST, SILENT)


class FakeDB:
    """Заглушка истории: fp -> число прошлых появлений."""
    def __init__(self, counts=None):
        self.counts = counts or {}
        self.alerts = {}

    def count_by_fingerprint(self, fp, before_ts=None):
        return self.counts.get(fp, 0)

    def last_alert(self, fp):
        return self.alerts.get(fp)


def dev(ip, **kw):
    d = Device(ip=ip, status="up", **kw)
    fp, level, rnd = identify(ip=ip, mac=kw.get("mac"), hostname=kw.get("hostname"),
                              vendor=kw.get("vendor"), subnet=kw.get("subnet"),
                              ports=kw.get("ports"))
    d.fingerprint, d.identity_level, d.mac_random = fp, level, rnd
    return d


CFG = {"notifications": {"min_seen_for_foreign_alert": 3, "burst_threshold": 5}}


def test_identity_mac():
    fp, lvl, rnd = identify(ip="203.0.113.5", mac="3c:0b:4f:f5:c7:b2")
    assert lvl == LEVEL_MAC and rnd is False
    assert fp == "mac:3C0B4FF5C7B2"


def test_identity_weak():
    fp, lvl, rnd = identify(ip="203.0.113.169")
    assert lvl == LEVEL_WEAK and rnd is False


def test_identity_composite_and_random():
    fp, lvl, _ = identify(ip="198.51.100.5", hostname="home-keenetic", vendor="Keenetic")
    assert lvl == LEVEL_COMPOSITE and fp.startswith("comp:")
    # один и тот же композит при смене IP → тот же fingerprint
    fp2, _, _ = identify(ip="198.51.100.99", hostname="home-keenetic", vendor="Keenetic")
    assert fp == fp2
    assert is_random_mac("da:a1:19:00:00:01") is True
    assert normalize_mac("nope") is None


def test_never_seen_permanent_mac_is_instant_first_ever():
    d = dev("203.0.113.200", mac="3c:0b:4f:11:22:33", vendor="Acme")
    evs = classify([d], [], [], FakeDB(), CFG, "2026-11-07T12:00:00")
    kinds = {(e.kind, e.urgency) for e in evs}
    assert (FIRST_EVER, INSTANT) in kinds


def test_no_identity_is_silent():
    d = dev("203.0.113.169")  # nothing → weak
    evs = classify([d], [], [], FakeDB(), CFG, "2026-11-07T12:00:00")
    assert [(e.kind, e.urgency) for e in evs] == [(NO_IDENTITY, SILENT)]


def test_ip_change_is_digest_not_new():
    d = dev("203.0.113.169", mac="14:10:9f:d1:5a:bd", vendor="Tuya", known=True)
    fp = d.fingerprint
    prev = [{"fingerprint": fp, "ip": "203.0.113.166", "status": "up", "mac": "14:10:9f:d1:5a:bd"}]
    evs = classify([d], [], prev, FakeDB({fp: 5}), CFG, "2026-11-07T12:00:00")
    kinds = {e.kind for e in evs}
    assert FIRST_EVER not in kinds
    assert IDENTITY_CHANGE in kinds
    assert all(e.urgency == DIGEST for e in evs if e.kind == IDENTITY_CHANGE)


def test_foreign_persistent_escalates():
    d = dev("203.0.113.201", mac="3c:0b:4f:ef:00:01", vendor="Unknown")
    fp = d.fingerprint
    prev = [{"fingerprint": fp, "ip": "203.0.113.201", "status": "up"}]
    evs = classify([d], [], prev, FakeDB({fp: 5}), CFG, "2026-11-07T12:00:00")
    assert any(e.kind == FOREIGN_PERSISTENT and e.urgency == INSTANT for e in evs)


def test_resident_come_and_critical_offline():
    # come: известное устройство вернулось
    d = dev("203.0.113.44", mac="3c:0b:4f:dd:ee:44", vendor="X", known=True)
    fp = d.fingerprint
    prev = [{"fingerprint": fp, "ip": "203.0.113.44", "status": "down"}]
    evs = classify([d], [], prev, FakeDB({fp: 9}), CFG, "2026-11-07T12:00:00")
    assert any(e.kind == RESIDENT_COME and e.urgency == DIGEST for e in evs)

    # offline critical
    d2 = dev("203.0.113.1", mac="3c:0b:4f:dd:ee:01", vendor="Router", known=True)
    fp2 = d2.fingerprint
    d2.status = "down"
    prev2 = [{"fingerprint": fp2, "ip": "203.0.113.1", "status": "up"}]
    evs2 = classify([], [d2], prev2, FakeDB({fp2: 50}), CFG, "2026-11-07T12:00:00",
                    critical_devices={"203.0.113.1"})
    assert any(e.kind == CRITICAL_OFFLINE and e.urgency == INSTANT for e in evs2)


def test_burst_aggregates():
    devs = [dev(f"203.0.113.2{i}", mac=f"3c:0b:4f:00:00:0{i}", vendor="X") for i in range(6)]
    evs = classify(devs, [], [], FakeDB(), CFG, "2026-11-07T12:00:00")
    assert any(e.kind == BURST and e.urgency == INSTANT for e in evs)
    assert not any(e.kind == FIRST_EVER for e in evs)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    ok = 0
    for fn in fns:
        fn()
        ok += 1
        print(f"  ✓ {fn.__name__}")
    print(f"\n{ok} тестов прошло")

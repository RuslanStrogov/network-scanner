"""Модели данных network-scanner."""
from dataclasses import dataclass, field, asdict
from typing import List, Optional
from datetime import datetime


@dataclass
class Device:
    ip: str
    subnet: str = ""
    mac: Optional[str] = None
    vendor: Optional[str] = None
    hostname: Optional[str] = None
    status: str = "down"            # up | down
    # из реестра
    type: Optional[str] = None
    model: Optional[str] = None
    firmware: Optional[str] = None
    role: Optional[str] = None
    criticality: Optional[str] = None
    ports: List[int] = field(default_factory=list)
    entry_points: List[str] = field(default_factory=list)
    notes: Optional[str] = None
    source: Optional[str] = None
    confidence: Optional[str] = None
    # динамика
    first_seen: Optional[str] = None
    last_seen: Optional[str] = None
    known: bool = False             # есть ли в реестре
    # идентичность (v0.3)
    fingerprint: Optional[str] = None   # стабильный id (mac/composite/weak)
    identity_level: Optional[str] = None  # mac | composite | weak
    mac_random: bool = False        # локально-администрируемый MAC (рандомизация ОС)
    household: Optional[str] = None  # flat32 | home | shared (владелец/дом)
    first_seen_ip: Optional[str] = None  # первый IP (история миграций)

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def is_critical(self) -> bool:
        return self.criticality in ("critical", "high")


@dataclass
class ScanResult:
    subnet: str
    started: str
    finished: str
    devices: List[Device] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "subnet": self.subnet,
            "started": self.started,
            "finished": self.finished,
            "device_count": len(self.devices),
            "up": sum(1 for d in self.devices if d.status == "up"),
            "devices": [d.to_dict() for d in self.devices],
        }


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")
"""Загрузка канонического реестра устройств (registry/devices.yaml)."""
import os
from typing import Dict, List, Optional
import yaml


class Registry:
    def __init__(self, path: str):
        self.path = os.path.expanduser(path)
        self.meta = {}
        self.subnets: List[dict] = []
        self.devices: List[dict] = []
        self.by_ip: Dict[str, dict] = {}
        self.by_mac: Dict[str, dict] = {}
        self._load()

    def _load(self):
        if not os.path.exists(self.path):
            return
        with open(self.path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        self.meta = data.get("meta", {})
        self.subnets = data.get("subnets", []) or []
        self.devices = data.get("devices", []) or []
        for d in self.devices:
            if d.get("ip"):
                self.by_ip[d["ip"]] = d
            m = (d.get("mac") or "").lower()
            if m:
                self.by_mac[m] = d

    def lookup(self, ip: str, mac: Optional[str] = None) -> Optional[dict]:
        if ip in self.by_ip:
            return self.by_ip[ip]
        if mac:
            return self.by_mac.get(mac.lower())
        return None

    def subnet_of(self, ip: str) -> str:
        import ipaddress
        a = ipaddress.ip_address(ip)
        for s in self.subnets:
            try:
                if a in ipaddress.ip_network(s["cidr"], strict=False):
                    return s["cidr"]
            except Exception:
                continue
        return ""
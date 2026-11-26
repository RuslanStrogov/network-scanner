"""Ядро сканера: мультиподсеть, MAC/vendor (OUI), слияние с реестром."""
import re
import subprocess
from datetime import datetime
from typing import List, Dict, Optional

from .models import Device, ScanResult, now
from .oui import OuiResolver
from .registry import Registry
from .identity import identify, is_random_mac


class NetworkScanner:
    def __init__(self, subnets: List[str], registry: Optional[Registry] = None,
                 nmap_path: str = "nmap", timeout: int = 180,
                 reverse_dns: bool = True, arp_fill: bool = True):
        self.subnets = subnets
        self.nmap_path = nmap_path
        self.timeout = timeout
        self.oui = OuiResolver()
        self.registry = registry
        self.reverse_dns = reverse_dns
        self.arp_fill = arp_fill

    # ---------------------------------------------------------------- scanning
    def _nmap_sn(self, subnet: str) -> str:
        args = [self.nmap_path, "-sn", "-T4", "--max-retries", "2"]
        if not self.reverse_dns:
            args.append("-n")          # отключить обратный DNS (быстрее, но без hostname)
        args.append(subnet)
        try:
            r = subprocess.run(args, capture_output=True, text=True, timeout=self.timeout)
            return r.stdout
        except Exception as e:
            return f"# nmap error: {e}"

    @staticmethod
    def _arp_table() -> Dict[str, str]:
        """ip → MAC из ARP-кэша ядра (добор для хостов, найденных по ICMP, а не ARP)."""
        table: Dict[str, str] = {}
        try:
            with open("/proc/net/arp", encoding="utf-8") as f:
                next(f, None)  # header
                for line in f:
                    parts = line.split()
                    if len(parts) >= 4:
                        ip, mac = parts[0], parts[3]
                        if mac and mac != "00:00:00:00:00:00":
                            table[ip] = mac.upper()
        except Exception:
            pass
        return table

    @staticmethod
    def _parse_sn(output: str, subnet: str) -> List[Dict]:
        """Разбор nmap -sn: ip, hostname, mac, vendor."""
        hosts, cur = [], None
        for line in output.splitlines():
            line = line.strip()
            if line.startswith("Nmap scan report for"):
                rest = line[len("Nmap scan report for"):].strip()
                hostname, ip = None, rest
                m = re.match(r"^(.*?)\s+\((\d+\.\d+\.\d+\.\d+)\)$", rest)
                if m:
                    hostname, ip = m.group(1).strip(), m.group(2)
                cur = {"ip": ip, "hostname": hostname, "mac": None, "vendor": None, "subnet": subnet}
                hosts.append(cur)
            elif cur is not None and line.startswith("MAC Address:"):
                rest = line[len("MAC Address:"):].strip()
                m = re.match(r"^([0-9A-Fa-f:]{17})\s*(?:\((.*)\))?$", rest)
                if m:
                    cur["mac"] = m.group(1).upper()
                    cur["vendor"] = m.group(2)
        return hosts

    # ---------------------------------------------------------------- merging
    def _enrich(self, h: Dict) -> Device:
        mac = h.get("mac")
        vendor = h.get("vendor") or self.oui.lookup(mac)
        reg = self.registry.lookup(h["ip"], mac) if self.registry else None
        d = Device(
            ip=h["ip"], subnet=h.get("subnet", ""), mac=mac,
            vendor=vendor, hostname=h.get("hostname"), status="up",
            first_seen=now(), last_seen=now(), known=bool(reg),
        )
        if reg:
            # live MAC вендор имеет приоритет; иначе берём из реестра (для routed-подсетей)
            if not d.mac and reg.get("mac"):
                d.mac = reg["mac"]
            if not d.vendor and reg.get("vendor"):
                d.vendor = reg["vendor"]
            for f in ("type", "model", "firmware", "role", "criticality",
                      "ports", "entry_points", "notes", "source", "confidence",
                      "household"):
                if reg.get(f) is not None:
                    setattr(d, f, reg.get(f))
            if reg.get("hostname"):
                d.hostname = reg["hostname"]
        # идентичность (fingerprint) — после обогащения из реестра
        fp, level, rnd = identify(
            ip=d.ip, mac=d.mac, hostname=d.hostname, vendor=d.vendor,
            subnet=d.subnet, ports=d.ports)
        d.fingerprint, d.identity_level, d.mac_random = fp, level, rnd
        d.first_seen_ip = d.ip
        return d

    def scan_subnet(self, subnet: str) -> ScanResult:
        started = now()
        out = self._nmap_sn(subnet)
        hosts = self._parse_sn(out, subnet)
        if self.arp_fill:
            arp = self._arp_table()
            for h in hosts:
                if not h.get("mac") and h["ip"] in arp:
                    h["mac"] = arp[h["ip"]]
                    if not h.get("vendor"):
                        h["vendor"] = self.oui.lookup(h["mac"])
        devices = [self._enrich(h) for h in hosts]
        return ScanResult(subnet=subnet, started=started, finished=now(), devices=devices)

    def scan_all(self) -> List[ScanResult]:
        return [self.scan_subnet(s) for s in self.subnets]

    # ------------------------------------------------------ registry extras
    def known_but_down(self, results: List[ScanResult]) -> List[Device]:
        """Устройства из реестра, не ответившие ни в одной подсети."""
        seen = {d.ip for r in results for d in r.devices}
        # MAC, уже найденные в сети на других IP: старые записи реестра под их
        # прежними адресами НЕ добавляем — иначе плодятся дубликаты fingerprint
        # и алерты вечно рапортуют «IP сменился».
        live_macs = {(d.mac or "").lower() for r in results for d in r.devices if d.mac}
        out = []
        if not self.registry:
            return out
        for rd in self.registry.devices:
            ip = rd.get("ip")
            rmac = (rd.get("mac") or "").lower()
            if rmac and rmac in live_macs:
                continue
            if ip and ip not in seen:
                d = Device(ip=ip, subnet=self.registry.subnet_of(ip),
                           mac=rd.get("mac"), vendor=rd.get("vendor"),
                           hostname=rd.get("hostname"), status="down",
                           known=True, last_seen=None)
                for f in ("type", "model", "firmware", "role", "criticality",
                          "ports", "entry_points", "notes", "source", "confidence",
                          "household"):
                    setattr(d, f, rd.get(f))
                fp, level, rnd = identify(
                    ip=d.ip, mac=d.mac, hostname=d.hostname, vendor=d.vendor,
                    subnet=d.subnet, ports=d.ports)
                d.fingerprint, d.identity_level, d.mac_random = fp, level, rnd
                d.first_seen_ip = d.ip
                out.append(d)
        return out
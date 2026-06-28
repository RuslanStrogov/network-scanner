"""Core network scanner module."""
import subprocess
import json
from datetime import datetime
from typing import List, Dict, Optional
from dataclasses import dataclass, asdict

@dataclass
class Device:
    ip: str
    mac: Optional[str]
    hostname: Optional[str]
    vendor: Optional[str]
    status: str  # "up" | "down"
    first_seen: str
    last_seen: str

class NetworkScanner:
    def __init__(self, subnet: str, nmap_path: str = "nmap"):
        self.subnet = subnet
        self.nmap_path = nmap_path

    def scan(self) -> List[Device]:
        """Run nmap -sn and parse results into Device list."""
        result = subprocess.run(
            [self.nmap_path, "-sn", self.subnet],
            capture_output=True, text=True, timeout=120
        )
        return self._parse_nmap_output(result.stdout)

    def _parse_nmap_output(self, output: str) -> List[Device]:
        """Parse nmap -sn output into Device objects."""
        devices = []
        lines = output.strip().split('\n')
        ts = datetime.now().isoformat()
        for line in lines:
            if "Nmap scan report for" in line:
                ip = line.split("for")[-1].strip().strip("()")
                hostname = None
                if "(" in line and ")" in line:
                    hostname = line.split("for")[-1].split("(")[0].strip()
                devices.append(Device(
                    ip=ip, mac=None, hostname=hostname,
                    vendor=None, status="up",
                    first_seen=ts, last_seen=ts
                ))
        return devices

    def scan_to_file(self, output_path: str) -> List[Device]:
        """Scan and save results to JSON file."""
        devices = self.scan()
        data = {
            "timestamp": datetime.now().isoformat(),
            "subnet": self.subnet,
            "device_count": len(devices),
            "devices": [asdict(d) for d in devices]
        }
        with open(output_path, 'w') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return devices

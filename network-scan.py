#!/usr/bin/env python3
"""Обратная совместимость: старый entry-point → новый sync.py.

Раньше: network-scan.py — скан одной подсети (203.0.113.0/24) → JSON.
Теперь: всё в sync.py (мультиподсеть + реестр + БД + алерты).
"""
import sys, runpy
from pathlib import Path

if __name__ == "__main__":
    sys.argv = [str(Path(__file__).parent / "sync.py")] + sys.argv[1:]
    runpy.run_path(sys.argv[0], run_name="__main__")
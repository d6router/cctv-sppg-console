"""Info sistem mini PC: RAM, disk, CPU, OS, uptime, suhu."""
from __future__ import annotations

import platform
import re
import shutil
import subprocess
import time
from pathlib import Path

import psutil


def _cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "-"


def _temp_c():
    try:
        temps = psutil.sensors_temperatures()
        for key in ("coretemp", "k10temp", "zenpower", "x86_pkg_temp", "acpitz"):
            if temps.get(key):
                return round(temps[key][0].current)
        if temps:
            return round(list(temps.values())[0][0].current)
    except Exception:
        pass
    return None


def _os_pretty() -> str:
    try:
        r = subprocess.run(["lsb_release", "-ds"], capture_output=True, text=True, timeout=4)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip().strip('"')
    except Exception:
        pass
    return f"{platform.system()} ({platform.release()})"


def _net_internet() -> dict:
    """Deteksi kasar internet: ping 1.1.1.1 (bukan speedtest penuh — v1 jujur)."""
    try:
        r = subprocess.run(["ping", "-c", "1", "-W", "2", "1.1.1.1"], capture_output=True, text=True, timeout=5)
        if r.returncode == 0:
            import re as _re
            m = _re.search(r"time=([\d.]+)", r.stdout)
            return {"ok": True, "ms": float(m.group(1)) if m else None}
    except Exception:
        pass
    return {"ok": False, "ms": None}


def collect() -> dict:
    mem = psutil.virtual_memory()
    disk = shutil.disk_usage("/")
    up_s = max(0, int(time.time() - psutil.boot_time()))
    up_txt = f"{up_s // 86400} hr {(up_s % 86400) // 3600} mnt" if up_s >= 3600 else f"{up_s // 60} mnt"
    cpu_pct = psutil.cpu_percent(interval=0.15)
    ram_pct = mem.percent
    disk_pct = round(disk.used / disk.total * 100, 1) if disk.total else 0
    return {
        "hostname": platform.node() or "-",
        "os": _os_pretty(),
        "kernel": platform.release(),
        "uptime_txt": up_txt,
        "cpu_model": _cpu_model(),
        "cpu_cores": psutil.cpu_count() or 0,
        "cpu_pct": cpu_pct,
        "temp_c": _temp_c(),
        "ram": {
            "total_gb": round(mem.total / 2**30, 1),
            "used_gb": round((mem.total - mem.available) / 2**30, 1),
            "pct": round(ram_pct, 1),
        },
        "disk": {
            "total_gb": round(disk.total / 2**30, 1),
            "used_gb": round(disk.used / 2**30, 1),
            "pct": disk_pct,
        },
        "spec_bgn_ok": bool(mem.total >= 7.5 * 2**30 and psutil.cpu_count() >= 4),
        "internet": _net_internet(),
    }

"""Test jaringan: ping, traceroute, cek port — hasil berupa baris log siap tampilkan."""
from __future__ import annotations

import re
import shutil
import socket

from .common import EngineError, run

SERVICE_NAMES = {22: "SSH", 80: "HTTP", 443: "HTTPS", 554: "RTSP", 8000: "HTTP-alt", 8899: "ONVIF"}
HOST_RE = re.compile(r"^[A-Za-z0-9.\-_:]{1,253}$")


def _validate_host(host: str) -> str:
    host = (host or "").strip()
    if not HOST_RE.match(host):
        raise EngineError("Hostname/IP tidak valid.")
    if host.startswith(".") or ".." in host:
        raise EngineError("Hostname/IP tidak valid.")
    return host


def ping(host: str, count: int = 4) -> dict:
    host = _validate_host(host)
    if not shutil.which("ping"):
        return {"lines": [{"level": "err", "text": "'ping' tidak ditemukan di sistem ini."}]}
    r = run(["ping", "-c", str(count), "-W", "2", host], timeout=count * 3 + 6)
    lines = [{"level": "info", "text": f"PING {host} — 4 paket, timeout 2 dtk/hop"}]
    for raw in (r.stdout or "").splitlines():
        raw = raw.strip()
        if not raw:
            continue
        lv = "info"
        if "time=" in raw:
            lv = "info"
        if "% packet loss" in raw or "rtt min" in raw or "packets transmitted" in raw:
            lv = "ok" if ", 0% packet loss" in raw else "warn"
        lines.append({"level": lv, "text": raw})
    if r.returncode != 0 and len(lines) <= 1:
        lines.append({"level": "err", "text": (r.stderr or "host tidak merespon / tidak dikenal").strip()[:200]})
    return {"lines": lines}


def traceroute(host: str, max_hops: int = 15) -> dict:
    host = _validate_host(host)
    if not shutil.which("traceroute"):
        return {"lines": [{"level": "err", "text": "'traceroute' belum terpasang — jalankan: apt install traceroute"}]}
    r = run(["traceroute", "-m", str(max_hops), "-w", "2", host], timeout=70)
    lines = [{"level": "info", "text": f"traceroute ke {host}, maks {max_hops} hop"}]
    for raw in (r.stdout or "").splitlines()[1:]:
        raw = raw.rstrip()
        if not raw:
            continue
        lv = "warn" if "* * *" in raw else "info"
        lines.append({"level": lv, "text": raw})
    if len(lines) == 1:
        lines.append({"level": "err", "text": "Tidak ada hasil — host tidak dikenal atau jaringan putus."})
    else:
        lines.append({"level": "ok", "text": "Traceroute selesai."})
    return {"lines": lines}


def port_check(host: str, port: int) -> dict:
    host = _validate_host(host)
    try:
        port = int(port)
        assert 1 <= port <= 65535
    except Exception:
        raise EngineError("Port harus angka 1–65535.")
    name = SERVICE_NAMES.get(port, "TCP")
    try:
        with socket.create_connection((host, port), timeout=3):
            return {"lines": [
                {"level": "info", "text": f"Menguji {host}:{port} ({name})…"},
                {"level": "ok", "text": f"✓ Port {port} TERBUKA — {name} merespon dalam koneksi TCP langsung."},
            ]}
    except OSError as e:
        reason = "refused (tidak ada yang listen)" if "refused" in str(e).lower() else "timeout/filtered"
        return {"lines": [
            {"level": "info", "text": f"Menguji {host}:{port} ({name})…"},
            {"level": "err", "text": f"✗ Port {port} TERTUTUP — {reason}."},
        ]}


def test(host: str, tool: str, port: int = 554) -> dict:
    if tool == "ping":
        return ping(host)
    if tool == "trace":
        return traceroute(host)
    if tool == "port":
        return port_check(host, port)
    raise EngineError("Tool harus ping / trace / port.")

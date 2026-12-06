"""Kontrol service systemd dengan whitelist (aman: tidak bisa sentuh unit sembarangan)."""
from __future__ import annotations

import os

from .common import EngineError, is_root, run, run_root

WATCH = [
    ("onvif-agent", "Agen CCTV SIPGN — tarik RTSP/ONVIF ke pusat"),
    ("tailscaled", "VPN BGN (SIPGN) — daemon utama, interface tailscale0"),
    ("tailscaled-owner", "Remote owner — daemon userspace terpisah, port 41642"),
    ("ssh", "OpenSSH server — wajib untuk akses remote"),
    ("systemd-timesyncd", "Sinkronisasi waktu (NTP) — syarat verifikasi BGN"),
]

ACTIONS = ("restart", "stop", "start")


def _extra_units() -> set:
    return {u.strip() for u in os.environ.get("CCTV_SPPG_EXTRA_UNITS", "").split(",") if u.strip()}


def allowed_units() -> set:
    return {u for u, _ in WATCH} | _extra_units()


def _unit_exists(unit: str) -> bool:
    # systemctl show MENGBOHONGI unit hilang (returns "inactive", rc 0) — pakai cat
    return run(["systemctl", "cat", unit], timeout=6).returncode == 0


def _since(unit: str) -> str:
    r = run(["systemctl", "show", unit, "-p", "ExecMainStartTimestamp", "--value"], timeout=6)
    return r.stdout.strip() or "-"


def list_services() -> list:
    out = []
    for unit, desc in WATCH:
        if not _unit_exists(unit):
            out.append({"name": unit, "desc": desc, "state": "not_installed", "since": "-"})
            continue
        r = run(["systemctl", "show", unit, "-p", "ActiveState", "--value"], timeout=6)
        state = (r.stdout or "").strip() or "not-found"
        if state in ("not-found", "unknown"):
            state = "not_installed"
        elif state == "active":
            state = "running"
        elif state == "inactive":
            state = "stopped"
        out.append({"name": unit, "desc": desc, "state": state, "since": _since(unit) if state == "running" else "-"})
    # unit tambahan (untuk QA / integrasi)
    for unit in sorted(_extra_units()):
        if not _unit_exists(unit):
            out.append({"name": unit, "desc": "(unit tambahan)", "state": "not_installed", "since": "-"})
            continue
        r = run(["systemctl", "show", unit, "-p", "ActiveState", "--value"], timeout=6)
        state = (r.stdout or "").strip() or "not-found"
        if state == "active":
            state = "running"
        elif state == "inactive":
            state = "stopped"
        out.append({"name": unit, "desc": "(unit tambahan)", "state": state, "since": _since(unit) if state == "running" else "-"})
    return out


def act(unit: str, action: str, password: str | None = None) -> dict:
    if action not in ACTIONS:
        raise EngineError(f"Aksi '{action}' tidak dikenal (harus restart/stop/start).")
    if unit not in allowed_units():
        raise EngineError(f"Unit '{unit}' tidak ada dalam daftar yang boleh dikontrol.")
    if not _unit_exists(unit):
        raise EngineError(f"Layanan '{unit}' tidak terinstall di sistem ini — tidak ada yang perlu dijalankan.")
    r = run_root(["systemctl", action, unit], password=password, timeout=30)
    c = run(["systemctl", "show", unit, "-p", "ActiveState", "--value"], timeout=6)
    state = (c.stdout or "").strip()
    if r.returncode != 0:
        raise EngineError((r.stderr or f"systemctl {action} gagal").strip()[:300])
    return {"ok": True, "unit": unit, "action": action, "state": state, "since": _since(unit)}

"""Status VPN BGN + Remote Owner (dual-tailnet) — port logika dari script v1.9.2."""
from __future__ import annotations

import re
import shutil
import subprocess

OWNER_SOCK = "/run/tailscaled-owner.sock"
BGN_PING_TARGET = "10.128.0.3"  # target verifikasi resmi BGN


def _probe(sock: str | None = None) -> dict:
    if not shutil.which("tailscale"):
        return {"state": "NOT_INSTALLED", "ip": "-"}
    cmd = ["tailscale"]
    if sock:
        cmd += [f"--socket={sock}"]
    cmd += ["status"]
    try:
        # timeout pendek: /api/state dipanggil saat startup — 2×6s + version 5s
        # pernah membuat total >15s dan app "tidak muncul" (v0.5.6)
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
    except subprocess.TimeoutExpired:
        return {"state": "OFFLINE", "ip": "-"}
    out = (r.stdout or "").strip().splitlines()
    first = out[0] if out else ""
    if re.match(r"^\d+\.\d+\.\d+\.\d+", first):
        return {"state": "ONLINE", "ip": first.split()[0]}
    low = ((r.stdout or "") + (r.stderr or "")).lower()
    if any(s in low for s in ("logged out", "needslogin", "needs login", "not logged in", "no ip allocated")):
        return {"state": "NEEDS_LOGIN", "ip": "-"}
    return {"state": "OFFLINE", "ip": "-"}


def status() -> dict:
    return {"bgn": _probe(), "owner": _probe(OWNER_SOCK)}


def version() -> str:
    try:
        r = subprocess.run(["tailscale", "version"], capture_output=True, text=True, timeout=3)
        if r.stdout.strip():
            return r.stdout.splitlines()[0].strip()
    except Exception:
        pass
    return "-"


def ping_bgn() -> dict:
    """Verifikasi resmi BGN (10.128.0.3). Hanya relevan saat VPN BGN online."""
    st = _probe()
    if st["state"] != "ONLINE":
        return {"ok": False, "target": BGN_PING_TARGET, "ms": None, "note": "N/A — VPN belum online"}
    try:
        r = subprocess.run(["ping", "-c", "1", "-W", "2", BGN_PING_TARGET], capture_output=True, text=True, timeout=6)
        m = re.search(r"time=([\d.]+)\s*ms", r.stdout)
        ok = r.returncode == 0
        return {"ok": ok, "target": BGN_PING_TARGET, "ms": float(m.group(1)) if m else None,
                "note": "PASS" if ok else "FAIL"}
    except Exception as e:
        return {"ok": False, "target": BGN_PING_TARGET, "ms": None, "note": f"ping gagal: {e.__class__.__name__}"}

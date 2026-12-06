"""Netplan: ganti DHCP <-> Static + backup otomatis + rollback otomatis 15 detik.

Keamanan:
- Interface tailscale*/lo/vlan dll TIDAK bisa diedit dari sini.
- Sebelum apply: semua *.yaml di /etc/netplan dibackup ke /etc/netplan/backup/<ts>/.
- Token rollback disimpan di memori; jika tidak dikonfirmasi "keep" dalam 15 detik,
  watchdog mengembalikan snapshot otomatis.
- Dry-run: kalau bukan root atau netplan tidak tersedia → hanya render preview, tanpa tulis.
"""
from __future__ import annotations

import json
import re
import secrets
import shutil
import threading
import time
from pathlib import Path

import yaml

from .common import EngineError, is_root, run, run_root

NETPLAN_DIR = Path("/etc/netplan")
BACKUP_BASE = NETPLAN_DIR / "backup"
MANAGED_NAME = "50-cctv-console.yaml"
FORBIDDEN_RE = re.compile(r"^(lo$|tailscale|docker|veth|br-|virbr|wg|tun|dummy|zt)")
ROLLBACK_SECONDS = 15

# {token: {"snapshot": {filename: text}, "files": [path...], "expires": float, "dry": bool}}
_PENDING: dict = {}
_LOCK = threading.Lock()


def available() -> bool:
    return shutil.which("netplan") is not None


def list_interfaces() -> list:
    r = run(["ip", "-j", "-4", "addr"], timeout=8)
    try:
        data = json.loads(r.stdout or "[]")
    except json.JSONDecodeError:
        data = []
    out = []
    for ifc in data:
        name = ifc.get("ifname", "")
        if not name:
            continue
        addr = ", ".join(a.get("local", "") for a in ifc.get("addr_info", []) if a.get("local")) or "-"
        out.append({
            "name": name,
            "ip": addr,
            "mode": detect_mode(name),
            "editable": not FORBIDDEN_RE.match(name),
        })
    out.sort(key=lambda x: (not x["editable"], x["name"]))
    return out


def detect_mode(name: str) -> str:
    try:
        for f in sorted(NETPLAN_DIR.glob("*.yaml")):
            doc = yaml.safe_load(f.read_text()) or {}
            eth = ((doc.get("network") or {}).get("ethernets")) or {}
            for _, v in eth.items():
                match = ((v.get("match") or {}).get("name")) or v.get("set-name") or ""
                names = match if isinstance(match, list) else [match, match]
                if name in names:
                    return "dhcp" if v.get("dhcp4") else "static"
    except Exception:
        pass
    return "dhcp"


def _valid_ip(s: str) -> bool:
    if not re.match(r"^\d{1,3}(\.\d{1,3}){3}$", s):
        return False
    try:
        return all(0 <= int(o) <= 255 for o in s.split("."))
    except Exception:
        return False


def render_yaml(iface: str, cfg: dict) -> str:
    mode = cfg.get("mode")
    if mode not in ("dhcp", "static"):
        raise EngineError("Mode harus dhcp atau static.")
    eth = {"match": {"name": iface}, "set-name": iface}
    if mode == "dhcp":
        eth["dhcp4"] = True
    else:
        ip = (cfg.get("ip") or "").strip()
        if not _valid_ip(ip):
            raise EngineError("Format alamat IP tidak valid — contoh: 192.168.1.50")
        try:
            prefix = int(cfg.get("prefix") or 24)
            assert 8 <= prefix <= 32
        except Exception:
            raise EngineError("Prefix subnet tidak valid (8–32).")
        eth["dhcp4"] = False
        eth["addresses"] = [f"{ip}/{prefix}"]
        gw = (cfg.get("gw") or "").strip()
        if gw:
            if not _valid_ip(gw):
                raise EngineError("Format gateway tidak valid.")
            eth["routes"] = [{"to": "default", "via": gw}]
        dns = [d.strip() for d in (cfg.get("dns") or "").split(",") if d.strip()]
        for d in dns:
            if not _valid_ip(d):
                raise EngineError(f"Format DNS tidak valid: {d}")
        if dns:
            eth["nameservers"] = {"addresses": dns}
    return yaml.safe_dump({"network": {"version": 2, "ethernets": {iface: eth}}}, sort_keys=False)


def _backup() -> Path:
    ts = time.strftime("%Y%m%d-%H%M%S")
    dest = BACKUP_BASE / ts
    dest.mkdir(parents=True, exist_ok=True)
    snapshot = {}
    for f in NETPLAN_DIR.glob("*.yaml"):
        snapshot[f.name] = f.read_text()
        shutil.copy2(f, dest / f.name)
    return dest


def _restore(snapshot: dict) -> None:
    # hapus file yang dikelola, tulis ulang snapshot persis
    managed = NETPLAN_DIR / MANAGED_NAME
    if MANAGED_NAME not in snapshot and managed.exists():
        managed.unlink()
    for name, text in snapshot.items():
        (NETPLAN_DIR / name).write_text(text)
    run_root(["netplan", "apply"], timeout=60)


def _auto_rollback(token: str) -> None:
    with _LOCK:
        pend = _PENDING.get(token)
        if not pend:
            return  # sudah dikonfirmasi keep
        del _PENDING[token]
    if not pend["dry"]:
        _restore(pend["snapshot"])


def apply_iface(iface: str, cfg: dict, password: str | None = None) -> dict:
    if FORBIDDEN_RE.match(iface):
        raise EngineError(f"Interface '{iface}' tidak boleh diubah dari aplikasi (dikelola sistem/VPN).")
    yaml_text = render_yaml(iface, cfg)
    dry = (not is_root()) or (not available())
    token = secrets.token_urlsafe(12)
    if dry:
        with _LOCK:
            _PENDING[token] = {"snapshot": {}, "expires": time.time() + ROLLBACK_SECONDS, "dry": True}
        return {"ok": True, "token": token, "dry": True, "preview": yaml_text,
                "note": "DRY-RUN — perangkat ini bukan mini PC target / bukan root. YAML hanya dirender."}
    dest = _backup()
    (NETPLAN_DIR / MANAGED_NAME).write_text(yaml_text)
    r = run_root(["netplan", "apply"], password=password, timeout=90)
    if r.returncode != 0:
        _restore(_read_snapshot())
        raise EngineError("netplan apply gagal — konfigurasi lama dikembalikan. " + (r.stderr or "")[:200])
    snap = _read_snapshot()
    t = threading.Timer(ROLLBACK_SECONDS, _auto_rollback, args=[token])
    t.daemon = True
    with _LOCK:
        _PENDING[token] = {"snapshot": snap, "expires": time.time() + ROLLBACK_SECONDS, "dry": False}
    t.start()
    return {"ok": True, "token": token, "dry": False, "backup": str(dest), "preview": yaml_text}


def _read_snapshot() -> dict:
    return {f.name: f.read_text() for f in NETPLAN_DIR.glob("*.yaml")}


def confirm(token: str, keep: bool) -> dict:
    with _LOCK:
        pend = _PENDING.pop(token, None)
    if not pend:
        return {"ok": False, "reverted": False, "note": "Token tidak dikenal / sudah berakhir (rollback otomatis sudah jalan)."}
    if keep:
        return {"ok": True, "reverted": False, "dry": pend["dry"]}
    if not pend["dry"]:
        _restore(pend["snapshot"])
    return {"ok": True, "reverted": True, "dry": pend["dry"]}

"""Konfigurasi unit: /etc/cctv-sppg/config.json (+ auth key owner)."""
from __future__ import annotations

import json
import os
import pathlib
from typing import Optional

from .common import is_root, run_root_input

CONFIG_PATH = pathlib.Path(os.environ.get("CCTV_SPPG_CONFIG", "/etc/cctv-sppg/config.json"))
OWNER_KEYFILE = pathlib.Path(os.environ.get("CCTV_SPPG_OWNER_KEY", "/root/.owner_tskey"))
LOGFILE = pathlib.Path(os.environ.get("CCTV_SPPG_LOG", "/var/log/cctv_sppg_console.log"))
INSTALL_LOG = pathlib.Path(os.environ.get("CCTV_SPPG_INSTALL_LOG", "/var/log/cctv_sppg_install.log"))

ALLOWED_INSTALL_HOSTS = ["vpn-cctv.bgn.go.id", "tailscale.com", "tailscale.io"]

VPN_SETUP_URL = "https://vpn-cctv.bgn.go.id/setup-linux"  # jalur resmi onboarding BGN (satu sumber)

DEFAULTS = {"site": "", "email": "", "host": "", "extra_install_hosts": []}


def load() -> dict:
    try:
        data = json.loads(CONFIG_PATH.read_text())
        cfg = {**DEFAULTS, **{k: v for k, v in data.items() if k in DEFAULTS}}
    except Exception:
        cfg = dict(DEFAULTS)
    if not cfg.get("host"):
        cfg["host"] = os.uname().nodename
    return cfg


def save(update: dict, password: Optional[str] = None) -> dict:
    """Simpan config. Tanpa root (app user biasa) → tulis via sudo -S tee
    (password dari UI, tidak disimpan/log)."""
    cfg = load()
    for k in ("site", "email"):
        if k in update and update[k] is not None:
            cfg[k] = str(update[k]).strip()
    if "site" in update and update["site"] and not update["site"].strip():
        raise ValueError("ID SPPG tidak boleh hanya spasi")
    text = json.dumps(cfg, indent=2, ensure_ascii=False)
    if is_root():
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(text)
        try:
            # 644: app (user biasa) harus bisa MEMBACA config utk UI;
            # menulis hanya via sudo. Jangan 600 root — UI jadi blank.
            os.chmod(CONFIG_PATH, 0o644)
        except OSError:
            pass
    else:
        script = (f"mkdir -p '{CONFIG_PATH.parent}' && "
                  f"tee '{CONFIG_PATH}' >/dev/null && chmod 644 '{CONFIG_PATH}'")
        run_root_input(["bash", "-c", script], password, payload=text + "\n")
    log("config disimpan")
    return cfg


def fresh() -> bool:
    """Belum onboarding = identitas (Site ID + email kepala) belum lengkap."""
    cfg = load()
    return not (cfg.get("site") and cfg.get("email"))


def owner_key_saved() -> bool:
    try:
        return OWNER_KEYFILE.exists() and OWNER_KEYFILE.stat().st_size > 0
    except OSError:
        return False


def log(msg: str) -> None:
    try:
        LOGFILE.parent.mkdir(parents=True, exist_ok=True)
        with open(LOGFILE, "a") as f:
            from datetime import datetime
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n")
    except OSError:
        pass


def install_host_allowed(url: str) -> bool:
    """URL instalasi resmi saja (anti pipe-to-bash sembarangan)."""
    from urllib.parse import urlparse
    try:
        p = urlparse(url)
    except Exception:
        return False
    if p.scheme != "https" or not p.hostname:
        return False
    hosts = set(ALLOWED_INSTALL_HOSTS) | set(load().get("extra_install_hosts", []))
    return p.hostname in hosts or p.hostname.endswith("." + "bgn.go.id")

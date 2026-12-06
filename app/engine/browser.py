"""Engine browser: deteksi WebKitGTK (UI app) + Chrome (situs kamera/dashboard), buka window khusus."""
from __future__ import annotations

import os
import pathlib
import re
import shutil
import subprocess

from .common import EngineError, is_root, run

URL_RE = re.compile(r"^https?://[A-Za-z0-9.\-_:]+(/[^\s\"']*)?$")
DEFAULT_HOSTS = [
    ("https://cctv-sipgn.bgn.go.id", "Dashboard SIPGN (BGN)", "Onboarding: VPN, agen, NVR, channel, label ruangan — SSO BGN"),
    ("http://192.168.1.108", "Web UI NVR", "Setting NVR lokal — kanal, rekaman, jaringan"),
    ("http://192.168.1.64", "Kamera — contoh", "Web UI kamera IP — set RTSP/ONVIF, kualitas stream"),
]


def _profile_dir() -> pathlib.Path:
    base = pathlib.Path("/var/lib/cctv-sppg/chrome-profile" if is_root()
                        else pathlib.Path.home() / ".cctv-sppg" / "chrome-profile")
    return base


def _webkit_version() -> str:
    for mod in ("webkit2gtk-4.1", "webkit2gtk-4.0"):
        r = run(["pkg-config", "--modversion", mod], timeout=5)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    return "terpasang" if shutil.which("python3") else "tidak terdeteksi"


def _chrome_bin() -> str | None:
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        p = shutil.which(name)
        if p:
            return p
    return None


def engines() -> dict:
    chrome = _chrome_bin()
    ver = "-"
    if chrome:
        r = run([chrome, "--version"], timeout=10)
        if r.stdout.strip():
            ver = r.stdout.strip().splitlines()[0]
    auto = False
    r = subprocess.run(["systemctl", "is-enabled", "unattended-upgrades"], capture_output=True, text=True, timeout=6)
    auto = r.stdout.strip() == "enabled"
    return {"webkit": _webkit_version(), "chrome": ver, "chrome_ok": bool(chrome), "auto_update": auto}


def hosts() -> list:
    return [{"url": u, "title": t, "desc": d} for u, t, d in DEFAULT_HOSTS]


def open_url(url: str) -> dict:
    url = (url or "").strip()
    if not URL_RE.match(url):
        raise EngineError("URL tidak valid — harus diawali http:// atau https://")
    chrome = _chrome_bin()
    if not chrome:
        raise EngineError("Google Chrome belum terpasang — dari terminal: "
                          "wget -qO- https://dl.google.com/linux/linux_signing_key.pub | gpg --dearmor > /usr/share/keyrings/google.gpg "
                          "lalu tambahkan repo apt dan: apt install google-chrome-stable")
    profile = _profile_dir()
    profile.mkdir(parents=True, exist_ok=True)
    subprocess.Popen(
        [chrome, f"--user-data-dir={profile}", "--new-window", "--start-maximized",
         "--no-first-run", "--no-default-browser-check", url],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    return {"ok": True, "bin": chrome, "profile": str(profile), "url": url}


def install_chrome(password: str | None = None) -> dict:
    """Instalasi Google Chrome dari repo resmi + aktifkan unattended-upgrades."""
    from .common import run_root, verify_sudo
    from . import config
    from .common import EngineError as E
    if not verify_sudo(password or ""):
        raise E("Verifikasi password sudo gagal.")
    if _chrome_bin():
        return {"ok": True, "out": "Chrome sudah terpasang: " + engines()["chrome"]}
    cmds = [
        ["bash", "-c", "wget -qO- https://dl.google.com/linux/linux_signing_key.pub | gpg --dearmor -o /usr/share/keyrings/google-chrome.gpg"],
        ["bash", "-c", "echo 'deb [arch=amd64 signed-by=/usr/share/keyrings/google-chrome.gpg] https://dl.google.com/linux/chrome/deb/ stable main' > /etc/apt/sources.list.d/google-chrome.list"],
        ["apt-get", "update"],
        ["apt-get", "install", "-y", "google-chrome-stable"],
        ["systemctl", "enable", "--now", "unattended-upgrades"],
    ]
    outs = []
    for c in cmds:
        r = run_root(c, password=password, timeout=600)
        outs.append(f"{c[0]}: {'ok' if r.returncode == 0 else 'gagal'}")
        if r.returncode != 0:
            raise E(f"Gagal pada langkah {' '.join(c[:3])} — " + (r.stderr or "")[:200])
    config.log("Chrome terpasang via app")
    return {"ok": True, "out": "Google Chrome terpasang + unattended-upgrades aktif. " + " · ".join(outs)}

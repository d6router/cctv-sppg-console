"""Buka terminal eksternal di sesi desktop user — jalur interaktif untuk installer BGN.

App GUI tidak punya TTY; installer setup-linux BGN membaca /dev/tty. Solusi:
buka terminal asli (gnome-terminal dkk.) yang langsung menjalankan preset.
Hanya preset whitelist yang boleh — tidak ada command arbitrer dari API.
"""
from __future__ import annotations

import os
import shutil
import subprocess

from .common import EngineError
from .config import VPN_SETUP_URL
PRESETS = {
    # sudo di dalam terminal interaktif → password diminta di TTY (bukan dari app)
    "ts-install": (
        f"sudo bash -c 'set -o pipefail; curl -fsSL \"{VPN_SETUP_URL}\" | bash "
        f"|| wget -qO- \"{VPN_SETUP_URL}\" | bash'"
    ),
}

CANDIDATES = [
    ["gnome-terminal", "--", "bash", "-c", "{CMD}; echo; echo '== Installer selesai. Shell terbuka — lanjutkan tailscale up bila perlu =='; exec bash"],
    ["x-terminal-emulator", "-e", "bash", "-c", "{CMD}; echo; exec bash"],
    ["konsole", "-e", "bash", "-c", "{CMD}; echo; exec bash"],
    ["xfce4-terminal", "-x", "bash", "-c", "{CMD}; echo; exec bash"],
    ["xterm", "-e", "bash", "-c", "{CMD}; echo; exec bash"],
]


def open_terminal(preset: str) -> dict:
    cmd = PRESETS.get(preset)
    if not cmd:
        raise EngineError("Preset terminal tidak dikenal.")
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        raise EngineError("Tidak ada sesi desktop terdeteksi — pakai tombol Salin perintah & buka Terminal manual.")
    for argv in CANDIDATES:
        if shutil.which(argv[0]):
            full = [argv[0]] + [a.replace("{CMD}", cmd) for a in argv[1:]]
            try:
                subprocess.Popen(full, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 start_new_session=True)
                return {"ok": True, "term": argv[0]}
            except Exception:
                continue
    raise EngineError("Aplikasi terminal tidak ditemukan (gnome-terminal/xterm/…) — pakai tombol Salin perintah.")

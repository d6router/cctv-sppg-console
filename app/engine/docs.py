"""Dokumen bundel: buku panduan, video tutorial, SK juknis, sosialisasi."""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys

from .common import EngineError

TITLES = {
    "buku-panduan.pdf": "Buku Panduan CCTV SPPG",
    "video-tutorial.mp4": "Video Tutorial — langkah demi langkah",
    "sk-juknis.pdf": "SK & Petunjuk Teknis (BGN)",
    "sosialisasi.pdf": "Materi Sosialisasi (BGN)",
}
ALLOWED_SUFFIX = {".pdf", ".mp4"}


def docs_dir() -> pathlib.Path:
    env = os.environ.get("CCTV_SPPG_DOCS")
    if env:
        return pathlib.Path(env)
    if getattr(sys, "frozen", False):
        return pathlib.Path(getattr(sys, "_MEIPASS", ".")) / "assets" / "docs"
    return pathlib.Path(__file__).resolve().parent.parent / "assets" / "docs"


def list_docs() -> list:
    d = docs_dir()
    out = []
    if not d.exists():
        return out
    for f in sorted(d.iterdir()):
        if f.suffix.lower() not in ALLOWED_SUFFIX:
            continue
        st = f.stat()
        out.append({
            "name": f.name,
            "title": TITLES.get(f.name, f.stem.replace("-", " ").title()),
            "kind": f.suffix.lower().lstrip("."),
            "size_mb": round(st.st_size / 2**20, 1),
        })
    return out


def _open_path(path: pathlib.Path) -> None:
    """Buka dokumen dengan aplikasi default di sesi desktop user.

    Kalau server jalan sebagai root (sudo), GUI aplikasi milik user desktop
    tidak ikut — dokumen dibuka sebagai SUDO_USER agar PDF/video muncul.
    """
    if os.geteuid() == 0:
        user = os.environ.get("SUDO_USER")
        display = os.environ.get("DISPLAY", ":0")
        if user:
            cmd = ["sudo", "-u", user, f"DISPLAY={display}",
                   "XDG_RUNTIME_DIR=/run/user/1000"]
            if os.environ.get("XAUTHORITY"):
                cmd.append(f"XAUTHORITY={os.environ['XAUTHORITY']}")
            subprocess.Popen(cmd + ["xdg-open", str(path)],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
            return
    subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def open_doc(name: str) -> dict:
    name = pathlib.Path(name).name  # anti path traversal
    f = docs_dir() / name
    if f.suffix.lower() not in ALLOWED_SUFFIX or not f.exists():
        raise EngineError("Dokumen tidak ditemukan dalam bundel.")
    _open_path(f)
    return {"ok": True, "name": name}

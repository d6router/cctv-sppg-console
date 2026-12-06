"""Launcher desktop: uvicorn di thread + jendela pywebview.

Mode:
- default            → jendela desktop (WebKitGTK via pywebview)
- --server           → headless (QA / debugging): hanya backend, akses via URL
"""
from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from .server import app

# Aplikasi berjalan sebagai root — sandbox Chromium QtWebEngine tidak bisa aktif di root.
# Harus di-set SEBELUM webview.start() menginisialisasi QtWebEngine.
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
# GPU virtual (VMware/VM) memicu segfault Chromium — render via CPU lebih andal
# untuk dashboard lokal. Bisa dioverride user dengan env sendiri.
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu --disable-gpu-compositing")


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def start_backend(port: int):
    import uvicorn
    cfg = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    uvicorn.Server(cfg).install_signal_handlers = lambda: None  # biar thread utama pegang sinyal
    t = threading.Thread(target=uvicorn.Server(cfg).run, daemon=True)
    t.start()
    return t


def wait_backend(url: str, deadline: float = 45.0) -> bool:
    # VM low-end + probe VPN yang menghabiskan timeout-nya bisa ~20s untuk
    # request pertama — 15s terlalu pendek (root cause "app tidak muncul")
    end = time.time() + deadline
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def open_in_browser(url: str):
    """GUI gagal → dashboard tetap TERLIHAT di browser default (jangan diam)."""
    try:
        subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"[INFO] dashboard dibuka di browser default: {url}", flush=True)
    except Exception as e:
        print(f"[INFO] buka manual di browser: {url} (xdg-open gagal: {e})", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="CCTV SPPG Console")
    ap.add_argument("--server", action="store_true", help="mode headless (tanpa jendela)")
    ap.add_argument("--port", type=int, default=0, help="port backend (default acak)")
    args = ap.parse_args()

    port = args.port or free_port()
    start_backend(port)
    ok = wait_backend(f"http://127.0.0.1:{port}/api/state")
    if not ok:
        print("[FAIL] backend tidak siap dalam 45 detik", file=sys.stderr, flush=True)
        print("[INFO] coba jalankan lagi:  /opt/cctv-sppg-console/cctv-sppg-console", file=sys.stderr, flush=True)
        return 1
    print("[OK] backend siap", flush=True)

    if args.server:
        print(f"[OK] backend berjalan: http://127.0.0.1:{port} (mode headless)", flush=True)
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return 0

    # Tanpa display (VPS/QA) — jangan sentuh Qt: qFatal plugin xcb mematikan
    # proses dan try/except tidak bisa menangkapnya. Langsung mode server.
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        print("[WARN] tidak ada display GUI (DISPLAY kosong) — fallback mode server.", flush=True)
        open_in_browser(f"http://127.0.0.1:{port}")
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return 0

    try:
        import webview  # pywebview
        webview.create_window(
            "CCTV SPPG Console",
            f"http://127.0.0.1:{port}/",
            width=1280, height=800, min_size=(1080, 700),
        )
        webview.start()  # backend GTK/Qt dipilih di sini — bisa gagal walau import webview sukses
        return 0  # jendela ditutup normal
    except Exception as e:
        # gi/qtpy hilang dsb — JANGAN exit: backend tetap hidup sebagai fallback browser
        print(f"[WARN] jendela GUI tidak tersedia ({e.__class__.__name__}: {e}) — fallback mode server.", flush=True)
        print("[INFO] Untuk jendela desktop di mini PC:", flush=True)
        print("       sudo apt install python3-gi python3-gi-cairo gir1.2-webkit2-4.1", flush=True)
        open_in_browser(f"http://127.0.0.1:{port}")
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return 0


if __name__ == "__main__":
    sys.exit(main())

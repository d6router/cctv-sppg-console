"""Maintenance & P3K — port fungsi dari cctv_sppg_menu.sh v1.9.2.

Semua aksi: wajib password sudo + whitelist + konfirmasi bertingkat.
ts_full (uninstall Tailscale total) WAJIB confirm == "HAPUS".
"""
from __future__ import annotations

import shlex
import shutil

from . import config
from .common import EngineError, is_root, run, run_root

VPN_SETUP_URL = config.VPN_SETUP_URL  # alias — satu sumber di config.py


def _run_logged(inner: str, password: str | None, timeout: int) -> subprocess.CompletedProcess:
    """Jalankan installer berhak root + catat seluruh output ke INSTALL_LOG (644)
    supaya UI bisa menampilkan progres live (modal Progres membaca file ini)."""
    log = str(config.INSTALL_LOG)
    outer = (
        f": > '{log}'; set -o pipefail; {inner} 2>&1 | tee -a '{log}'; "
        f"rc=${{PIPESTATUS[0]}}; chmod 644 '{log}' 2>/dev/null; exit $rc"
    )
    return run_root(["bash", "-c", outer], timeout=timeout)


def ts_install(password: str | None) -> dict:
    """Install Tailscale via setup-linux BGN — jalur resmi, TANPA input URL dari user
    (pemisahan alur sesuai menu.sh: Tailscale hardcoded, ONVIF-Agent yang pakai input).

    Installer BGN kadang membaca /dev/tty (prompt interaktif) → dijalankan di dalam
    PTY semu (script -qec) agar /dev/tty tersedia. Bila installer tetap menuntut
    interaksi manusia, error memuat perintah manual untuk terminal user."""
    _need_sudo(password)
    if shutil.which("tailscale") and run(["systemctl", "is-active", "tailscaled"]).returncode == 0:
        raise EngineError("Tailscale sudah terinstall & berjalan — pakai Reset VPN bila perlu logout.")
    inner = f"set -o pipefail; curl -fsSL '{VPN_SETUP_URL}' | bash || wget -qO- '{VPN_SETUP_URL}' | bash"
    # PTY semu (script -qec) + log live ke INSTALL_LOG
    r = _run_logged(f"script -qec \"{inner}\" /dev/null", password, timeout=180)
    out = (r.stdout or "").strip().splitlines()
    if not shutil.which("tailscale"):
        raise EngineError(
            "Installer BGN butuh terminal interaktif (prompt yang tak bisa dijawab dari aplikasi).\n"
            "Jalankan manual di Terminal (ketik password sudo di sana), lalu klik Verifikasi ulang di Dashboard:\n"
            f"  sudo bash -c 'set -o pipefail; curl -fsSL {VPN_SETUP_URL} | bash'")
    return {"out": f"Tailscale terinstall ({(out[-1][:120] if out else 'setup-linux BGN selesai')}). "
                   f"Enrollment: jalankan perintah 'tailscale up' dari dashboard BGN."}

OWNER_SOCK = "/run/tailscaled-owner.sock"


def _need_sudo(password: str | None) -> None:
    from .common import verify_sudo, sudo_stamp
    if not verify_sudo(password or ""):
        raise EngineError("Verifikasi password sudo gagal.")
    # Aktifkan stamp sudo untuk proses app → run_root tanpa password ikut jalan.
    if not is_root() and not sudo_stamp(password or ""):
        raise EngineError("Verifikasi password sudo gagal.")


def agent_uninstall(password: str | None = None) -> dict:
    _need_sudo(password)
    steps = []
    run_root(["systemctl", "stop", "onvif-agent"], timeout=20)
    run_root(["systemctl", "disable", "onvif-agent"], timeout=20)
    for f in ("/etc/systemd/system/onvif-agent.service", "/lib/systemd/system/onvif-agent.service",
              "/usr/lib/systemd/system/onvif-agent.service", "/usr/local/bin/onvif-agent"):
        r = run_root(["rm", "-f", f], timeout=10)
        steps.append(f)
    run_root(["systemctl", "daemon-reload"], timeout=20)
    c = run(["systemctl", "is-active", "onvif-agent"])
    config.log("MAINT onvif-agent di-uninstall")
    return {"ok": True, "out": f"Agen dihapus bersih. Status kini: {(c.stdout or '').strip() or 'inactive'}"}


def vpn_reset(password: str | None = None) -> dict:
    _need_sudo(password)
    r = run_root(["tailscale", "logout"], timeout=30)
    if r.returncode != 0:
        raise EngineError("tailscale logout gagal — " + (r.stderr or "")[:200])
    config.log("MAINT VPN BGN logout")
    return {"ok": True, "out": "Tailscale logout — perangkat keluar dari tailnet BGN dan Owner."}


def owner_reset(password: str | None = None) -> dict:
    _need_sudo(password)
    r = run_root(["tailscale", f"--socket={OWNER_SOCK}", "logout"], timeout=30)
    if r.returncode != 0:
        raise EngineError("Logout daemon owner gagal (daemon tidak jalan?). " + (r.stderr or "")[:200])
    config.log("MAINT remote owner logout")
    return {"ok": True, "out": "Daemon owner logout — jalankan setup remote owner untuk aktifkan lagi."}


def ts_full(password: str | None = None, confirm: str = "") -> dict:
    if (confirm or "").strip() != "HAPUS":
        raise EngineError("Konfirmasi wajib: ketik HAPUS untuk uninstall Tailscale total.")
    _need_sudo(password)
    out = []
    r = run_root(["tailscale", "logout"], timeout=30)
    out.append("logout tailnet: " + ("ok" if r.returncode == 0 else "dilewati"))
    run_root(["systemctl", "disable", "--now", "tailscaled"], timeout=20)
    run_root(["systemctl", "disable", "--now", "tailscaled-owner"], timeout=20)
    run_root(["dpkg", "--configure", "-a"], timeout=60)
    rp = run_root(["apt-get", "purge", "-y", "tailscale"], timeout=180)
    out.append("purge paket: " + ("ok" if rp.returncode == 0 else "gagal (cek manual apt-get purge tailscale)"))
    run_root(["apt-get", "autoremove", "-y"], timeout=180)
    run_root(["rm", "-f", "/etc/apt/sources.list.d/tailscale.list",
              "/usr/share/keyrings/tailscale-archive-keyring.gpg",
              "/usr/local/bin/tailscale", "/usr/local/bin/tailscaled"], timeout=10)
    if run(["which", "snap"]).returncode == 0:
        if run(["snap", "list", "tailscale"]).returncode == 0:
            run_root(["snap", "remove", "tailscale"], timeout=120)
            run_root(["rm", "-rf", "/var/snap/tailscale"], timeout=10)
            out.append("snap tailscale: dihapus")
    run_root(["rm", "-rf", "/var/lib/tailscale", "/var/lib/tailscale-owner"], timeout=10)
    run_root(["rm", "-f", "/etc/systemd/system/tailscaled-owner.service"], timeout=10)
    run_root(["systemctl", "daemon-reload"], timeout=20)
    from .config import OWNER_KEYFILE
    run_root(["rm", "-f", str(OWNER_KEYFILE)], timeout=10)
    c = run(["which", "tailscale"])
    final = "Binari masih ada: " + c.stdout if c.returncode == 0 else "Tailscale DIHAPUS TOTAL (binari, service, state, repo, key, snap)"
    config.log("MAINT uninstall tailscale FULL")
    return {"ok": True, "out": final + " | " + " · ".join(out)}


def agent_install(url: str, password: str | None = None) -> dict:
    """Install agen via script resmi BGN — hanya URL https allowlist (anti pipe-to-bash arbitrer)."""
    url = (url or "").strip()
    if not config.install_host_allowed(url):
        raise EngineError("URL bukan dari saluran resmi (allowlist: vpn-cctv.bgn.go.id / tailscale.com).")
    _need_sudo(password)
    r = _run_logged(f"curl -fsSL {shlex.quote(url)} | bash", password, timeout=600)
    if r.returncode != 0:
        raise EngineError("Install script gagal — " + (r.stderr or r.stdout or "")[-300:])
    c = run(["systemctl", "is-active", "onvif-agent"], timeout=8)
    state = (c.stdout or "").strip()
    config.log(f"INSTALL agen via {url} → state {state}")
    return {"ok": True, "state": state, "out": (r.stdout or "")[-500:]}

"""Helper bersama: eksekusi perintah, root/sudo, validasi."""
from __future__ import annotations

import os
import shlex
import subprocess
from typing import Optional


class EngineError(Exception):
    """Error yang aman ditampilkan ke pengguna (pesan Indonesia, tanpa detail internal)."""


def is_root() -> bool:
    try:
        return os.geteuid() == 0
    except AttributeError:  # platform non-POSIX
        return False


def run(cmd: list, timeout: int = 15) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        # binary tidak terpasang — kembalikan tanda, jangan crash
        return subprocess.CompletedProcess(cmd, returncode=127, stdout="", stderr=f"{cmd[0]}: tidak ditemukan")


def run_root(cmd: list, password: Optional[str] = None, timeout: int = 15) -> subprocess.CompletedProcess:
    """Jalankan perintah berhak root. Jika app sudah root → langsung.
    Jika bukan root → sudo -S dengan password dari stdin (tidak pernah disimpan/log).
    Password boleh kosong bila sudo stamp masih aktif (sudo -v per proses app)."""
    if is_root():
        return run(cmd, timeout)
    stdin = (password + "\n") if password else "\n"
    r = subprocess.run(["sudo", "-S", "-p", ""] + cmd, input=stdin, capture_output=True,
                       text=True, timeout=timeout)
    if r.returncode != 0:
        err = (r.stderr or "").strip()
        if "password is incorrect" in err.lower() or "1 incorrect password" in err.lower():
            raise EngineError("Password sudo salah.")
        if not password and ("no password was provided" in err.lower() or "a password is required" in err.lower()
                             or "3 incorrect password" in err.lower()):
            raise EngineError("Aksi ini butuh verifikasi password sudo.")
        raise EngineError(err[:300] or f"Perintah gagal: {shlex.join(cmd[:3])}…")
    return r


def sudo_stamp(password: Optional[str]) -> bool:
    """Aktifkan sudo stamp untuk proses app (tanpa TTY → stamp per-parent).
    Setelah sukses, run_root tanpa password tetap jalan selama stamp hidup (~15 menit)."""
    if not password:
        return False
    r = subprocess.run(["sudo", "-S", "-v"], input=password + "\n", capture_output=True,
                       text=True, timeout=10)
    return r.returncode == 0


def run_root_input(cmd: list, password: Optional[str], payload: Optional[str] = None,
                   timeout: int = 15) -> subprocess.CompletedProcess:
    """run_root dengan isi stdin tambahan (payload dikirim SETELAH password —
    dipakai mis. 'sudo -S tee file' untuk menulis file berhak root)."""
    if is_root():
        r = subprocess.run(cmd, input=(payload or "") if payload is not None else None,
                           capture_output=True, text=True, timeout=timeout)
        if r.returncode != 0:
            raise EngineError((r.stderr or "").strip()[:300] or f"Perintah gagal: {shlex.join(cmd[:3])}…")
        return r
    if not password:
        raise EngineError("Aksi ini butuh verifikasi password sudo.")
    full = ["sudo", "-S", "-p", ""] + cmd
    stdin = password + "\n" + (payload or "")
    r = subprocess.run(full, input=stdin, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        err = (r.stderr or "").strip()
        if "password is incorrect" in err.lower() or "1 incorrect password" in err.lower():
            raise EngineError("Password sudo salah.")
        raise EngineError(err[:300] or f"Perintah gagal: {shlex.join(cmd[:3])}…")
    return r


def verify_sudo(password: str) -> bool:
    """Validasi password sudo. Saat app berjalan sebagai root, dialog tetap
    dijalankan sebagai konfirmasi kesadaran (password wajib diisi) — PAM
    tidak bisa memvalidasi password root tanpa mode user."""
    if not password or len(password) < 1:
        return False
    if is_root():
        return True
    r = subprocess.run(["sudo", "-k", "-S", "-v"], input=password + "\n", capture_output=True, text=True, timeout=10)
    return r.returncode == 0


def bin_missing(name: str, pkg: str = "") -> EngineError:
    return EngineError(f"'{name}' tidak ditemukan di sistem ini — install dulu: apt install {pkg or name}")

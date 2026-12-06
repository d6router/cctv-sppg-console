"""Journal streaming (journalctl) dengan whitelist unit."""
from __future__ import annotations

import shutil
import subprocess

from .common import EngineError
from .services import allowed_units

FOLLOW_TIMEOUT = 2.0


def _check_unit(unit: str) -> str:
    unit = (unit or "").strip()
    if unit not in allowed_units():
        raise EngineError(f"Unit '{unit}' tidak ada dalam daftar yang boleh dibaca.")
    return unit


def lines(unit: str, n: int = 50) -> list[str]:
    unit = _check_unit(unit)
    n = max(1, min(int(n), 500))
    r = subprocess.run(["journalctl", "-u", unit, "-n", str(n), "--no-pager", "-o", "short"],
                       capture_output=True, text=True, timeout=10)
    return (r.stdout or "").strip().splitlines()


def follow(unit: str, n_back: int = 20):
    """Generator baris log live (dipakai endpoint SSE)."""
    unit = _check_unit(unit)
    if not shutil.which("journalctl"):
        yield "journalctl tidak ditemukan di sistem ini."
        return
    # unit tanpa entri: journalctl -f ber-buffer (piped) sehingga
    # "-- No entries --" tak pernah ter-flush — beri umpan balik sendiri.
    first = lines(unit, 1)
    if not first or "No entries" in first[0]:
        yield f"(belum ada entri log untuk unit {unit})"
    # piped stdout journalctl = block-buffered: baris baru muncul telat.
    # stdbuf -oL memaksa line-buffered agar SSE benar-benar live.
    cmd = ["journalctl", "-u", unit, "-f", "--no-pager", "-o", "short", "-n", str(n_back)]
    if shutil.which("stdbuf"):
        cmd = ["stdbuf", "-oL"] + cmd
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
    )
    try:
        for line in proc.stdout:  # type: ignore[union-attr]
            yield line.rstrip("\n")
    finally:
        proc.terminate()

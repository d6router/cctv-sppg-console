"""Status ONVIF-Agent (service CCTV SIPGN)."""
from __future__ import annotations

import subprocess

from .common import run

UNIT = "onvif-agent"


def status() -> dict:
    r = run(["systemctl", "is-active", UNIT])
    state = (r.stdout or "").strip() or "not-found"
    if state == "active":
        state = "running"
    elif state in ("inactive", "failed", "activating"):
        state = "stopped" if state == "inactive" else state
    else:
        state = "not_installed" if "not-found" in (r.stdout + r.stderr) else "stopped"

    since = "-"
    rv = run(["systemctl", "show", UNIT, "-p", "ExecMainStartTimestamp", "--value"])
    if rv.stdout.strip():
        since = rv.stdout.strip()

    ver = "-"
    rb = run(["onvif-agent", "--version"], timeout=4)
    if rb.returncode == 0 and rb.stdout.strip():
        ver = rb.stdout.strip().splitlines()[0]

    last_log = ""
    rl = run(["journalctl", "-u", UNIT, "-n", "1", "--no-pager", "-o", "short"], timeout=5)
    if rl.returncode == 0 and rl.stdout.strip():
        last_log = rl.stdout.strip().splitlines()[-1]

    return {"state": state, "since": since, "version": ver, "last_log": last_log}

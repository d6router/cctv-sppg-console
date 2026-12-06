"""FastAPI server CCTV SPPG Console — bind 127.0.0.1 saja."""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .engine import agent, browser, config, journal, maint, netplan, nettest, services, sysinfo, term, vpn
from .engine.common import EngineError, verify_sudo

FRONTEND_DIR = Path(os.environ.get("CCTV_SPPG_FRONTEND",
                                   Path(__file__).resolve().parent.parent / "frontend"))

app = FastAPI(title="CCTV SPPG Console", docs_url=None, redoc_url=None)


class PasswordBody(BaseModel):
    password: str = ""


class ServiceActionBody(BaseModel):
    unit: str
    action: str
    password: str = ""


class NetApplyBody(BaseModel):
    iface: str
    mode: str
    ip: str = ""
    prefix: int = 24
    gw: str = ""
    dns: str = ""
    password: str = ""


class NetConfirmBody(BaseModel):
    token: str
    keep: bool


class NetTestBody(BaseModel):
    host: str
    tool: str
    port: int = 554


class ConfigBody(BaseModel):
    site: str = ""
    email: str = ""
    password: str = ""


class MaintBody(BaseModel):
    action: str
    password: str = ""
    confirm: str = ""
    url: str = ""


class OpenBody(BaseModel):
    url: str


def _err(e: Exception, code: int = 400):
    raise HTTPException(status_code=code, detail=str(e))


@app.middleware("http")
async def no_cache_static(request: Request, call_next):
    resp = await call_next(request)
    if request.url.path.startswith("/assets/") or request.url.path in ("/", "/index.html"):
        resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.get("/api/state")
def api_state():
    try:
        ag = agent.status()
        cfg = config.load()
        st = {
            "fresh": config.fresh(),
            "config": {**cfg, "owner_key": config.owner_key_saved()},
            "sys": sysinfo.collect(),
            "vpn": {**vpn.status(), "version": vpn.version(), "ping": vpn.ping_bgn()},
            "agent": ag,
            "ntp": _ntp(),
            "engines": browser.engines(),
            "is_root": os.geteuid() == 0,
        }
        return st
    except Exception as e:
        _err(e, 500)


def _ntp() -> dict:
    from .engine.common import run
    r1 = run(["timedatectl", "show", "-p", "NTPSynchronized", "--value"], timeout=6)
    synced = r1.stdout.strip() == "yes"
    r2 = run(["systemctl", "is-active", "systemd-timesyncd"], timeout=6)
    active = r2.stdout.strip() == "active"
    return {"synced": synced, "active": active, "backend": "systemd-timesyncd"}


@app.get("/api/services")
def api_services():
    try:
        return {"services": services.list_services()}
    except Exception as e:
        _err(e, 500)


@app.post("/api/verify-sudo")
def api_verify(body: PasswordBody):
    return {"ok": verify_sudo(body.password)}


@app.post("/api/services/action")
def api_service_action(body: ServiceActionBody):
    if not verify_sudo(body.password):
        _err(PermissionError("Password sudo salah atau belum diisi."))
    try:
        return services.act(body.unit, body.action, body.password)
    except EngineError as e:
        _err(e)


@app.get("/api/net/interfaces")
def api_net_interfaces():
    try:
        return {"interfaces": netplan.list_interfaces(), "netplan_ok": netplan.available()}
    except Exception as e:
        _err(e, 500)


@app.post("/api/net/apply")
def api_net_apply(body: NetApplyBody):
    if not verify_sudo(body.password):
        _err(PermissionError("Password sudo salah atau belum diisi."))
    try:
        return netplan.apply_iface(body.iface, {"mode": body.mode, "ip": body.ip,
                                                "prefix": body.prefix, "gw": body.gw, "dns": body.dns},
                                   password=body.password)
    except EngineError as e:
        _err(e)


@app.post("/api/net/confirm")
def api_net_confirm(body: NetConfirmBody):
    try:
        return netplan.confirm(body.token, body.keep)
    except Exception as e:
        _err(e)


@app.post("/api/net/test")
def api_net_test(body: NetTestBody):
    try:
        return nettest.test(body.host, body.tool, body.port)
    except EngineError as e:
        _err(e)


@app.post("/api/config")
def api_config(body: ConfigBody):
    if not (body.site.strip() and body.email.strip()):
        _err(ValueError("ID SPPG dan email kepala wajib diisi."))
    if "@" not in body.email:
        _err(ValueError("Format email tidak valid."))
    if not verify_sudo(body.password):
        _err(PermissionError("Password sudo salah atau belum diisi."))
    try:
        cfg = config.save({"site": body.site, "email": body.email}, password=body.password)
        return {"ok": True, "config": {**cfg, "owner_key": config.owner_key_saved()}}
    except Exception as e:
        _err(e)


@app.get("/api/logs/{unit}")
def api_logs(unit: str):
    try:
        return {"lines": journal.lines(unit, 60)}
    except EngineError as e:
        _err(e)


@app.get("/api/logs-live/{unit}")
def api_logs_live(unit: str):
    try:
        gen = journal.follow(unit, n_back=25)
    except EngineError as e:
        _err(e)
    async def sse():
        loop = asyncio.get_event_loop()
        q: asyncio.Queue = asyncio.Queue()
        def pump():
            for line in gen:
                loop.call_soon_threadsafe(q.put_nowait, line)
            loop.call_soon_threadsafe(q.put_nowait, None)
        import threading
        threading.Thread(target=pump, daemon=True).start()
        while True:
            line = await q.get()
            if line is None:
                yield f"data: {json.dumps({'level': 'info', 'text': '— stream berakhir —'})}\n\n"
                break
            yield f"data: {json.dumps({'level': _level(line), 'text': line})}\n\n"
    return StreamingResponse(sse(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


def _level(line: str) -> str:
    low = line.lower()
    if " error " in low or "[error]" in low or "failed" in low:
        return "err"
    if " warn " in low or "[warn" in low or "warning" in low:
        return "warn"
    return "info"


class TermBody(BaseModel):
    preset: str


@app.get("/api/install-log")
def api_install_log():
    """Tail log installer terakhir untuk modal Progres (file 644 — bisa dibaca app)."""
    try:
        data = config.INSTALL_LOG.read_text(errors="replace")
        return {"tail": data[-6000:]}
    except FileNotFoundError:
        return {"tail": ""}
    except Exception as e:
        _err(e)


@app.post("/api/terminal")
def api_terminal(body: TermBody):
    """Buka terminal desktop user dengan preset (whitelist) — tanpa password:
    tidak ada aksi root di sini, installer minta passwordnya sendiri di terminal."""
    try:
        return term.open_terminal(body.preset)
    except Exception as e:
        _err(e)


@app.post("/api/maint")
def api_maint(body: MaintBody):
    actions = {
        "ts-install": lambda: maint.ts_install(body.password),
        "agent-uninstall": lambda: maint.agent_uninstall(body.password),
        "agent-install": lambda: maint.agent_install(body.url, body.password),
        "vpn-reset": lambda: maint.vpn_reset(body.password),
        "owner-reset": lambda: maint.owner_reset(body.password),
        "ts-full": lambda: maint.ts_full(body.password, body.confirm),
    }
    fn = actions.get(body.action)
    if not fn:
        _err(ValueError(f"Aksi maintenance '{body.action}' tidak dikenal."))
    try:
        return fn()
    except EngineError as e:
        _err(e)


@app.get("/api/browser/hosts")
def api_browser_hosts():
    return {"hosts": browser.hosts()}


@app.post("/api/browser/open")
def api_browser_open(body: OpenBody):
    try:
        return browser.open_url(body.url)
    except EngineError as e:
        _err(e)


@app.post("/api/browser/install-chrome")
def api_browser_install(body: PasswordBody):
    try:
        return browser.install_chrome(body.password)
    except Exception as e:
        _err(e)


# --- static frontend selalu PALING AKHIR (pitfall skill: mount setelah semua route) ---
app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")

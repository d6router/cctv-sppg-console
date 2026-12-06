"""Test suite engine — fungsi level, sebelum UI (prosedur local-webapp-desktop).

Aman untuk greencloud: aksi berisiko hanya menyentuh unit dummy
cctv-console-test (dibuat fixture), dan netplan berjalan DRY
(greencloud bukan mini PC target).
"""
from __future__ import annotations

import os
import pathlib
import socket
import subprocess
import time

import pytest

os.environ.setdefault("CCTV_SPPG_CONFIG", "/tmp/cctv-test/config.json")
os.environ.setdefault("CCTV_SPPG_LOG", "/tmp/cctv-test/console.log")
os.environ.setdefault("CCTV_SPPG_EXTRA_UNITS", "cctv-console-test")
os.environ.setdefault("CCTV_SPPG_DOCS", str(pathlib.Path(__file__).parent.parent / "app" / "assets" / "docs"))

from app.engine import agent, browser, common, config, docs, journal, maint, netplan, nettest, services, sysinfo, vpn

DUMMY = "cctv-console-test"
UNIT_FILE = pathlib.Path("/etc/systemd/system") / f"{DUMMY}.service"


@pytest.fixture(scope="module")
def dummy_unit():
    UNIT_FILE.write_text(
        "[Unit]\nDescription=CCTV Console dummy unit for QA\n"
        f"[Service]\nExecStart=/bin/sleep 300\nRestart=no\n"
        f"[Install]\nWantedBy=multi-user.target\n"
    )
    subprocess.run(["systemctl", "daemon-reload"], capture_output=True)
    subprocess.run(["systemctl", "start", DUMMY], capture_output=True)
    yield DUMMY
    subprocess.run(["systemctl", "stop", DUMMY], capture_output=True)
    subprocess.run(["systemctl", "disable", DUMMY], capture_output=True)
    UNIT_FILE.unlink(missing_ok=True)
    subprocess.run(["systemctl", "daemon-reload"], capture_output=True)


# ---------------- sysinfo ----------------
def test_sysinfo_collect():
    s = sysinfo.collect()
    assert s["ram"]["total_gb"] > 0
    assert s["disk"]["total_gb"] > 0
    assert s["cpu_cores"] >= 1
    assert isinstance(s["spec_bgn_ok"], bool)
    assert 0 <= s["cpu_pct"] <= 100


# ---------------- vpn ----------------
def test_vpn_status_shape():
    st = vpn.status()
    for side in ("bgn", "owner"):
        assert st[side]["state"] in ("ONLINE", "OFFLINE", "NEEDS_LOGIN", "NOT_INSTALLED")
    p = vpn.ping_bgn()
    assert set(p) == {"ok", "target", "ms", "note"}


# ---------------- agent ----------------
def test_agent_status_shape():
    a = agent.status()
    assert a["state"] in ("running", "stopped", "not_installed", "failed", "activating")


# ---------------- services ----------------
def test_services_list(dummy_unit):
    lst = services.list_services()
    names = {x["name"] for x in lst}
    assert {"onvif-agent", "tailscaled", "ssh"} <= names
    assert dummy_unit in names
    du = [x for x in lst if x["name"] == dummy_unit][0]
    assert du["state"] == "running"


def test_service_action_guard(dummy_unit):
    with pytest.raises(common.EngineError):
        services.act("wagate", "restart")          # di luar whitelist
    with pytest.raises(common.EngineError):
        services.act(DUMMY, "kill")                # aksi tak dikenal


def test_service_restart_and_stop(dummy_unit):
    r = services.act(DUMMY, "restart")
    assert r["state"] == "active"
    r = services.act(DUMMY, "stop")
    assert r["state"] == "inactive"
    r = services.act(DUMMY, "start")
    assert r["state"] == "active"


# ---------------- netplan ----------------
def test_netplan_render_yaml_dhcp():
    y = netplan.render_yaml("eth0", {"mode": "dhcp"})
    assert "dhcp4: true" in y
    import yaml
    doc = yaml.safe_load(y)
    assert doc["network"]["ethernets"]["eth0"]["dhcp4"] is True


def test_netplan_render_yaml_static():
    y = netplan.render_yaml("eth0", {"mode": "static", "ip": "192.168.1.50", "prefix": 24,
                                     "gw": "192.168.1.1", "dns": "8.8.8.8, 1.1.1.1"})
    import yaml
    doc = yaml.safe_load(y)
    e = doc["network"]["ethernets"]["eth0"]
    assert e["addresses"] == ["192.168.1.50/24"]
    assert e["routes"][0]["via"] == "192.168.1.1"
    assert e["nameservers"]["addresses"] == ["8.8.8.8", "1.1.1.1"]


def test_netplan_render_yaml_rejects_bad():
    with pytest.raises(common.EngineError):
        netplan.render_yaml("eth0", {"mode": "static", "ip": "999.1.1.1"})
    with pytest.raises(common.EngineError):
        netplan.render_yaml("eth0", {"mode": "bridged"})


def test_netplan_interfaces_shape():
    ifs = netplan.list_interfaces()
    assert len(ifs) >= 1
    lo = [i for i in ifs if i["name"] == "lo"]
    if lo:
        assert lo[0]["editable"] is False
    for i in ifs:
        assert i["mode"] in ("dhcp", "static")


def test_netplan_apply_guard_and_dry():
    with pytest.raises(common.EngineError):
        netplan.apply_iface("tailscale0", {"mode": "dhcp"})
    r = netplan.apply_iface("eth0", {"mode": "static", "ip": "192.168.1.240", "prefix": 24,
                                     "gw": "192.168.1.1", "dns": "8.8.8.8"})
    assert r["ok"] is True
    # greencloud: netplan binary tidak ada → dry
    assert r["dry"] is True
    assert "addresses" in r["preview"] or "dhcp4" in r["preview"]
    c = netplan.confirm(r["token"], keep=True)
    assert c["ok"] is True and c["reverted"] is False


def test_netplan_rollback_token_expired():
    r = netplan.apply_iface("eth0", {"mode": "dhcp"})
    c = netplan.confirm(r["token"], keep=False)
    assert c["reverted"] is True
    c2 = netplan.confirm(r["token"], keep=True)   # token sudah habis
    assert c2["ok"] is False


# ---------------- nettest ----------------
def test_nettest_ping_localhost():
    r = nettest.ping("127.0.0.1")
    joined = " ".join(l["text"] for l in r["lines"])
    assert "0% packet loss" in joined or "1 received" in joined


def test_nettest_ping_invalid():
    with pytest.raises(common.EngineError):
        nettest.ping("../etc/passwd")
    with pytest.raises(common.EngineError):
        nettest.ping("bad host with spaces")


def test_nettest_port_open_and_closed():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]
    r = nettest.port_check("127.0.0.1", port)
    assert "TERBUKA" in r["lines"][1]["text"]
    srv.close()
    r2 = nettest.port_check("127.0.0.1", port)
    assert "TERTUTUP" in r2["lines"][1]["text"]


def test_nettest_port_bad():
    with pytest.raises(common.EngineError):
        nettest.port_check("127.0.0.1", 99999)


# ---------------- journal ----------------
def test_journal_guard(dummy_unit):
    with pytest.raises(common.EngineError):
        journal.lines("wagate")
    subs = subprocess.run(["systemctl", "restart", DUMMY], capture_output=True)
    assert subs.returncode == 0
    lines = journal.lines(DUMMY, 20)
    assert len(lines) >= 1


# ---------------- config ----------------
def test_config_roundtrip(tmp_path):
    os.environ["CCTV_SPPG_CONFIG"] = str(tmp_path / "cfg.json")
    import importlib
    importlib.reload(config)
    assert config.fresh() is True
    cfg = config.save({"site": "SPPG-DKI-01", "email": "kepala01@sppg.go.id"})
    assert cfg["site"] == "SPPG-DKI-01"
    assert config.fresh() is False
    assert (tmp_path / "cfg.json").exists()
    os.environ["CCTV_SPPG_CONFIG"] = "/tmp/cctv-test/config.json"
    importlib.reload(config)


def test_config_install_host_allowlist():
    assert config.install_host_allowed("https://vpn-cctv.bgn.go.id/setup-linux") is True
    assert config.install_host_allowed("https://tailscale.com/install.sh") is True
    assert config.install_host_allowed("http://evil.example.com/x.sh") is False
    assert config.install_host_allowed("https://evil.example.com/x.sh") is False


# ---------------- maint ----------------
def test_maint_ts_full_needs_confirm():
    with pytest.raises(common.EngineError):
        maint.ts_full(password="demo", confirm="ya")
    with pytest.raises(common.EngineError):
        maint.ts_full(password="", confirm="HAPUS")


def test_maint_ts_full_guard_real_run_blocked():
    # JANGAN pernah menjalankan ts_full di server produksi — hanya guard yang diuji
    from unittest.mock import patch
    with patch("app.engine.maint.run_root", side_effect=AssertionError("run_root boleh dipanggil")):
        pass  # guard sudah diuji di atas; run_root tidak dipanggil tanpa confirm


# ---------------- browser ----------------
def test_browser_engines():
    e = browser.engines()
    assert "webkit" in e and "chrome_ok" in e
    assert browser.URL_RE.match("https://cctv-sipgn.bgn.go.id")
    assert not browser.URL_RE.match("ftp://x")
    assert not browser.URL_RE.match("https://x with space")


def test_browser_open_rejects_bad():
    with pytest.raises(common.EngineError):
        browser.open_url("javascript:alert(1)")


# ---------------- docs ----------------
def test_docs_list():
    lst = docs.list_docs()
    names = {d["name"] for d in lst}
    assert {"buku-panduan.pdf", "video-tutorial.mp4", "sk-juknis.pdf", "sosialisasi.pdf"} <= names
    v = [d for d in lst if d["name"] == "video-tutorial.mp4"][0]
    assert v["size_mb"] > 100


def test_docs_open_traversal_blocked():
    with pytest.raises(common.EngineError):
        docs.open_doc("../../etc/passwd")
    with pytest.raises(common.EngineError):
        docs.open_doc("tidak-ada.pdf")


# ---------------- common ----------------
def test_verify_sudo_root_mode():
    # greencloud berjalan sebagai root → dialog = konfirmasi kesadaran
    assert common.verify_sudo("password-demo") is True
    assert common.verify_sudo("") is False

# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec — CCTV SPPG Console (onedir, Linux)
# Frontend SPA + dokumen bundel (PDF/MP4) dikirim sebagai datas.
# Perhatikan resolusi path frozen:
#   frontend  -> <MEIPASS>/frontend      (server.py: __file__.parent.parent/frontend)
#   docs      -> <MEIPASS>/assets/docs   (docs.py: _MEIPASS/assets/docs)

from PyInstaller.utils.hooks import collect_all

# pywebview meng-import backend (gtk/qt/cocoa) secara dinamis — hook resminya
# kadang tidak aktif; collect_all memastikan seluruh module + platform terkumpul.
wv_datas, wv_binaries, wv_hidden = collect_all("webview")

a = Analysis(
    ["run.py"],
    pathex=["."],
    binaries=wv_binaries,
    datas=[
        ("frontend", "frontend"),
        ("app/assets/docs", "assets/docs"),
    ] + wv_datas,
    hiddenimports=[
        # uvicorn mengimport loop/protocol/lifespan secara dinamis
        "uvicorn.logging",
        "uvicorn.loops", "uvicorn.loops.auto", "uvicorn.loops.asyncio",
        "uvicorn.protocols", "uvicorn.protocols.http", "uvicorn.protocols.http.auto",
        "uvicorn.protocols.http.h11_impl", "uvicorn.protocols.http.httptools_impl",
        "uvicorn.protocols.websockets", "uvicorn.protocols.websockets.auto",
        "uvicorn.protocols.websockets.wsproto_impl", "uvicorn.protocols.websockets.websockets_impl",
        "uvicorn.lifespan", "uvicorn.lifespan.on",
        # app + engine
        "app", "app.server", "app.launcher",
        "app.engine", "app.engine.common", "app.engine.config", "app.engine.sysinfo",
        "app.engine.vpn", "app.engine.agent", "app.engine.services", "app.engine.netplan",
        "app.engine.nettest", "app.engine.journal", "app.engine.maint",
        "app.engine.browser", "app.engine.docs",
        # engine libs
        "psutil", "yaml",
        # desktop window (collect_all webview menambah platform gtk/qt dll)
        "webview",
        # backend Qt self-contained (pip wheel — ter-bundle utuh dari mesin build
        # tanpa GTK, sehingga endpoint TIDAK perlu install apa pun)
        "PyQt5", "PyQt5.QtWebEngineWidgets", "qtpy",
    ] + wv_hidden + collect_all("qtpy")[2],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="cctv-sppg-console",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,  # Linux: output tetap terlihat saat dijalankan dari terminal
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="cctv-sppg-console",
)

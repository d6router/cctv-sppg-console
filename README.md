# CCTV SPPG Console — Mini-PC Monitoring · BGN

Desktop app untuk mini PC monitoring CCTV SPPG (Ubuntu/Linux, berjalan sebagai user biasa).
Pengganti modern `cctv_sppg_menu.sh` v1.9.2 — tanpa terminal menu, semua lewat UI.

**100% offline** — UI berjalan dari backend lokal (`127.0.0.1` saja), tidak ada data yang dikirim keluar.

## Isi bundel

| Tab | Fungsi |
|---|---|
| Dashboard | Spesifikasi perangkat, status VPN BGN/Remote Owner/ONVIF-Agent, NTP, internet |
| Layanan | Restart/Stop/Start unit systemd (verifikasi password sudo per aksi) |
| Jaringan | DHCP ↔ Static via netplan (backup otomatis, rollback 15 detik, tailscale terkunci) + Test ping/traceroute/cek-port |
| Log Live | Streaming `journalctl -f` per unit |
| Tutorial | Dokumen bundel: buku panduan, video tutorial, SK juknis, sosialisasi (offline) |
| Browser | Pintasan dashboard SIPGN / Web UI NVR / kamera → Google Chrome |
| Konfigurasi | ID SPPG + email kepala (`/etc/cctv-sppg/config.json`) |
| Maintenance | Reinstall/uninstall agent, reset VPN, uninstall Tailscale (wajib ketik HAPUS) |

## Instalasi di mini PC target (Ubuntu 22.04/24.04 desktop)

Satu perintah dari repo — semua dependency ter-install otomatis:

```bash
git clone https://github.com/d6router/cctv-sppg-console.git
cd cctv-sppg-console && ./setup.sh
```

`setup.sh` secara berurutan:
1. Install dependency sistem — GUI GTK (`python3-gi`, `gir1.2-webkit2-4.1`),
   plugin Qt (libxcb-*, libxkbcommon-x11), traceroute, build tool
2. Buat venv `--system-site-packages` + install requirements + PyInstaller
3. Siapkan folder dokumen `app/assets/docs` (salin PDF/MP4 internal ke sini
   sebelum build, atau lewati — tab Tutorial kosong tapi app jalan)
4. Build bundel (`./build.sh`)
5. Pasang ke `/opt/cctv-sppg-console` + shortcut menu aplikasi

**Jalankan dari menu aplikasi** ("CCTV SPPG Console") atau terminal:

```bash
/opt/cctv-sppg-console/cctv-sppg-console    # TANPA sudo
```

Aplikasi berjalan sebagai **user biasa** — aksi yang butuh hak root
(netplan, restart service, uninstall) meminta password sudo lewat jendela
aplikasi (tidak disimpan/log di mana pun). Dokumen tutorial dibuka dengan
aplikasi default milik user — PDF/video langsung terbuka normal.

### Catatan jendela GUI

Backend GUI dipilih otomatis oleh pywebview: GTK (`gi` dari apt, dipasang
`setup.sh`) lebih dulu; kalau bermasalah, jatuh ke backend **Qt** yang
ter-bundle (self-contained). Tanpa display (mis. uji lewat SSH), aplikasi
otomatis mode server — buka `http://127.0.0.1:<port>` di browser
(URL tampil di terminal), semua fitur tetap penuh.

## Kebutuhan eksternal (tidak di-bundel)

| Komponen | Wajib? | Dipakai untuk | Catatan |
|---|---|---|---|
| WebKitGTK (`libwebkit2gtk-4.1`) | GUI | Jendela aplikasi | Tanpa ini → fallback mode server di browser |
| `journalctl` | Ya | Log Live | Ada default di systemd |
| `netplan` | Fitur Jaringan | DHCP↔Static | Ada default di Ubuntu |
| `ping` / `traceroute` | Fitur Test | Test jaringan | `apt install traceroute` bila belum ada |
| Tailscale | VPN BGN/Owner | Status + akses jarak jauh | Instal via jalur resmi BGN |
| ONVIF-Agent | Monitoring | Status agent | Instal via saluran resmi BGN |
| Google Chrome | Fitur Browser | Situs kamera/dashboard | Tombol **Install Chrome** di tab Browser menyiapkan repo apt resmi + auto-update |

Semua yang hilang dilaporkan jujur di UI (`BELUM TERPASANG`), aplikasi tidak crash.

## Ukuran bundel & opsi ramping

Bundel penuh ≈ **659 MB** (Qt self-contained + dokumen tutorial: buku panduan 15MB, video 176MB,
SK 10MB, sosialisasi 1.5MB). Kalau butuh bundel ramping (~470MB): hapus
`_internal/assets/docs/video-tutorial.mp4` — tab Tutorial tetap jalan, hanya video yang hilang
(bisa disalurkan via Google Drive/link terpisah).

## Pengembangan (di mesin build)

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest tests/ -q          # 26 test engine
./build.sh                                     # → dist/cctv-sppg-console/
.venv/bin/python -m app.launcher --server     # dev server headless
```

Struktur: `app/engine/` (12 modul, satu per fitur) · `app/server.py` (FastAPI, bind 127.0.0.1)
· `app/launcher.py` (pywebview) · `frontend/index.html` (SPA vanilla JS, tanpa framework)
· `tests/test_engine.py`.

File konfigurasi & log runtime: `/etc/cctv-sppg/config.json` (chmod 600),
`/var/log/cctv_sppg_console.log`, backup netplan `/etc/netplan/backup/`.

## Pengujian

Lihat `docs/uji-mini-pc.md` — checklist pengujian yang harus dijalankan di mini PC target
(window pywebview, netplan apply nyata, Chrome) karena VPS build tidak punya display/netplan.

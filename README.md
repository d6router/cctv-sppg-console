# CCTV SPPG Console — Mini-PC Monitoring · BGN

Desktop app untuk mini PC monitoring CCTV SPPG (Ubuntu/Linux, jalankan sebagai root).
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

```bash
# 1. Salin folder hasil build (satuan folder, jangan berantakan)
sudo cp -r cctv-sppg-console /opt/
# 2. Jalankan
sudo /opt/cctv-sppg-console/cctv-sppg-console
# 3. (opsional) shortcut menu aplikasi
sudo cp cctv-sppg-console.desktop /usr/share/applications/
```

Aplikasi harus dijalankan dengan **sudo/root** — mengubah netplan & unit systemd butuh hak root.
Mode GUI butuh **WebKitGTK**; kalau tidak ada, aplikasi otomatis fallback ke mode server
(buka `http://127.0.0.1:<port>` di browser, port tampil di terminal).

### Catatan jendela GUI (PyGObject)

Pywebview di Linux memakai backend GTK (`python3-gi`). `gi` adalah paket sistem dan **tidak
ter-bundle** di binary di atas (dibangun dari mesin tanpa PyGObject). Dua opsi di mini PC:

1. **Fallback terukur** — tanpa `gi`, aplikasi tetap jalan penuh lewat mode server di browser
   (hanya jendela native yang tidak muncul). Cocok untuk monitoring latar.
2. **GUI penuh** — build ulang di mini PC itu sendiri:

   ```bash
   sudo apt install python3-gi gir1.2-webkit2-4.1 build-essential
   python3 -m venv --system-site-packages .venv
   . .venv/bin/activate && pip install -r requirements.txt pyinstaller pywebview
   ./build.sh
   ```
   Dengan `--system-site-packages`, `gi` ikut terkumpul saat build → jendela native muncul.
   Alternatif bila GTK bermasalah: bundel juga menyertakan backend **Qt** pywebview
   (pip install pyqt5 di venv build → pywebview otomatis memakai Qt).

### Shortcut desktop

`cctv-sppg-console.desktop` tersedia di folder ini — salin ke `/usr/share/applications/`,
sesuaikan `Exec=` bila folder salinan berbeda dari `/opt/cctv-sppg-console`.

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

Bundel penuh ≈ **256 MB** — sebagian besar dokumen tutorial (buku panduan 15MB, video 176MB,
SK 10MB, sosialisasi 1.5MB). Kalau butuh bundel ramping (~80MB): hapus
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

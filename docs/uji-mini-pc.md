# Kertas Uji — Mini PC Target (Ubuntu Desktop)

> Status: **CHECKLIST BELUM DIJALANKAN** — VPS build (Debian headless) tidak punya display,
> netplan, tailscale, atau Chrome. Item di bawah hanya bisa diverifikasi di mini PC target.
> Jalankan berurutan, centang hasil, catat tanggal & temuan.

## Pra-uji

| # | Item | Perintah/aksi | Hasil | Tanggal |
|---|---|---|---|---|
| P1 | WebKitGTK terpasang | `dpkg -l \| grep webkit2gtk` → ada libwebkit2gtk-4.1 | ☐ | |
| P2 | Netplan ada | `which netplan` → `/usr/sbin/netplan` | ☐ | |
| P3 | Jaringan dasar & DHCP aktif | `ip a` → eth0 punya IP DHCP | ☐ | |
| P4 | Akses sudo tersedia | `sudo -v` → ok | ☐ | |
| P5 | (opsional) traceroute | `which traceroute` — bila kosong `sudo apt install traceroute` | ☐ | |

## Instalasi bundel

| # | Item | Langkah | Hasil | Tanggal |
|---|---|---|---|---|
| I1 | Salin folder | `sudo cp -r cctv-sppg-console /opt/` | ☐ | |
| I2 | Jalankan dari terminal | `sudo /opt/cctv-sppg-console/cctv-sppg-console` → jendela muncul ≤15 dtk | ☐ | |
| I3 | Shortcut desktop | `sudo cp cctv-sppg-console.desktop /usr/share/applications/` → muncul di menu, klik → jendela | ☐ | |
| I4 | Dashboard terisi | Tab Dashboard: RAM/disk/CPU/OS = nilai perangkat nyata | ☐ | |

## Jendela & UI (pywebview)

| # | Item | Langkah | Hasil | Tanggal |
|---|---|---|---|---|
| W1 | Jendela terbuka penuh | Ukuran ~1280×800, tema gelap, tanpa scroll ganda | ☐ | |
| W2 | Navigasi semua tab | Klik 8 tab → semua tampil tanpa error | ☐ | |
| W3 | Tutup jendela = app mati | Tutup window → `pgrep cctv-sppg` kosong | ☐ | |
| W4 | GUI vs fallback | Bila jendela tidak muncul tapi app jalan di browser (lihat README "Catatan jendela GUI") → catat, lanjut uji via browser | ☐ | |

## Verifikasi password sudo

| # | Item | Langkah | Hasil | Tanggal |
|---|---|---|---|---|
| S1 | Password benar | Layanan → Restart salah satu unit → isi password → sukses | ☐ | |
| S2 | Password salah | Ulangi dengan password salah → pesan "Password sudo salah", tidak crash | ☐ | |
| S3 | Password tidak bocor | `grep -r "<password>" /var/log/ /etc/` → tidak ada | ☐ | |

## Jaringan (DESTRUKTIF — uji dengan koneksi cadangan/keyboard+monitor lokal)

| # | Item | Langkah | Hasil | Tanggal |
|---|---|---|---|---|
| N1 | Backup dibuat | Layanan/Jaringan → ubah static IP → Terapkan → cek `/etc/netplan/backup/` ada snapshot | ☐ | |
| N2 | Apply static nyata | Set eth0 static (IP luar pool DHCP) → apply → IP berubah (`ip a`) | ☐ | |
| N3 | Banner rollback | Setelah apply → banner "Pertahankan" countdown 15 dtk hidup | ☐ | |
| N4 | Kembalikan otomatis | JANGAN klik apa pun selama 15 dtk → IP kembali semula | ☐ | |
| N5 | Pertahankan | Ulangi N2 → klik Pertahankan → config permanen, reboot → IP bertahan | ☐ | |
| N6 | tailscale terkunci | Interface tailscale tampil "terkunci", tak bisa diedit | ☐ | |
| N7 | Test ping/traceroute/cek-port | Ping `10.128.0.3` (VPN BGN) → hasil streaming; traceroute `cctv-sipgn.bgn.go.id` → 1 hop via tailscale0 | ☐ | |
| N8 | Akses remote tetap hidup | Selama rollback window, remote owner tak putus permanen | ☐ | |

## Log Live

| # | Item | Langkah | Hasil | Tanggal |
|---|---|---|---|---|
| L1 | Streaming nyata | Tab Log Live → unit ssh → baris baru muncul saat aktivitas SSH | ☐ | |
| L2 | Unit tanpa entri | Unit onvif-agent (belum terpasang) → pesan "(belum ada entri log…)" tanpa hang | ☐ | |

## Tutorial (dokumen bundel)

| # | Item | Langkah | Hasil | Tanggal |
|---|---|---|---|---|
| T1 | 4 dokumen tampil | Tab Tutorial → buku panduan, video, SK, sosialisasi + ukuran | ☐ | |
| T2 | Buka PDF | Buka buku-panduan → aplikasi PDF default terbuka | ☐ | |
| T3 | Buka video | Buka video-tutorial → pemutar video default terbuka, audio/video jalan | ☐ | |
| T4 | Offline | Putus internet → dokumen tetap terbuka | ☐ | |

## Browser

| # | Item | Langkah | Hasil | Tanggal |
|---|---|---|---|---|
| B1 | Install Chrome | Tab Browser → Install Chrome → password sudo → repo apt resmi + unattended-upgrades aktif | ☐ | |
| B2 | Buka NVR/kamera | Pintasan Web UI NVR `http://192.168.1.108` → window Chrome dengan profil khusus | ☐ | |
| B3 | Auto-update | `apt policy google-chrome-stable` setelah B1 → repo dl.google.com terdaftar | ☐ | |

## Maintenance (HATI-HATI — lakukan paling akhir)

| # | Item | Langkah | Hasil | Tanggal |
|---|---|---|---|---|
| M1 | Guard HAPUS | Uninstall Tailscale FULL → tanpa ketik HAPUS → ditolak | ☐ | |
| M2 | Password wajib | Semua kartu maintenance → modal password sudo muncul | ☐ | |
| M3 | vpn-reset | Reset VPN BGN → tailscale logout → status NEEDS_LOGIN/OFFLINE, login ulang via dashboard SIPGN | ☐ | |

## Pasca-uji

- [ ] Semua temuan dicatat di bawah dengan tanggal
- [ ] Bundle final (ada perbaikan? → `./build.sh` ulang di mesin build, salin ulang)

### Catatan temuan

| Tanggal | Item | Temuan | Tindak lanjut |
|---|---|---|---|
| | | | |

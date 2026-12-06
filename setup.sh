#!/usr/bin/env bash
# Installer CCTV SPPG Console — Ubuntu desktop 22.04 / 24.04
#
# Pakai:   git clone https://github.com/d6router/cctv-sppg-console.git
#          cd cctv-sppg-console && ./setup.sh
#
# Hasil: aplikasi terpasang di /opt/cctv-sppg-console + shortcut menu,
#        dijalankan sebagai USER BIASA (tanpa sudo). Aksi yang butuh hak
#        root (netplan/restart/uninstall) memakai password sudo lewat UI.
set -euo pipefail
cd "$(dirname "$0")"

echo "== 1/5 Dependency sistem (GUI GTK + plugin Qt + tool jaringan) =="
sudo apt-get update -q
sudo apt-get install -y -q \
  python3-venv python3-pip python3-gi python3-gi-cairo \
  gir1.2-webkit2-4.1 \
  libxcb-cursor0 libxkbcommon-x11-0 libxcb-icccm4 libxcb-keysyms1 \
  libxcb-render-util0 libxcb-xinerama0 libxcb-shape0 libxcb-randr0 \
  libxcb-xfixes0 libxcb-xinput0 \
  traceroute build-essential

echo "== 2/5 Virtual environment (system site-packages: gi GUI terlihat) =="
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -q -r requirements.txt pyinstaller

echo "== 3/5 Dokumen tutorial =="
mkdir -p app/assets/docs
if [ -z "$(ls -A app/assets/docs 2>/dev/null)" ]; then
  echo "   Folder app/assets/docs masih kosong."
  echo "   Salin dokumen (buku-panduan.pdf, video-tutorial.mp4, sk-juknis.pdf,"
  echo "   sosialisasi.pdf) ke app/assets/docs/ lalu jalankan ulang ./setup.sh"
  echo "   — atau lanjut tanpa dokumen (tab Tutorial akan kosong)."
fi

echo "== 4/5 Build aplikasi =="
./build.sh

echo "== 5/5 Pasang ke /opt + shortcut menu =="
sudo rm -rf /opt/cctv-sppg-console
sudo cp -r dist/cctv-sppg-console /opt/
sudo cp cctv-sppg-console.desktop /usr/share/applications/ 2>/dev/null || true
sudo sed -i "s|^Exec=.*|Exec=/opt/cctv-sppg-console/cctv-sppg-console|" \
  /usr/share/applications/cctv-sppg-console.desktop

cat <<'SELESAI'

===============================================
  CCTV SPPG Console terpasang!
===============================================
Jalankan dari menu aplikasi ("CCTV SPPG Console")
atau dari terminal:

  /opt/cctv-sppg-console/cctv-sppg-console

(Jalankan TANPA sudo — aplikasi sebagai user biasa;
 password sudo hanya diminta saat aksi netplan/
 restart/ uninstall lewat jendela aplikasi.)
===============================================
SELESAI

#!/usr/bin/env bash
# Build desktop bundle CCTV SPPG Console (PyInstaller onedir).
# Hasil: dist/cctv-sppg-console/  (folder — salin utuh ke mini PC)
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -x .venv/bin/pip ]; then
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi
.venv/bin/pip install -q pyinstaller pywebview

rm -rf build dist
.venv/bin/pyinstaller app.spec --noconfirm

# Ramping: pywebview pakai Qt widgets/QtWebEngine — QML & terjemahan non-en tak dipakai
_qt="dist/cctv-sppg-console/_internal/PyQt5/Qt5"
if [ -d "$_qt" ]; then
  rm -rf "$_qt/qml"
  find "$_qt/translations" -type f ! -name 'en-US.pak' ! -name 'qt_en.qm' -delete 2>/dev/null || true
fi

echo
echo "=== Build selesai ==="
du -sh dist/cctv-sppg-console

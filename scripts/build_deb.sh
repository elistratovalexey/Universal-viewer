#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION="${1:-0.0.0}"

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller pillow

pyinstaller --onedir --windowed --clean --noconfirm \
  --name universal-viewer --collect-all fitz viewer.py

python scripts/make_icon.py /tmp/universal-viewer-icon.png

PKG="build/deb/universal-viewer_${VERSION}_amd64"
rm -rf build/deb
mkdir -p "$PKG/DEBIAN" "$PKG/opt/universal-viewer" "$PKG/usr/bin" \
         "$PKG/usr/share/applications" "$PKG/usr/share/pixmaps"

cp -a dist/universal-viewer/. "$PKG/opt/universal-viewer/"
ln -sf /opt/universal-viewer/universal-viewer "$PKG/usr/bin/universal-viewer"
cp /tmp/universal-viewer-icon.png "$PKG/usr/share/pixmaps/universal-viewer.png"

SIZE=$(du -sk "$PKG/opt" | cut -f1)
cat > "$PKG/DEBIAN/control" <<CTRL
Package: universal-viewer
Version: ${VERSION}
Section: graphics
Priority: optional
Architecture: amd64
Installed-Size: ${SIZE}
Maintainer: elistratovalexey <elistratovalexey@users.noreply.github.com>
Depends: libegl1, libgl1, libxkbcommon0, libxcb-cursor0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-randr0, libxcb-render-util0, libxcb-shape0, libxcb-sync1, libxcb-xfixes0, libxcb-xinerama0, libxcb-xinput0, libxcb-xkb1, libxkbcommon-x11-0, libdbus-1-3, libfontconfig1, libfreetype6, libx11-6, libx11-xcb1
Description: Universal image and PDF viewer
 Viewer for images (JPG, PNG, BMP, GIF, WEBP) and PDF files
 with browsing of all files in a folder.
CTRL

cat > "$PKG/usr/share/applications/universal-viewer.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Universal Viewer
Comment=Просмотр изображений и PDF
Exec=universal-viewer %f
Icon=universal-viewer
Terminal=false
Categories=Graphics;Viewer;
MimeType=image/jpeg;image/png;image/bmp;image/gif;image/webp;application/pdf;
DESK

cat > "$PKG/DEBIAN/postinst" <<'POST'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications || true
fi
POST
cp "$PKG/DEBIAN/postinst" "$PKG/DEBIAN/postrm"
chmod 0755 "$PKG/DEBIAN/postinst" "$PKG/DEBIAN/postrm"
find "$PKG" -type d -exec chmod 0755 {} +

mkdir -p dist
dpkg-deb --build --root-owner-group "$PKG" dist/
echo "Готово: dist/universal-viewer_${VERSION}_amd64.deb"

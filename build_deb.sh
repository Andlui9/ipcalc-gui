#!/usr/bin/env bash
set -euo pipefail

VERSION="0.2.0"
PKG_NAME="ipcalc-gui"
APP_DIR="/media/big/Desenvolvimento/ipcalc_gui"
STAGE="${APP_DIR}/build/${PKG_NAME}_${VERSION}_all"

rm -rf "${STAGE}"
mkdir -p "${STAGE}/DEBIAN"
mkdir -p "${STAGE}/opt/${PKG_NAME}"
mkdir -p "${STAGE}/usr/local/bin"
mkdir -p "${STAGE}/usr/share/applications"
mkdir -p "${APP_DIR}/dist"

cp "${APP_DIR}/src/ipcalc_gui/app.py" "${STAGE}/opt/${PKG_NAME}/app.py"
chmod 755 "${STAGE}/opt/${PKG_NAME}/app.py"
ln -s "/opt/${PKG_NAME}/app.py" "${STAGE}/usr/local/bin/ipcalc-gui"
cp "${APP_DIR}/packaging/usr/share/applications/ipcalc-gui.desktop" "${STAGE}/usr/share/applications/"
mkdir -p "${STAGE}/usr/share/icons/hicolor/scalable/apps"
cp "${APP_DIR}/packaging/usr/share/icons/hicolor/scalable/apps/ipcalc-gui.svg" "${STAGE}/usr/share/icons/hicolor/scalable/apps/"

cat << 'CTRL' > "${STAGE}/DEBIAN/control"
Package: ipcalc-gui
Version: 0.2.0
Section: net
Priority: optional
Architecture: all
Depends: python3, python3-gi, gir1.2-gtk-4.0, gir1.2-adw-1
Maintainer: André Luiz Carlim Ribas dos Santos
Description: Modern IPv4/IPv6 calculator for GNOME (GTK4 + libadwaita)
 Replacement for legacy gip with IPv4/IPv6 analyzer, range-to-CIDR converter,
 and paginated subnet calculator with CSV export.
CTRL

dpkg-deb --build "${STAGE}" "${APP_DIR}/dist/${PKG_NAME}_${VERSION}_all.deb"
echo "Pacote gerado em: ${APP_DIR}/dist/${PKG_NAME}_${VERSION}_all.deb"

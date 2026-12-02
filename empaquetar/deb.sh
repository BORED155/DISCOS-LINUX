#!/bin/sh
# Arma discos_<versión>_amd64.deb desde dist/discos (salida de PyInstaller). Uso: sh empaquetar/deb.sh 1.0.0
set -e
V="$1"; R=build/deb
rm -rf "$R"
mkdir -p "$R/DEBIAN" "$R/opt" "$R/usr/bin" "$R/usr/share/applications" "$R/usr/share/icons/hicolor/scalable/apps"
cp -r dist/discos "$R/opt/discos"
ln -s /opt/discos/discos "$R/usr/bin/discos"
cp discosapp/icono.svg "$R/usr/share/icons/hicolor/scalable/apps/discos.svg"
cat > "$R/usr/share/applications/discos.desktop" <<D
[Desktop Entry]
Type=Application
Name=Discos
Comment=Espacio libre de las unidades conectadas
Exec=/usr/bin/discos
Icon=discos
Terminal=false
Categories=System;Monitor;
D
cat > "$R/DEBIAN/control" <<D
Package: discos
Version: $V
Architecture: amd64
Maintainer: BORED155 <198639107+Leninsodu@users.noreply.github.com>
Depends: util-linux, udisks2, x11-utils, xdg-utils, libxcb-cursor0
Section: utils
Priority: optional
Description: Espacio libre de las unidades conectadas
 Barras de espacio, mapa de particiones, salud del disco y ventana flotante.
D
dpkg-deb --root-owner-group --build "$R" "discos_${V}_amd64.deb"

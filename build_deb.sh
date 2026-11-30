#!/bin/bash
set -e
VERSION=${1:-4.0.0}
PKG=build/vibebeat_${VERSION}_amd64

rm -rf build && mkdir -p $PKG/DEBIAN $PKG/opt $PKG/usr/bin \
  $PKG/usr/share/applications \
  $PKG/usr/share/icons/hicolor/256x256/apps \
  $PKG/usr/share/icons/hicolor/48x48/apps \
  $PKG/usr/share/icons/hicolor/scalable/apps

cp -r dist/vibebeat $PKG/opt/vibebeat
ln -s ../../opt/vibebeat/vibebeat $PKG/usr/bin/vibebeat
if [ -f "icons/png/256x256/vibebeat-default.png" ]; then
  cp icons/png/256x256/vibebeat-default.png $PKG/usr/share/icons/hicolor/256x256/apps/vibebeat.png
else
  cp icon.png $PKG/usr/share/icons/hicolor/256x256/apps/vibebeat.png
fi
if [ -f "icons/png/48x48/vibebeat-default.png" ]; then
  cp icons/png/48x48/vibebeat-default.png $PKG/usr/share/icons/hicolor/48x48/apps/vibebeat.png
fi
if [ -f "icons/svg/vibebeat-default.svg" ]; then
  cp icons/svg/vibebeat-default.svg $PKG/usr/share/icons/hicolor/scalable/apps/vibebeat.svg
fi

cat > $PKG/DEBIAN/control <<EOF
Package: vibebeat
Version: $VERSION
Section: sound
Priority: optional
Architecture: amd64
Depends: libc6, libegl1, libgl1, libxkbcommon-x11-0, libxcb-cursor0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-render-util0, libxcb-shape0, libpulse0 | libasound2t64 | libasound2
Maintainer: Iqbal Uddin Khan <iqbalsound@yahoo.com>
Homepage: https://github.com/iqbalsound/vibebeat
Description: VibeBeat v4.0.0 MP3 player with 10-band equalizer, ThemeMotion skins & tray
 A fast desktop audio player with a 10-band equalizer (Rock, Pop, Vocal,
 Flat, Bass Boosted), playlists (XSPF, M3U, PLS), album art, detachable
 smooth spectrum bars, Light/Dark/Green themes, ThemeMotion skins,
 multi-state taskbar/tray icons, and track change popups.
EOF

cat > $PKG/usr/share/applications/vibebeat.desktop <<EOF
[Desktop Entry]
Name=VibeBeat
Comment=Simple MP3 player with equalizer v4.0.0
Exec=/usr/bin/vibebeat %F
Icon=vibebeat
Type=Application
Categories=AudioVideo;Audio;Player;
MimeType=audio/mpeg;audio/x-wav;audio/ogg;audio/flac;
StartupWMClass=vibebeat
Terminal=false
EOF

chmod 755 $PKG/opt/vibebeat/vibebeat
dpkg-deb --root-owner-group -Zxz --build $PKG
echo "Done: build/vibebeat_${VERSION}_amd64.deb"

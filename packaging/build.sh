#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
mkdir -p "$stage/DEBIAN" "$stage/usr/bin" "$stage/usr/share/rooznegar" dist
install -m 644 packaging/control "$stage/DEBIAN/control"
printf '\n' >> "$stage/DEBIAN/control"
install -m 644 main.py window.py qt.py views.py shell.py reports.py journal.py kde.py exporter.py focus.js appearance.py preferences.py check-*.png "$stage/usr/share/rooznegar/"
mkdir -p "$stage/usr/share/rooznegar/fonts"
install -m 644 fonts/*.ttf fonts/OFL.txt "$stage/usr/share/rooznegar/fonts/"
install -Dm644 packaging/local.rooznegar.App.desktop "$stage/usr/share/applications/local.rooznegar.App.desktop"
install -Dm644 packaging/rooznegar.svg "$stage/usr/share/icons/hicolor/scalable/apps/rooznegar.svg"
install -Dm644 README.md "$stage/usr/share/doc/rooznegar/README.md"
printf '%s\n' '#!/bin/sh' 'exec /usr/bin/python3 -B -s /usr/share/rooznegar/main.py "$@"' > "$stage/usr/bin/rooznegar"
chmod 755 "$stage/usr/bin/rooznegar" "$stage"
dpkg-deb --root-owner-group -Zxz --build "$stage" dist/rooznegar_1.2.0_all.deb

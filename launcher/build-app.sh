#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
APP=${NXPOTATO_APP_PATH:-$HOME/Applications/NXPotato.app}
CONTENTS="$APP/Contents"
ICONSET="$ROOT/launcher/build/AppIcon.iconset"
SOURCE_ICON=${NXPOTATO_ICON:-$ROOT/assets/nxpotato-icon.png}
mkdir -p "$CONTENTS/MacOS" "$CONTENTS/Resources" "$ICONSET"
/usr/bin/sips -z 16 16 "$SOURCE_ICON" --out "$ICONSET/icon_16x16.png" >/dev/null
/usr/bin/sips -z 32 32 "$SOURCE_ICON" --out "$ICONSET/icon_16x16@2x.png" >/dev/null
/usr/bin/sips -z 32 32 "$SOURCE_ICON" --out "$ICONSET/icon_32x32.png" >/dev/null
/usr/bin/sips -z 64 64 "$SOURCE_ICON" --out "$ICONSET/icon_32x32@2x.png" >/dev/null
/usr/bin/sips -z 128 128 "$SOURCE_ICON" --out "$ICONSET/icon_128x128.png" >/dev/null
/usr/bin/sips -z 256 256 "$SOURCE_ICON" --out "$ICONSET/icon_128x128@2x.png" >/dev/null
/usr/bin/sips -z 256 256 "$SOURCE_ICON" --out "$ICONSET/icon_256x256.png" >/dev/null
/usr/bin/sips -z 512 512 "$SOURCE_ICON" --out "$ICONSET/icon_256x256@2x.png" >/dev/null
/usr/bin/sips -z 512 512 "$SOURCE_ICON" --out "$ICONSET/icon_512x512.png" >/dev/null
/usr/bin/sips -z 1024 1024 "$SOURCE_ICON" --out "$ICONSET/icon_512x512@2x.png" >/dev/null
/usr/bin/iconutil -c icns "$ICONSET" -o "$CONTENTS/Resources/AppIcon.icns"
/usr/bin/swiftc -O -framework AppKit -framework Foundation "$ROOT/launcher/Launcher.swift" -o "$CONTENTS/MacOS/NXPotato"
/bin/cp "$ROOT/launcher/Info.plist.in" "$CONTENTS/Info.plist"
/usr/bin/sed -i '' "s|__PROJECT_ROOT__|$ROOT|g" "$CONTENTS/Info.plist"
/usr/bin/codesign --force --deep --sign - "$APP"
/usr/bin/plutil -lint "$CONTENTS/Info.plist"
/usr/bin/codesign --verify --deep --strict --verbose=1 "$APP"
echo "built $APP"

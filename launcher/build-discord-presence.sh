#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
SDK=${DISCORD_SOCIAL_SDK:-}
FRAMEWORK=discord_partner_sdk.framework

if test -z "$SDK"; then
    echo "set DISCORD_SOCIAL_SDK to the directory containing $FRAMEWORK" >&2
    exit 2
fi
if test -d "$SDK/$FRAMEWORK"; then
    FRAMEWORK_PARENT=$SDK
elif test "$(basename "$SDK")" = "$FRAMEWORK" && test -d "$SDK"; then
    FRAMEWORK_PARENT=$(dirname "$SDK")
else
    echo "$FRAMEWORK was not found under $SDK" >&2
    exit 2
fi

HEADER="$FRAMEWORK_PARENT/$FRAMEWORK/Headers/discordpp.h"
test -f "$HEADER" || { echo "missing SDK header: $HEADER" >&2; exit 2; }

mkdir -p "$ROOT/bin" "$ROOT/vendor"
if test ! -e "$ROOT/vendor/$FRAMEWORK"; then
    /bin/ln -s "$FRAMEWORK_PARENT/$FRAMEWORK" "$ROOT/vendor/$FRAMEWORK"
fi

/usr/bin/clang++ -std=c++17 -Os \
    -I "$FRAMEWORK_PARENT/$FRAMEWORK/Headers" \
    -F "$ROOT/vendor" -framework discord_partner_sdk \
    -Wl,-rpath,@executable_path/../vendor \
    "$ROOT/DiscordPresence.cpp" -o "$ROOT/bin/discord-presence"
/usr/bin/codesign --force --sign - "$ROOT/bin/discord-presence"

echo "built $ROOT/bin/discord-presence"
/usr/bin/du -sh "$ROOT/bin/discord-presence" "$ROOT/vendor/$FRAMEWORK"

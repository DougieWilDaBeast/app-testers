#!/usr/bin/env bash
# Builds a debug APK of a Godot 4 project for the x86_64 emulator (framework "godot").
# Usage: bash scripts/build/godot_android.sh   (run inside the Godot project folder)
# Env (optional): GODOT_VERSION (default from project.godot's config/features, else 4.7.2-stable),
#   GODOT_HOME (where Godot and its Android template are kept; default ~/.godot-ci, cached by the workflow),
#   ANDROID_HOME / ANDROID_SDK_ROOT (preinstalled on GitHub's ubuntu runners), JAVA_HOME (Java 17).
# Writes build/testers/app.apk. Needs no export preset in the project and no signing key from it:
# it adds its own throwaway "Testers Android" preset (plain APK, no Gradle, x86_64 only) and signs
# with a debug key made on the spot. Nothing is committed back.
set -euo pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

[ -f project.godot ] || { echo "No project.godot in $(pwd)" >&2; exit 1; }

if [ -z "${GODOT_VERSION:-}" ]; then
  # config/features=PackedStringArray("4.7", "Mobile") -> 4.7; then pick the newest known patch
  feat=$(sed -n 's/^config\/features=PackedStringArray("\([0-9]*\.[0-9]*\)".*/\1/p' project.godot | head -1)
  case "$feat" in
    4.7) GODOT_VERSION=4.7.2-stable ;;
    "") GODOT_VERSION=4.7.2-stable ;;
    *) GODOT_VERSION="$feat-stable" ;;
  esac
fi
GH=${GODOT_HOME:-$HOME/.godot-ci}
BASE="https://github.com/godotengine/godot-builds/releases/download/$GODOT_VERSION"
GODOT="$GH/$GODOT_VERSION/godot"
mkdir -p "$GH/$GODOT_VERSION"

# Known SHA-512s, pinned here like the workflow's actions (a newer version is checked against
# Godot's own SHA512-SUMS.txt from the same release instead).
pinned() {
  case "$1" in
    Godot_v4.7.2-stable_linux.x86_64.zip) echo 9aa00f7a605200940bce3027a567b782f49bd8e940dd06ae9e987bd65aee1b1467edd56ed84fcdcbdd44354bf613bdbb4e5d2913e925850368e150c59ed54c65 ;;
    Godot_v4.7.2-stable_export_templates.tpz) echo ca4d71c4d7b81dfc15d1a98baa07534aa95b03fdda78a0075b06672e1648d2e5f40980c9adc28d23e1b92e732ee7bf3461997aa804af74ec2fcd7a93ccb84079 ;;
  esac
}
fetch() {   # fetch <file name in the release> <where to>
  curl -fsSL --retry 3 -o "$2" "$BASE/$1"
  want=$(pinned "$1")
  [ -n "$want" ] || want=$(curl -fsSL --retry 3 "$BASE/SHA512-SUMS.txt" | awk -v f="$1" '$2 == f {print $1}')
  got=$(sha512sum "$2" | cut -d' ' -f1)
  [ -n "$want" ] && [ "$got" = "$want" ] || { echo "Checksum mismatch for $1" >&2; rm -f "$2"; exit 1; }
}

# 1. Godot itself (about 60 MB)
if [ ! -x "$GODOT" ]; then
  fetch "Godot_v${GODOT_VERSION}_linux.x86_64.zip" "$GH/godot.zip"
  unzip -q -o "$GH/godot.zip" -d "$GH/$GODOT_VERSION"
  mv "$GH/$GODOT_VERSION/Godot_v${GODOT_VERSION}_linux.x86_64" "$GODOT"
  rm -f "$GH/godot.zip"
fi

# 2. Only the Android debug template from the 1.3 GB template archive (kept between runs by the cache)
TV=${GODOT_VERSION/-/.}   # 4.7.2-stable -> 4.7.2.stable
TDIR="$HOME/.local/share/godot/export_templates/$TV"
if [ ! -f "$GH/$GODOT_VERSION/android_debug.apk" ]; then
  fetch "Godot_v${GODOT_VERSION}_export_templates.tpz" "$GH/t.tpz"
  unzip -q -o -j "$GH/t.tpz" templates/android_debug.apk templates/version.txt -d "$GH/$GODOT_VERSION"
  rm -f "$GH/t.tpz"
fi
mkdir -p "$TDIR"
cp "$GH/$GODOT_VERSION/android_debug.apk" "$GH/$GODOT_VERSION/version.txt" "$TDIR/"
# Godot refuses to export without a release template file present, even for a debug export:
# the debug one stands in (only the debug one is used).
cp "$GH/$GODOT_VERSION/android_debug.apk" "$TDIR/android_release.apk"

# 3. Editor settings: where the Android SDK and Java are
SDK=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}
[ -n "$SDK" ] && [ -d "$SDK" ] || { echo "No Android SDK (set ANDROID_HOME)" >&2; exit 1; }
JH=${JAVA_HOME:-$(dirname "$(dirname "$(readlink -f "$(command -v java)")")")}
MINOR=$(echo "$GODOT_VERSION" | cut -d- -f1 | cut -d. -f1-2)
# Godot 4.8 stops without exactly these two packages; the runner may not have them
if [ "$MINOR" = 4.8 ]; then
  SM="$SDK/cmdline-tools/latest/bin/sdkmanager"
  if [ -x "$SM" ] && ! { [ -d "$SDK/build-tools/36.1.0" ] && [ -d "$SDK/platforms/android-36" ]; }; then
    "$SM" "build-tools;36.1.0" "platforms;android-36" < /dev/null >/dev/null || echo "Could not add the Android SDK packages Godot 4.8 needs" >&2
  fi
fi
ES="$HOME/.config/godot/editor_settings-$MINOR.tres"
mkdir -p "$(dirname "$ES")"
cat > "$ES" <<EOF
[gd_resource type="EditorSettings" format=3]

[resource]
export/android/android_sdk_path = "$SDK"
export/android/java_sdk_path = "$JH"
EOF

# 4. A debug key made here (Godot reads it from these variables)
KS="$GH/debug.keystore"
if [ ! -f "$KS" ]; then
  keytool -genkeypair -keystore "$KS" -storepass android -keypass android -alias androiddebugkey \
    -dname "CN=Android Debug,O=Android,C=US" -keyalg RSA -keysize 2048 -validity 10000 >/dev/null 2>&1
fi
export GODOT_ANDROID_KEYSTORE_DEBUG_PATH="$KS"
export GODOT_ANDROID_KEYSTORE_DEBUG_USER=androiddebugkey
export GODOT_ANDROID_KEYSTORE_DEBUG_PASSWORD=android

# 5. Our own preset, appended to a copy-safe export_presets.cfg (this checkout is thrown away)
touch export_presets.cfg
n=$(grep -c '^\[preset\.[0-9]*\]' export_presets.cfg || true)
cat >> export_presets.cfg <<EOF

[preset.$n]

name="Testers Android"
platform="Android"
runnable=false
dedicated_server=false
custom_features=""
export_filter="all_resources"
include_filter=""
exclude_filter="store/*, docs/*, tools/*, tests/*"
export_path="build/testers/app.apk"

[preset.$n.options]

gradle_build/use_gradle_build=false
gradle_build/export_format=0
architectures/arm64-v8a=false
architectures/armeabi-v7a=false
architectures/x86=false
architectures/x86_64=true
package/unique_name="com.testers.godotgame"
package/name="Game under test"
version/code=1
version/name="1.0"
permissions/internet=false
permissions/record_audio=false
screen/immersive_mode=true
EOF

# 6. Godot 4.8 and later can list the buttons and texts on the screen by name, which screen.py then
# prints. By default it does so only while a screen reader runs, so test builds turn it on for good.
# godot_names.gd tells screen.py how far the game shifts its canvas, so the positions come out right. A repeated section in
# project.godot adds to the first one.
if [ "$(printf '%s\n' 4.8 "$MINOR" | sort -V | head -1)" = 4.8 ]; then
  cp "$HERE/godot_names.gd" testers_godot_names.gd
  cat >> project.godot <<EOF

[accessibility]

general/accessibility_support=1
general/updates_per_second=1

[autoload]

TestersGodotNames="*res://testers_godot_names.gd"
EOF
fi

# 7. Import, then export
mkdir -p build/testers
"$GODOT" --headless --path . --import >/dev/null 2>&1 || true
"$GODOT" --headless --path . --export-debug "Testers Android" build/testers/app.apk
[ -s build/testers/app.apk ] || { echo "Godot wrote no APK" >&2; exit 1; }
echo "Godot APK: build/testers/app.apk ($GODOT_VERSION, x86_64, debug)"

#!/bin/sh
# Builds JukeboxApp-nexus7.apk: the original B&O Moment app, patched to run as a normal app
# on a Nexus 7 (2012). See README.md next to this script.
#
#   sh nexus7/build.sh                                    # Nexus 7: out/JukeboxApp-nexus7.apk
#   VARIANT=moment sh nexus7/build.sh                     # original Moment tablet: out/JukeboxApp-moment.apk,
#                                                         # package nl.remoment.beomoment beside B&O's own app
#   TYPENUM=1234 ITEMNUM=1234567 sh nexus7/build.sh      # the numbers from the tablet's label
set -eu

VARIANT=${VARIANT:-nexus7}
case "$VARIANT" in
    nexus7) PACKAGE=${PACKAGE:-com.bang_olufsen.beomoment} ;;
    moment) PACKAGE=${PACKAGE:-nl.remoment.beomoment} ;;
    *) echo "VARIANT is nexus7 or moment" >&2; exit 1 ;;
esac
export VARIANT PACKAGE

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/.." && pwd)
JAVA_HOME=${JAVA_HOME:-"/Applications/Android Studio.app/Contents/jbr/Contents/Home"}
ANDROID_HOME=${ANDROID_HOME:-"$HOME/Library/Android/sdk"}
BUILD_TOOLS=${BUILD_TOOLS:-"$ANDROID_HOME/build-tools/36.0.0"}
JAVA="$JAVA_HOME/bin/java"
export JAVA_HOME PATH="$JAVA_HOME/bin:$PATH"   # apksigner is a wrapper that runs `java` from PATH
APKTOOL_JAR="$ROOT/tools/apktool_2.11.1.jar"
SOURCE_APK="$ROOT/bin/JukeboxApp.apk"
WORK="$HERE/work-$VARIANT"
OUT="$HERE/out"
KEYSTORE="$HERE/nexus7.keystore"
KEY_PASS=${KEY_PASS:-remoment}   # a personal sideload key, not a secret worth protecting

for f in "$JAVA" "$APKTOOL_JAR" "$SOURCE_APK" "$BUILD_TOOLS/zipalign" "$BUILD_TOOLS/apksigner"; do
    [ -e "$f" ] || { echo "missing: $f" >&2; exit 1; }
done

apktool() { "$JAVA" -jar "$APKTOOL_JAR" "$@"; }

echo "== decode"
rm -rf "$WORK"
mkdir -p "$OUT"
apktool d -f -o "$WORK" "$SOURCE_APK"

if [ -d "$HERE/compat" ]; then
    # Java helpers (compat/), both variants: javac against API 16, d8, then apktool's baksmali into the app's smali.
    echo "== compat"
    C="$OUT/compat"
    rm -rf "$C"; mkdir -p "$C/cls" "$C/dex"
    ANDROID_JAR="$ANDROID_HOME/platforms/android-16/android.jar"
    "$JAVA_HOME/bin/javac" -nowarn -source 8 -target 8 -cp "$ANDROID_JAR" -d "$C/cls" "$HERE"/compat/nl/remoment/compat/*.java 2>&1 | grep -v "^warning\|bootstrap\|--release" || true
    "$BUILD_TOOLS/d8" --min-api 16 --lib "$ANDROID_JAR" --output "$C/dex" $(find "$C/cls" -name '*.class')
    (cd "$C/dex" && zip -q ../compat.apk classes.dex)
    apktool d -r -f -o "$C/dec" "$C/compat.apk" >/dev/null
    mkdir -p "$WORK/smali/nl/remoment/compat"
    cp "$C"/dec/smali/nl/remoment/compat/*.smali "$WORK/smali/nl/remoment/compat/"
    rm -rf "$C"
fi

echo "== patch"
python3 -I "$HERE/patch.py" "$WORK"

echo "== build"
apktool b -o "$OUT/unsigned.apk" "$WORK"
"$BUILD_TOOLS/zipalign" -f -p 4 "$OUT/unsigned.apk" "$OUT/aligned.apk"

if [ ! -f "$KEYSTORE" ]; then
    echo "== new signing key: $KEYSTORE"
    "$JAVA_HOME/bin/keytool" -genkeypair -keystore "$KEYSTORE" -alias nexus7 \
        -keyalg RSA -keysize 2048 -validity 10000 \
        -storepass "$KEY_PASS" -keypass "$KEY_PASS" -dname "CN=ReMoment sideload"
fi

echo "== sign"
# Android 4.x only checks the v1 (JAR) signature, so --min-sdk-version 16 makes apksigner write it.
"$BUILD_TOOLS/apksigner" sign --ks "$KEYSTORE" --ks-key-alias nexus7 \
    --ks-pass "pass:$KEY_PASS" --key-pass "pass:$KEY_PASS" \
    --min-sdk-version 16 --out "$OUT/JukeboxApp-$VARIANT.apk" "$OUT/aligned.apk"
"$BUILD_TOOLS/apksigner" verify --min-sdk-version 16 "$OUT/JukeboxApp-$VARIANT.apk"
rm -f "$OUT/unsigned.apk" "$OUT/aligned.apk" "$OUT/JukeboxApp-$VARIANT.apk.idsig"

echo "== done: $OUT/JukeboxApp-$VARIANT.apk"

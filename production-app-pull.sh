#!/bin/sh
# Collects B&O's production app and what it needs for analysis, read only (nothing on the tablet changes):
# its APK/odex, the framework (to deodex), its package info, the ro.bno.* properties and B&O's scripts.
#
#   ANDROID_SERIAL=<serial from adb devices> sh production-app-pull.sh
#
# Output goes to device/production/ (in .gitignore: B&O code stays local).
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
OUT="$HERE/device/production"
PKG=com.bang_olufsen.production_app
mkdir -p "$OUT/system-app" "$OUT/framework" "$OUT/bin"

echo "== waiting for the tablet"
adb wait-for-device

echo "== package info"
adb shell pm path "$PKG" | tr -d '\r' | tee "$OUT/pm-path.txt"
adb shell dumpsys package "$PKG" | tr -d '\r' > "$OUT/dumpsys-package.txt"
adb shell pm list packages -f | tr -d '\r' | sort > "$OUT/packages.txt"

echo "== APK and odex"
APK=$(sed -n 's/^package://p' "$OUT/pm-path.txt" | head -1)
[ -n "$APK" ] || { echo "   $PKG is not installed"; exit 1; }
adb pull "$APK" "$OUT/system-app/" >/dev/null
ODEX="${APK%.apk}.odex"
adb pull "$ODEX" "$OUT/system-app/" >/dev/null 2>&1 && echo "   + $(basename "$ODEX")" || echo "   (no odex: classes are in the APK)"
for f in Launcher3; do   # B&O's launcher, which starts the production app
    for ext in apk odex; do adb pull "/system/app/$f.$ext" "$OUT/system-app/" >/dev/null 2>&1 || true; done
done

echo "== framework (boot classpath, needed to deodex)"
adb shell 'echo $BOOTCLASSPATH' | tr -d '\r' > "$OUT/bootclasspath.txt"
adb pull /system/framework "$OUT/framework" >/dev/null

echo "== properties and B&O scripts"
adb shell getprop | tr -d '\r' > "$OUT/getprop.txt"
grep -E 'bno|production|secure' "$OUT/getprop.txt" || true
for s in export_bno_ids.sh reset_boot_prop.sh verify_boot.sh verify_boot_loop.sh format_partition.sh updatefw.sh; do
    adb pull "/system/bin/$s" "$OUT/bin/" >/dev/null 2>&1 || echo "   (could not read $s)"
done
adb shell ls -l /bno /cache/recovery 2>&1 | tr -d '\r' > "$OUT/ls-bno-recovery.txt" || true
adb shell cat /proc/partitions | tr -d '\r' > "$OUT/partitions.txt"
adb shell mount | tr -d '\r' > "$OUT/mount.txt"
adb shell dmesg 2>/dev/null | tr -d '\r' > "$OUT/dmesg.txt" || true

echo "== exported activities / receivers / services of $PKG"
grep -nE 'Activity|Receiver|Service|exported|permission|Action:' "$OUT/dumpsys-package.txt" | head -40 || true

echo "== done: $OUT"

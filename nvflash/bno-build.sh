#!/bin/sh
# Builds a fresh /bno image (6 MiB ext4 with one-line ID files), the layout B&O's export_bno_ids.sh reads.
# Builds only a file: nothing touches the tablet. Runs on Linux (e2fsprogs) or macOS (platform-tools mke2fs).
#
#   SERIAL=12345678 TYPENUM=2998 ITEMNUM=1290082 sh nvflash/bno-build.sh
#
# SECURE defaults to 1 (a normal consumer unit). 0 gives root adb through B&O's own script, but launcher3
# may then start the production app: check that before using 0. COUNTRY defaults to EU.
# touchfrequency is /firmware/ICN8305-85K.bin, as on a healthy unit (Tom's, 2026-12-04). Without it,
# icn83xx_version_update.sh sees the default icn83xx.bin, force-flashes the touch firmware at boot and then
# mounts /bno to write this file: a write during boot, which is what we want to avoid.
# Left out on purpose: adbPort (5555 on a healthy unit; the script's default 0 keeps adb off the network)
# and recovery (B&O's boot-loop rescue writes FORMAT_CACHE / FORMAT_DATA there).
# Output: device/bno/bno-<serial>.img (device/ is in .gitignore).
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/.." && pwd)

SERIAL=${SERIAL:?SERIAL is required (8 digits, from the label)}
TYPENUM=${TYPENUM:?TYPENUM is required (4 digits: 2979 or 2998 for the Jukebox)}
ITEMNUM=${ITEMNUM:?ITEMNUM is required (7 digits, e.g. 1290082)}
SECURE=${SECURE:-1}
COUNTRY=${COUNTRY:-EU}
BYTES=6291456   # BNO: 1536 sectors x 4096

echo "$SERIAL"  | grep -qE '^[0-9]{8}$' || { echo "SERIAL must be 8 digits" >&2; exit 1; }
echo "$TYPENUM" | grep -qE '^[0-9]{4}$' || { echo "TYPENUM must be 4 digits" >&2; exit 1; }
echo "$ITEMNUM" | grep -qE '^[0-9]{7}$' || { echo "ITEMNUM must be 7 digits" >&2; exit 1; }
case "$SECURE" in 0|1) ;; *) echo "SECURE is 0 or 1" >&2; exit 1 ;; esac

OUTDIR="$ROOT/device/bno"
IMG="$OUTDIR/bno-$SERIAL.img"
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT
mkdir -p "$OUTDIR"

# One value per file with a trailing newline, as on a healthy unit (serialid is 9 bytes).
printf '%s\n' "$SERIAL"  > "$STAGE/serialid"
printf '%s\n' "$TYPENUM" > "$STAGE/typenum"
printf '%s\n' "$ITEMNUM" > "$STAGE/itemnum"
printf '%s\n' "$SECURE"  > "$STAGE/secure"
printf '%s\n' "$COUNTRY" > "$STAGE/countryregion"
printf '%s\n' /firmware/ICN8305-85K.bin > "$STAGE/touchfrequency"
: > "$STAGE/productid"; : > "$STAGE/repairs"; : > "$STAGE/pcb"   # empty, as on a healthy unit
chmod 600 "$STAGE"/*; chmod 644 "$STAGE/secure"                  # the modes on a healthy unit
[ "$(id -u)" = 0 ] && chown 0:0 "$STAGE"/*   # otherwise the files keep your uid; harmless, init reads as root

rm -f "$IMG"
dd if=/dev/zero of="$IMG" bs=4096 count=1536 2>/dev/null
# 1 KiB blocks so the 6 MiB filesystem gets a 1 MiB journal (a power cut is what broke the old one).
# Features limited to what a 2012 (3.1) kernel mounts: no metadata_csum, 64bit, orphan_file, inline_data.
mke2fs -q -F -t ext4 -b 1024 -L bno \
    -O none,has_journal,ext_attr,resize_inode,dir_index,filetype,extent,flex_bg,sparse_super,large_file,huge_file,dir_nlink,extra_isize \
    -E root_owner=0:0 -d "$STAGE" "$IMG"

[ "$(wc -c < "$IMG" | tr -d ' ')" -eq "$BYTES" ] || { echo "image is not $BYTES bytes" >&2; exit 1; }
echo "built: $IMG"
if command -v debugfs >/dev/null && command -v e2fsck >/dev/null; then
    e2fsck -fn "$IMG"
    debugfs -R 'ls -l /' "$IMG" 2>/dev/null
    for f in serialid typenum itemnum secure countryregion touchfrequency; do
        printf '   %-14s %s\n' "$f" "$(debugfs -R "cat /$f" "$IMG" 2>/dev/null)"
    done
else
    echo "(no e2fsck/debugfs here: bno-write.sh checks the image on the Linux machine before writing)"
fi

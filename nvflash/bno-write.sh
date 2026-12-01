#!/bin/sh
# Writes a /bno image to partition BNO (19), and nothing else. Refuses unless:
#   - the tablet's own partition table shows BNO as partition 19, 6 MiB;
#   - a full backup of this unit exists (BNO.bin plus SHA256SUMS from 'moment-nvflash.sh backup');
#   - the image is exactly 6 MiB, passes e2fsck, has the ID files and no recovery / touchfrequency file;
#   - you type the confirmation.
# Afterwards it reads BNO back and compares it with the image.
#
#   UNIT=newer sh nvflash/bno-write.sh device/bno/bno-<serial>.img
#
# The tablet must already be in nv3p mode ('moment-nvflash.sh boot').
set -eu
. "$(cd "$(dirname "$0")" && pwd)/common.sh"
IMG=$(cd "$(dirname "${1:?usage: bno-write.sh <image>}")" && pwd)/$(basename "$1")
need "$NV"; need "$IMG"
command -v e2fsck >/dev/null && command -v debugfs >/dev/null || die "needs e2fsck and debugfs (apt install e2fsprogs)"

echo "== checks"
check_table
[ -s "$OUT/BNO.bin" ] && [ -s "$OUT/SHA256SUMS" ] || die "no full backup in $OUT: run 'moment-nvflash.sh backup' first"
(cd "$OUT" && sha256sum -c --quiet SHA256SUMS) || die "the backup in $OUT does not match its SHA256SUMS"
[ "$(wc -c < "$IMG")" -eq "$BNO_BYTES" ] || die "image is not $BNO_BYTES bytes"
e2fsck -fn "$IMG" >/dev/null 2>&1 || die "e2fsck reports problems in the image"
for f in serialid typenum itemnum secure; do
    v=$(debugfs -R "cat /$f" "$IMG" 2>/dev/null)
    [ -n "$v" ] || die "image has no /$f"
    printf '   %-10s %s\n' "$f" "$v"
done
for f in recovery touchfrequency; do
    debugfs -R "stat /$f" "$IMG" 2>/dev/null | grep -q Inode && die "image contains /$f: leave it out"
done
echo "   image ok, backup ok, table ok"

printf '\nWrite this image to partition %s (BNO) of the %s unit? Type "write BNO": ' "$BNO_ID" "$UNIT"
read -r answer
[ "$answer" = "write BNO" ] || die "not confirmed, nothing written"

echo "== download BNO"
# By name, with --resume and without --configfile/--create/--sync: only this partition is written.
sudo "$NV" --resume --download BNO "$IMG"

echo "== read back"
sudo "$NV" --resume --read BNO "$OUT/BNO.after.bin"
sudo chown "$(id -u):$(id -g)" "$OUT/BNO.after.bin"
if cmp -s "$IMG" "$OUT/BNO.after.bin"; then
    echo "   BNO now matches the image."
    echo "Cold boot the tablet (hold power ~10 s). B&O's app should start; check: adb shell getprop | grep ro.bno"
else
    echo "!! BNO does not read back as written. Do not reboot yet; the old BNO is in $OUT/BNO.bin."
    exit 1
fi

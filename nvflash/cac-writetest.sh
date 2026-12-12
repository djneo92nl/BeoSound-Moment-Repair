#!/bin/sh
# Tests whether this eMMC keeps writes across a reset, using CAC (/cache, partition 14) only.
# CAC is disposable: Android reformats it on its own if it's ever wrong, so this is safe to run.
#
# Background (PROGRESS.md, 2026-12-09): fastboot erase, a recovery data wipe, a recovery cache wipe,
# and a plain `adb shell echo ... > /data/local/tmp/wt` all read back fine in the same session, then
# were gone after a reboot. This tries the same thing through nvflash, outside Android, to tell a
# failing eMMC apart from anything Android- or ext4-specific.
#
#   UNIT=newer sh nvflash/cac-writetest.sh build     # 1. make a small, valid, all-zero-data ext4 image
#   UNIT=newer sh nvflash/cac-writetest.sh write     # 2. write it to CAC, read it back in the same session
#   ... now power off the tablet fully (unplug the battery if it has charge) and back into APX ...
#   UNIT=newer sh nvflash/cac-writetest.sh boot      # 3. re-enter nv3p (same as moment-nvflash.sh boot)
#   UNIT=newer sh nvflash/cac-writetest.sh verify    # 4. read CAC again; compare with the image from step 1
#   UNIT=newer sh nvflash/cac-writetest.sh restore   # 5. put the original CAC back from the backup
#
# Needs a full backup first (moment-nvflash.sh backup), so CAC.bin + SHA256SUMS exist to restore from.
set -eu
. "$(cd "$(dirname "$0")" && pwd)/common.sh"
mkdir -p "$OUT"
cd "$OUT"

IMG=cac-writetest.img
AFTER1=cac-writetest.after-write.bin
AFTER2=cac-writetest.after-reset.bin

case "${1:-}" in
build)
    command -v mkfs.ext4 >/dev/null || die "needs mkfs.ext4 (apt install e2fsprogs)"
    [ -s "$IMG" ] && die "$OUT/$IMG already exists; rm it first to build again"
    echo "== building a $CAC_BYTES byte ext4 image (empty filesystem, a fixed label so it's recognisable)"
    truncate -s "$CAC_BYTES" "$IMG"
    mkfs.ext4 -q -F -L moment-writetest "$IMG"
    sha256sum "$IMG" > "$IMG.sha256"
    echo "   built $IMG ($(sha256sum "$IMG" | cut -c1-12)...)"
    ;;
write)
    need "$NV"
    [ -s "$IMG" ] || die "no $IMG yet: run 'build' first"
    sha256sum -c --quiet "$IMG.sha256" || die "$IMG does not match $IMG.sha256"
    check_cac
    [ -s CAC.bin ] && [ -s SHA256SUMS ] || die "no full backup in $OUT: run 'moment-nvflash.sh backup' first"
    sha256sum -c --quiet SHA256SUMS --ignore-missing || die "the backup in $OUT does not match its SHA256SUMS"
    printf '\nWrite the test image to partition %s (CAC) of the %s unit? Type "write CAC": ' "$CAC_ID" "$UNIT"
    read -r answer
    [ "$answer" = "write CAC" ] || die "not confirmed, nothing written"
    echo "== download CAC"
    sudo "$NV" --resume --download CAC "$IMG"
    echo "== read back, same session"
    sudo "$NV" --resume --read CAC "$AFTER1"
    sudo chown "$(id -u):$(id -g)" "$AFTER1"
    if cmp -s "$IMG" "$AFTER1"; then
        echo "   ok: CAC reads back correctly in the same nv3p session."
    else
        die "CAC does NOT read back as written, even same-session. Stop: something more basic is wrong, not just reset persistence."
    fi
    echo
    echo "Now power the tablet fully off (unplug the battery if it has charge; a reboot into APX is not"
    echo "enough, this needs a real reset), get it back into APX, and run: UNIT=$UNIT sh $0 boot"
    ;;
boot)
    need "$NV"; need "$CFG"; need "$BL"
    [ -s BCT_moment.bin ] || die "no BCT_moment.bin: run 'moment-nvflash.sh getbct' first (it only needs doing once)"
    run_exploit
    echo "== starting the bootloader in RAM again (new nv3p session, after the reset)"
    sudo "$NV" --setbct --bct BCT_moment.bin --configfile "$CFG" --bl "$BL" --go
    echo "Now run: UNIT=$UNIT sh $0 verify"
    ;;
verify)
    need "$NV"
    [ -s "$IMG" ] || die "no $IMG: run 'build' and 'write' first"
    [ -s "$AFTER1" ] || die "no $AFTER1: run 'write' first"
    echo "== read CAC after the reset"
    sudo "$NV" --resume --read CAC "$AFTER2"
    sudo chown "$(id -u):$(id -g)" "$AFTER2"
    if cmp -s "$IMG" "$AFTER2"; then
        echo "   WRITE SURVIVED THE RESET: this eMMC does keep writes to CAC. The earlier Android-side"
        echo "   reverts are then more likely a filesystem/journal or recovery issue, not the media."
    else
        echo "   !! WRITE DID NOT SURVIVE: CAC reverted after a full power cycle, outside Android and ext4."
        echo "   This points at the eMMC (or its controller) itself, not anything software can fix."
        cmp "$IMG" "$AFTER2" 2>&1 | head -5 || true
    fi
    echo "   (for reference: same-session read was $(cmp -s "$IMG" "$AFTER1" && echo ok || echo DIFFERENT))"
    ;;
restore)
    need "$NV"
    [ -s CAC.bin ] || die "no CAC.bin backup in $OUT; cannot restore"
    printf '\nWrite the original CAC back (from the backup taken before this test)? Type "restore CAC": '
    read -r answer
    [ "$answer" = "restore CAC" ] || die "not confirmed, nothing restored"
    sudo "$NV" --resume --download CAC CAC.bin
    echo "   restored. Cold boot the tablet; Android reformats /cache itself if anything is still off."
    ;;
*)
    sed -n '2,16p' "$0"; exit 1 ;;
esac

#!/bin/sh
# Read-only nvflash steps for a BeoSound Moment tablet. Nothing in here writes to the eMMC.
#
#   UNIT=newer sh nvflash/moment-nvflash.sh getbct   # 1. read the tablet's own BCT (then power-cycle into APX)
#   UNIT=newer sh nvflash/moment-nvflash.sh boot     # 2. start the bootloader in RAM with that BCT (nv3p server)
#   UNIT=newer sh nvflash/moment-nvflash.sh table    # 3. read the partition table and check BNO is partition 19
#   UNIT=newer sh nvflash/moment-nvflash.sh backup   # 4. read every partition (WITH_UDA=1 also reads /data, 5.7 GiB)
#
# Output: backups/nvflash-<unit>/ (in .gitignore). See nvflash/README.md first.
set -eu
. "$(cd "$(dirname "$0")" && pwd)/common.sh"
mkdir -p "$OUT"
cd "$OUT"

case "${1:-}" in
getbct)
    need "$NV_PLAIN"; need "$CFG"
    [ -e BCT_moment.bin ] && die "BCT_moment.bin already exists in $OUT; move it away to read again"
    run_exploit
    echo "== reading the BCT (unpatched nvflash; afterwards APX stops answering, so power-cycle)"
    sudo "$NV_PLAIN" --getbct --bct BCT_moment.bin --configfile "$CFG"
    ls -l BCT_moment.bin
    echo "Now power-cycle the tablet back into APX, then run: UNIT=$UNIT sh $0 boot"
    ;;
boot)
    need "$NV"; need "$CFG"; need "$BL"
    if [ ! -s BCT_moment.bin ]; then
        # The Nexus 7 BCT has the N7's memory timings; only as a last resort, and only for reading.
        [ "${USE_N7_BCT:-0}" = 1 ] || die "no BCT_moment.bin: run 'getbct' first (or USE_N7_BCT=1 at your own risk)"
        BCT="$DEBRICK/bct/nexus_7_grouper_bct.bin"
    else
        BCT=BCT_moment.bin
    fi
    run_exploit
    echo "== starting the bootloader in RAM (--setbct --go: the BCT is used for this session, nothing is downloaded)"
    sudo "$NV" --setbct --bct "$BCT" --configfile "$CFG" --bl "$BL" --go
    echo "If this says 'battery is too low': charge the new battery first (the bootloader refuses below ~30%)."
    ;;
table)
    need "$NV"
    sudo "$NV" --resume --getpartitiontable partitiontable.txt
    sudo chown "$(id -u):$(id -g)" partitiontable.txt
    cat partitiontable.txt
    check_table
    ;;
backup)
    need "$NV"
    check_table
    PARTS="BCT PT EBT CBT ABT EKS BMP GP1 SOS DTB LNX APP CAC MSC USP ERM MDA BNO GPT"
    [ "${WITH_UDA:-0}" = 1 ] && PARTS="$PARTS UDA"
    for p in $PARTS; do
        if [ -s "$p.bin" ]; then echo "   $p.bin exists, skipped"; continue; fi
        echo "== read $p"
        sudo "$NV" --resume --read "$p" "$p.bin" || echo "   !! read of $p failed (continuing)"
    done
    echo "== BNO a second time, to see whether the flash reads back the same"
    sudo "$NV" --resume --read BNO BNO.2.bin
    sudo chown "$(id -u):$(id -g)" ./*.bin
    if cmp -s BNO.bin BNO.2.bin; then echo "   BNO reads are identical"; else echo "   !! BNO reads DIFFER: suspect the eMMC, do not write"; fi
    [ "$(wc -c < BNO.bin)" -eq "$BNO_BYTES" ] || echo "   !! BNO.bin is not $BNO_BYTES bytes"
    sha256sum ./*.bin > SHA256SUMS
    echo "== what is in the old BNO (a broken filesystem is expected)"
    e2fsck -fn BNO.bin 2>&1 | tail -15 || true
    debugfs -R 'ls -l /' BNO.bin 2>/dev/null || echo "   debugfs cannot list it"
    for f in serialid productid typenum itemnum repairs pcb secure countryregion adbPort touchfrequency recovery; do
        printf '   %-15s %s\n' "$f" "$(debugfs -R "cat /$f" BNO.bin 2>/dev/null | tr -d '\n' | head -c 40)"
    done
    echo "== done: $OUT (copy the whole folder somewhere safe before writing anything)"
    ;;
*)
    sed -n '2,10p' "$0"; exit 1 ;;
esac

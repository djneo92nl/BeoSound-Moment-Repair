# Shared settings for the Moment nvflash scripts. Sourced, not run.
# Runs on x86 Linux (tegra30_debrick's nvflash is a 32-bit Linux binary, the exploit wants a USB3/xhci port).

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/.." && pwd)

DEBRICK=${DEBRICK:-$HOME/tegra30_debrick}                 # git clone --recursive https://github.com/tofurky/tegra30_debrick
NV_PLAIN="$DEBRICK/utils/nvflash_v1.13.87205"              # unpatched: only for --getbct
NV="$DEBRICK/utils/nvflash_v1.13.87205_miniloader_patched" # patched: boot the bootloader, then --resume
CFG="$DEBRICK/utils/flash.cfg"   # Nexus 7 layout. Only passed where tegra30_debrick needs it to start a session
                                 # (--getbct, --setbct --go). NEVER with --create, --sync or --download.
PAYLOAD=${PAYLOAD:-"$DEBRICK/payload/uart_payload_n7.bin"}  # Tegra 3 boot ROM payload (same SoC as the Moment)
BL=${BL:-"$DEBRICK/bootloader/bootloader-grouper-4.23.img"} # runs in RAM only, to serve nvflash; not flashed

UNIT=${UNIT:-}                   # newer | older: keeps the two tablets' backups apart
case "$UNIT" in newer|older) ;; *) echo "set UNIT=newer or UNIT=older" >&2; exit 1 ;; esac
OUT=${OUT:-"$ROOT/backups/nvflash-$UNIT"}   # backups/ is in .gitignore

# The Moment layout (PROGRESS.md, "Full nvflash layout"): BNO is partition 19, 1536 sectors of 4096 bytes.
BNO_ID=19
BNO_SECTORS=1536
BNO_BYTES=$((BNO_SECTORS * 4096))   # 6 MiB

# CAC (/cache, partition 14) is disposable: Android reformats it on its own if it's ever wrong.
# Used only to test whether writes to this eMMC survive a reset, without touching anything that matters.
CAC_ID=14
CAC_SECTORS=261632
CAC_BYTES=$((CAC_SECTORS * 4096))   # 1022 MiB

die() { echo "ERROR: $*" >&2; exit 1; }
need() { [ -e "$1" ] || die "missing: $1"; }

apx_present() { lsusb 2>/dev/null | grep -qi '0955:7330'; }

run_exploit() {
    need "$DEBRICK/fusee-launcher/fusee-launcher.py"; need "$PAYLOAD"
    apx_present || die "no Tegra 3 in APX mode (lsusb 0955:7330). See nvflash/README.md, 'APX mode'."
    echo "== boot ROM payload"
    sudo python3 "$DEBRICK/fusee-launcher/fusee-launcher.py" "$PAYLOAD" -P 7330
    sleep 2
    apx_present || die "the tablet did not come back in APX after the payload"
}

# Reads $OUT/partitiontable.txt (nvflash --getpartitiontable output) and checks that partition $1 is
# named $2 with $3 sectors of 4096 bytes each.
check_partition() {
    T="$OUT/partitiontable.txt"
    [ -s "$T" ] || die "no partition table yet: run 'moment-nvflash.sh table' first"
    awk -v id="$1" -v want="$2" -v n="$3" '
        /PartitionId=/ { split($0, a, "="); pid = a[2] + 0 }
        /^ *Name=/     { split($0, a, "="); name[pid] = a[2] }
        /NumSectors=/  { split($0, a, "="); num[pid] = a[2] + 0 }
        /BytesPerSector=/ { split($0, a, "="); bps[pid] = a[2] + 0 }
        END {
            if (name[id] != want) { print "partition " id " is \"" name[id] "\", not " want; exit 1 }
            if (num[id] != n || bps[id] != 4096) { print want " is " num[id] " x " bps[id] " bytes, expected " n " x 4096"; exit 1 }
            print "ok: partition " id " is " want ", " num[id] " x " bps[id] " bytes"
        }' "$T" || die "the partition table does not match PROGRESS.md: stop and compare by hand"
}

check_table() { check_partition "$BNO_ID" BNO "$BNO_SECTORS"; }
check_cac()   { check_partition "$CAC_ID" CAC "$CAC_SECTORS"; }

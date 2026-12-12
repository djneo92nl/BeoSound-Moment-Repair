# nvflash: back up a Moment tablet and rebuild /bno

For a tablet whose /bno partition is broken (every `ro.bno.*` is 0, B&O's app crash-loops). It uses the Tegra 3 boot ROM recovery mode (APX) with [tofurky/tegra30_debrick](https://github.com/tofurky/tegra30_debrick), which only works because the secure boot key is not burned on these units.

Read `PROGRESS.md` ("What /bno is", and the risks) first.

## What you need

- **An x86 Linux machine** with a USB3 (xhci) port. tegra30_debrick's nvflash is a 32-bit Linux binary:
  - `dpkg --add-architecture i386 && apt update && apt install libc6:i386 libstdc++6:i386 python3-usb e2fsprogs`
  - `git clone --recursive https://github.com/tofurky/tegra30_debrick ~/tegra30_debrick` (or set `DEBRICK=`)
- **A charged battery in the tablet**, off the dock. The bootloader that serves nvflash refuses to run below about 30%, and a power cut during a write is what we're trying to avoid.
- **A short, solid USB cable.** The 2024 attempt on the older unit hung on USB errors (`error -71`).

## APX mode

1. Power the tablet off.
2. Hold volume up while plugging in USB, or hold volume up and power for 10–15 s.
3. `lsusb` should show `0955:7330`.

## Steps

All commands take `UNIT=newer` or `UNIT=older`, which keeps the two tablets' backups apart in `backups/nvflash-<unit>/` (git-ignored).

```sh
UNIT=newer sh nvflash/moment-nvflash.sh getbct   # read this tablet's own BCT; then power-cycle back into APX
UNIT=newer sh nvflash/moment-nvflash.sh boot     # start the bootloader in RAM with that BCT
UNIT=newer sh nvflash/moment-nvflash.sh table    # read the partition table; stops unless partition 19 is BNO, 6 MiB
UNIT=newer sh nvflash/moment-nvflash.sh backup   # read every partition, BNO twice; WITH_UDA=1 adds /data (5.7 GiB)
```

All four only read. Copy `backups/nvflash-<unit>/` somewhere safe before going on. `backup` also shows what is left in the old BNO. If the old ID files can still be read, compare them with the label.

Then build the new /bno, on the Mac or on Linux:

```sh
SERIAL=<8 digits> TYPENUM=<2979|2998> ITEMNUM=<7 digits> sh nvflash/bno-build.sh   # → device/bno/bno-<serial>.img
```

What the image contains:
- `serialid`, `typenum`, `itemnum`, `secure` = 1 and `countryregion` = EU (each with a trailing newline), in a 6 MiB ext4 filesystem with a journal.
- `touchfrequency` = `/firmware/ICN8305-85K.bin`, as on a healthy unit. Without it, the boot script force-flashes the touch firmware and then writes /bno during boot.
- Empty `productid`, `repairs` and `pcb`, and the same file modes as on a healthy unit. No `adbPort`, so adb stays off the network.
- No `recovery` file, because B&O's boot-loop rescue writes its wipe commands there.

Write it, with the tablet in nv3p mode (after `boot`):

```sh
UNIT=newer sh nvflash/bno-write.sh device/bno/bno-<serial>.img
```

`bno-write.sh` writes partition BNO and nothing else. Before writing, it checks the partition table, the backup and its checksums, and the image (`e2fsck`). It asks you to type `write BNO`, and afterwards reads the partition back and compares it with the image. Then cold boot the tablet.

## Testing whether this eMMC keeps writes

Only if wipes or writes that reported success turned out not to have changed anything (PROGRESS.md,
2026-12-09: three different wipes and a plain file write all reverted after a reboot). This uses
CAC (`/cache`, disposable; Android reformats it on its own if it's ever wrong) to test writing and a
real reset outside Android and ext4, so it isn't the kernel panic or the filesystem being blamed for
something the eMMC itself is doing.

```sh
UNIT=newer sh nvflash/cac-writetest.sh build     # make a small, valid, empty ext4 image
UNIT=newer sh nvflash/cac-writetest.sh write     # write it to CAC, read it back, same session
# power the tablet fully off (unplug the battery if it has charge), then back into APX
UNIT=newer sh nvflash/cac-writetest.sh boot      # re-enter nv3p after the reset
UNIT=newer sh nvflash/cac-writetest.sh verify    # read CAC again; compare with the image from 'build'
UNIT=newer sh nvflash/cac-writetest.sh restore   # put the original CAC back from the backup
```

If `verify` matches, the eMMC does keep writes, and the earlier reverts are a filesystem, journal or
recovery-specific problem. If it doesn't, the eMMC itself is not keeping data, and no software route
(including the rest of this nvflash plan) will fix that; the tablet needs a donor mainboard.

## Never

- Never run `--create`, `--sync`, or any write with tegra30_debrick's `utils/flash.cfg`. That is the Nexus 7 layout, and it would overwrite the B&O partitions.
- Never write anything other than BNO without a verified backup of that partition.

## Not yet tested on a Moment

The scripts follow tegra30_debrick's Nexus 7 steps. A few things are untested on a Moment:
- the Nexus 7 payload and bootloader (`bootloader-grouper-4.23.img`, RAM only) on this board;
- whether `--getpartitiontable` works;
- the exact format of its output.

If a step fails, stop and look; don't work around it.

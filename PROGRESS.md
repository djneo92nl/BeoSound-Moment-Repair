# B&O Moment Restore - Progress Notes

> **Context:** repair of my own two BeoSound Moment tablets, a product B&O no longer supports. A known fault: after battery or power loss the factory-data partition (/bno) is corrupted and the B&O app crash-loops. Goal: back up, restore the units' own IDs (from their labels and B&O's service manual) and get them working again. See `CLAUDE.md`.

## Device Info
This file is about the **newer unit** (the one that boots, serial below), including the fastboot unlock and TWRP attempts. The **older unit** only boots to APX mode (Session 2026-11-30).

- **Product**: Bang & Olufsen BeoSound Moment
- **Android**: 4.1.2 (JZO54K), build: `eng.bogo.20170425.130015`
- **SoC**: Tegra 3 (tegra)
- **Hardware**: `bot7` / `bot7_mini`
- **Serial** (Android, from the chip): 16 hex digits (`ro.serialno`); the B&O serial (8 digits) is on a label inside the tablet
- **ADB access**: uid=2000 (shell), NOT root
- **Bootloader**: locked (fastboot unlock wiped userdata/cache but FAILED; do not attempt again). **But the Tegra secure boot key is not burned** (`sbk burned: false`, seen on the older unit, see Session 2026-11-30; not yet checked on this one), so nvflash in APX mode can probably read and write the eMMC without B&O's keys.
- **Power**: Does NOT charge from USB — dock only. Must use dock to charge.

## Root Cause (CONFIRMED via jadx)
The B&O app (`com.bang_olufsen.beomoment`) crashes in `BootActivity` with:
```
java.lang.IllegalArgumentException: serialNumber length < 8: 0
    at com.bang_olufsen.bpc.config.BpProductInfo.<init>(BpProductInfo.java:32)
    at com.bang_olufsen.jukebox.beoportal.BeoPortalModule.provideProductInfo(BeoPortalModule.java:54)
```

`DeviceInfoUtil.java` reads these properties — all empty/unset:
```
ro.bno.serialid   // needs length >= 8  ← crashes here first
ro.bno.typenum    // needs length >= 4
ro.bno.itemnum    // needs length >= 7
ro.bno.pcb        // PCB number
runtime.wheel.hw  // touchwheel HW version
```
These are set at boot from the **BNO partition** (`/dev/block/mmcblk0p10`, mounted at `/bno/`).

Note: `ro.boot_serial` was a red herring. Real properties are `ro.bno.*`.

## Property State
| Property | Value |
|----------|-------|
| `ro.bno.serialid` | **EMPTY** ← crash |
| `ro.bno.typenum` | **EMPTY** |
| `ro.bno.itemnum` | **EMPTY** |
| `ro.boot.serialno` | (chip serial) ✓ |
| `ro.serialno` | (chip serial) ✓ |
| `persist.sys.boot.loop` | `0` |
| `persist.sys.boot.stuck` | `0` |

## Partitions (mmcblk0)
| Name | Block device | Notes |
|------|-------------|-------|
| SOS | mmcblk0p1 | recovery |
| DTB | mmcblk0p2 | device tree |
| LNX | mmcblk0p3 | boot kernel |
| APP | mmcblk0p4 | /system (ext4, ro) |
| CAC | mmcblk0p5 | /cache |
| MSC | mmcblk0p6 | misc |
| USP | mmcblk0p7 | unknown |
| ERM | mmcblk0p8 | unknown (EEPROM?) |
| MDA | mmcblk0p9 | unknown |
| **BNO** | **mmcblk0p10** | **B&O factory data, mounted at /bno/** ← KEY |
| UDA | mmcblk0p11 | userdata (wiped) |

### Full nvflash layout (from another Moment owner, 2026-11-30)
4 KiB sectors, 8 GB eMMC (~7.3 GiB used). The partitions before SOS are not visible to Linux; `mmcblk0pN` = nvflash id − 9.

| nvflash id | Name | Start sector | Sectors | Size | Notes |
|---|---|---|---|---|---|
| 2 | BCT | 0 | 1024 | 4 MiB | boot config table |
| 3 | PT | 1024 | 512 | 2 MiB | nvflash partition table |
| 4 | EBT | 1536 | 1536 | 6 MiB | bootloader |
| 5 | CBT | 3072 | 1536 | 6 MiB | not on a stock Nexus 7 (bootloader copy?) |
| 6 | ABT | 4608 | 1536 | 6 MiB | not on a stock Nexus 7 (bootloader copy?) |
| 7 | EKS | 6144 | 512 | 2 MiB | keys |
| 8 | BMP | 6656 | 1536 | 6 MiB | boot logo |
| 9 | GP1 | 8192 | 512 | 2 MiB | primary GPT |
| 10 | SOS | 8704 | 10240 | 40 MiB | recovery (p1) |
| 11 | DTB | 18944 | 1024 | 4 MiB | device tree (p2) |
| 12 | LNX | 19968 | 10240 | 40 MiB | boot (p3) |
| 13 | APP | 30208 | 114688 | 448 MiB | /system (p4) |
| 14 | CAC | 144896 | 261632 | 1022 MiB | /cache (p5) |
| 15 | MSC | 406528 | 512 | 2 MiB | misc (p6) |
| 16 | USP | 407040 | 8192 | 32 MiB | update staging (p7) |
| 17 | ERM | 415232 | 512 | 2 MiB | ? (p8) |
| 18 | MDA | 415744 | 512 | 2 MiB | ? (p9) |
| 19 | **BNO** | 416256 | 1536 | **6 MiB** | **/bno (p10)** |
| 20 | UDA | 417792 | 1491456 | ~5.7 GiB | /data (p11) |
| 21 | GPT | 1909248 | 512 | 2 MiB | backup GPT |

Not yet checked against this tablet: `adb shell cat /proc/partitions` (p10 should be 6144 blocks).

## Key Scripts in /system/bin/
- `reset_boot_prop.sh` — mounts/unmounts `/bno/`, resets boot loop counters
- `verify_boot.sh` — watchdog, increments `persist.sys.boot.stuck`, sleeps 90s
- `verify_boot_loop.sh` — increments `persist.sys.boot.loop` counter

None of these set `ro.bno.*` directly — another script/service does, reading from `/bno/`.

## APK Info
- `android:sharedUserId="android.uid.system"` — must be platform-signed, cannot `adb install`
- Patched smali prepared: `DeviceInfoUtil_patched.smali` (local only, not in git: B&O code)
  - Serial hardcoded to the tablet's chip serial
  - `TYPENUM_HERE` and `ITEMNUM_HERE` are placeholders — need real values from BNO partition
- Disassembled APK: `bin/JukeboxApp_smali/` (local only)
- Original APK: `bin/JukeboxApp.apk` (pulled from the tablet; local only)

## What We've Ruled Out
- `adb root` — production build, denied
- `su` binary — not present
- `setprop ro.bno.*` — silently rejected
- `/data/local.prop` — not writable
- `/system/build.prop` edit — /system mounted ro
- `/cache` write — permission denied
- Block device read/write — all root:root
- Recovery shell — no `/system/bin/sh` in recovery ramdisk
- `find` command — not on device
- APK install via `adb install` — sharedUserId=system, platform key required
- Test on Nexus 7 — same platform key issue

## Earlier plan — TWRP via Fastboot
> Superseded: the patched app works without root (Session 2026-11-29); for root/backup, the nvflash route (Session 2026-11-30) needs no bootloader unlock.

The boot menu has "Fastboot Protocol" option — **fastboot DOES detect the device** when selected.

1. Download TWRP for Nexus 7 2012 (`nakasi`) onto Linux server from twrp.me
2. Boot menu → select "Fastboot Protocol"
3. `fastboot boot twrp-nakasi-x.x.x.img` (RAM only, nothing flashed, safe to try)
4. If it boots → `adb shell` gives root
5. With root:
   - `adb shell ls /bno/` — read BNO partition contents
   - `adb shell mount -o remount,rw /system`
   - Either restore BNO partition data OR push patched APK

## When Device is Back Up (Before TWRP attempt)
Run these first — might reveal BNO data without needing root:
```bash
adb shell getprop | grep "ro.bno"
adb shell ls -la /bno/
adb shell mount | grep bno
adb shell grep -r "ro.bno" /system/bin/
```

## Session 2026-11-29: patched app on the original tablet

- Built `VARIANT=moment sh nexus7/build.sh` → `nexus7/out/JukeboxApp-moment.apk` (package `nl.remoment.beomoment`, installs **beside** B&O's original). **Verified on the tablet:** installs, runs, first-time setup completed (Wi-Fi, speaker on the LAN, BeoPortal, a DLNA server), DLNA harvest completed. Screenshot: `screenshots/moment-tablet-first-boot.png`.
- `export_bno_ids.sh` (readable in /system/bin) shows the /bno failure: `touch /bno/serialid` fails ("failure to mount bno partition") → all `ro.bno.*` set to `0`.
- **Flicker before our app:** B&O's home app `com.bang_olufsen.launcher3` (/system/app) has `com.bang_olufsen.beomoment/...FirstTimeSettingActivity` hard-coded; it starts the original, which crashes on serial "0", launcher restarts it → loop. Fix idea: `pm disable com.bang_olufsen.beomoment` + a HOME intent filter in our moment build (not done yet).
- **Wheel:** no wheel input device (only `chipone-ts` touch and `gpio-keys` vol-/vol+/power/wake). Our app's JNI wheel library loads and registers with `/system/bin/fallbackeventobserver` (`android.apps.IFallbackEventObserver`) **successfully**, but no events arrive. Cause: the wheel controller `wheelLPC` (I2C `1-0031`) has **no driver bound**; `/system/bin/updatefw.sh` loads `/system/lib/modules/wheel.ko`, reads `.../1-0031/fw_ver`, gets 0 (expected `ro.bno.expected.wheel.fw`=25) and unloads it again (`runtime.wheel.fw/hw`=0). So the wheel MCU does not answer: hardware/cable/MCU firmware, independent of /bno. `/dev/i2c-*` is root-only; `wheel_update` (flashes wheelfw.bin) needs i2c too.
- **Blinking:** whole screen blinks when idle, stops after a touch. Backlight constant (215), wake locks fine; screenshot bursts show the **app switching pages by itself** (black → Playlists → Now Playing → MoodWheel). Cause not found yet (suspects: phantom touches from the touch controller, orientation sensor).
- Then the tablet went dead (off adb, no reaction): it was **not on the dock** (does not fit with USB connected; battery read 33% / "present=false"); battery reseated; to be charged. Next: charge on the dock, then capture the boot log right after boot (`adb logcat -d`) for EXPORT_WHEEL_PROP / BNO / BNO_FWUPDATE messages, and `adb shell getevent -lt` on `chipone-ts` while it blinks.
- **Camera: yes, a working front camera (verified 2026-11-29).** GalaxyCore GC0313 (VGA 0.3 MP) on I2C `2-0021`, bound to the kernel driver `gc0313` (`/dev/gc0313`, `/dev/tegra_camera`; no `/dev/video*`, because Tegra goes through `nvhost-vi` and the `camera.tegra.so` HAL / `NvOmxCamera`). Android sees it as camera 0. The stock `com.android.camera` (LegacyCamera.apk) opens it and shows a live picture (red cast, probably white balance or no IR filter)(screenshot kept local).
  - What B&O used it for: `/system/app/CameraService.apk` + `.odex` (copied to `device/camera/`) is a bound service (`bno.intent.action.bindCameraService`, AIDL `ICameraService` / `ICameraServiceCallback`) with the package `com.bang_olufsen.proximity_detection`: OpenCV (`libopencv.so`, `libopencv24_tegra.so` in `/system/lib`) frame-change detection on the preview ("picChangeDetector", pauses when "not sufficient light in image"), i.e. **presence detection: someone walks up, the screen wakes**. It refers to `com.bang_olufsen.beomoment.active_object`, which is not in Jukebox 2.2.2 and not in launcher3, so nothing in the shipped software binds it any more (an early feature, dropped).
  - Other sensors on the I2C buses: `ak8975` compass, `pn544` NFC, `isl29023` ambient light, `mpu6050` accelerometer/gyro, `ft5x0x_ts` and `chipone-ts` (touch), `chipone-ts-external` (worth checking: possibly the wood wheel's touch layer), `wheelLPC` (the wheel controller), `bq27541` battery gauge.
  - Density: `ro.sf.lcd_density` = 160, as expected.
  - Battery over USB: `dumpsys battery` says AC and USB both unpowered (47 % → 46 %), and the gauge reports `present: false`; USB does not charge it, only the dock does.
- **Wheel works on the dock (verified 2026-11-29).** With the tablet docked, `wheelLPC` (1-0031) answers: `fw_ver` = 25 (= `ro.bno.expected.wheel.fw`), the kernel logs `WHEEL wheel_event ... key : 89/8a` per step, and our patched Jukebox (`nl.remoment.beomoment`) reacts to the wheel through the `/system/lib` JNI library. So the "no driver bound / fw_ver 0" above was because the tablet was **off the dock** (the wheel MCU is probably powered from the dock), not a hardware fault. Not related to /bno.
- **Shutdowns and the blinking (2026-11-29):** the blinking was B&O's original app (system uid, crashes on the broken /bno) being restarted by launcher3 about once a second. Fixed by making our app the default HOME (`nexus7/README.md`). The screen-off timeout of 1000 ms is set on purpose by Jukebox's `SleepManager` ("Setting screen timeout to: 1000 ms"); the app keeps the screen awake itself.
  - Off the dock the battery runs flat while the gauge keeps reporting ~31 % (`present: false`, 3.42 V): the tablet then dies without warning. Jukebox's own "Battery level critical. Bye-bye!" shutdown (≤ 8 %, unplugged; `OsEventsManager.scheduleSystemShutdown`) never fires because of the stuck gauge.
  - **After such a power loss, /data was wiped** (both sideloaded apps gone, Wi-Fi forgotten, setup from scratch). `/cache` fails to mount several times at every boot (`fs_mgr: Cannot mount ... CAC`). B&O's `/system/bin/format_partition.sh` (boot-loop rescue: `reboot recovery` with FORMAT_CACHE, the second time FORMAT_DATA, written to `/bno/recovery`) and `verify_boot*.sh` / `reset_boot_prop.sh` (counters `persist.sys.boot.stuck/loop`) are the likely path, but `/bno` does not mount, so the exact trigger is unconfirmed (`/cache/recovery/last_log` needs root). **Keep the tablet on the dock.** After a wipe: reinstall both APKs, choose Jukebox → Always as home, redo the setup, `adb tcpip 5555`. `moment-setup.sh` now does all of this except the setup itself.
- **Extras (2026-11-29):** `~/Code/MomentDoom` (doomgeneric, `nl.remoment.doom`) plays Doom with the wheel (turn = turn/menu, play = fire, next = use/select, previous = menu, thumbs = weapon, standby = back home). ReMoment on Moment has a Doom button in Settings > General when it is installed.

## Session 2026-11-30: second wipe, eMMC and the nvflash route

- **Wiped again.** A bad dock contact cut the power, and /data was wiped a second time (only B&O's apps left, Wi-Fi gone). The battery read **level 0**, `present: false`, AC powered, but only because it was **disconnected** at the time (with it connected the gauge shows a percentage; `present: false` is always reported, see above). Without the battery the tablet only runs while the dock contact holds. `moment-setup.sh` (first real run) reinstalled all three APKs and set Jukebox as home (verified). Then the tablet dropped off USB again during `adb tcpip`, probably another power cut. Wi-Fi setup still to redo.
- **Why the dock contact fails:** the tablet's micro-USB port sits where the dock connector has to be lifted out of its place to plug in a cable, so USB + dock together makes the power flaky.
- **Likely cause of the broken /bno:** a power cut while /bno was being written, on worn eMMC. These units are known to fail and most seem to die when the battery gives out. /bno (6 MiB, B&O IDs written at boot by `export_bno_ids.sh`) gets no filesystem check at boot, unlike /data and /cache. `/cache` failing to mount at every boot also points at worn flash. Unconfirmed: check `dmesg` for `EXT4-fs error` (power cut) vs `mmcblk0: error -110` / I/O errors (flash).
- **Earlier on the newer unit (February 2026):**
  - The Vol−/RESET-to-GND firmware reset (the "fix" on the BeoWorld battery thread) did reach recovery, but recovery showed a **grey triangle with a "!"** (B&O's own recovery screen, not the stock green Android; probably no command, or the command failed) and made things worse.
  - Safe mode came up with a "Package not found: OpenCV Manager package was not found! Try to install it?" dialog. That comes from B&O's `CameraService` presence detection (OpenCV; see the camera notes above), not from the boot problem.
  - The theory at the time: the serial is stored in flash that gets lost on a battery swap once the reserve supercapacitor (the "mini battery" on the PCB) has died. eMMC keeps its data without power, so the supercap/coin cell is more likely the RTC backup. The better-supported link is the power cut itself (a write to /bno interrupted), possibly together with the clock reset.
  - Note: B&O's boot-loop rescue (`format_partition.sh`) puts its recovery command in `/bno/recovery`. With /bno broken that command may never arrive, which could explain the "!" screen.
- **IDs for /bno and the patch:**
  - The app needs serial ≥ 8, typenum ≥ 4 and itemnum ≥ 7 characters, and sends them to BeoPortal registration (`RegisterProductOperation`) and the software update check (`GetUpdateOperation`).
  - Type numbers: base (sound heart) **2997**; the tablet probably **2998** (the next number), with 2979 also mentioned. Not yet confirmed from the tablet's sticker.
  - The serial and item number are probably on stickers inside the tablet. They are per unit, so keep them out of the repo: pass them to `patch.py` as `SERIAL` / `TYPENUM` / `ITEMNUM`.
- **B&O service manual v1.4** (local copy only). B&O said on 2026-12-09 that its service manuals are for professional use and not public documentation, so the quotes and procedures taken from it are in `device/service-manual-notes.md` (not in git). In short:
  - Type numbers: the Jukebox tablet is 2979 or 2998 (2998 confirmed on a unit), the SoundHeart 2997.
  - The serial is the 8-digit number on the tablet's label.
  - B&O's dealer software (ServiceTool) writes the serial to a replacement tablet module over Wi-Fi, through the production app.
  - **How production mode is started**, from Jukebox's `ProductionModeManager` and the strings in `Launcher3.odex`:
    1. The gesture (touches, slide up, slide down, volume 360°) sends the broadcast `com.bang_olufsen.launcher3.ENABLE_PRODUCTION`.
    2. launcher3 writes `--update_production=1` (or `=0`) to `/cache/recovery/command` and reboots into recovery.
    3. B&O's recovery switches the mode, probably by writing to /bno.
    4. At boot, launcher3 reads `ro.bno.secure` and starts either `com.bang_olufsen.production_app/com.bang_olufsen.production_app.MainActivity` (action `com.bang_olufsen.production_app.MAIN`) or the Jukebox app.

    With /bno broken, the recovery step cannot work, which may be what the "!" recovery screen was. So: try `am start` on the production app directly, if its activity is exported.
  - `production-app-pull.sh` (read only) collects the production app's APK/odex, `/system/framework` (to deodex), its `dumpsys package`, `getprop`, B&O's boot scripts, `/proc/partitions`, `mount` and `dmesg` into `device/production/` (local only).
  - **Pulled (2026-11-30):** `/system/app/ProductionApp.apk` + `.odex` (odexed: needs baksmali with the pulled framework), Launcher3, the framework and all `/system/bin/*.sh`.
    - `MainActivity` has a `MAIN` intent filter, so it is exported and `am start -n com.bang_olufsen.production_app/.MainActivity` should work. It runs as **system uid** (shared `android.uid.system`) with MASTER_CLEAR, SHUTDOWN, DEVICE_POWER and similar permissions. Other classes: `ProductionIntentReceiver`, `DownloadManager` (software download), `TouchFirmwareBinary`, `IpAndMackAddress`, `SystemPropertyExtractor`.
    - **It does not write /bno.** Its strings only *read* `ro.bno.*` and set `runtime.*` properties: `runtime.configureadb` and `service.adb.tcp.port` ("Starting Adb, port": adb over Wi-Fi for ServiceTool), `runtime.wheelupdate` (wheel firmware update), `runtime.production.swupdate`, `runtime.rftestmode`, `runtime.bno.newtouchfrequency`, `persist.sys.format.cache`. So ServiceTool probably writes the serial over adb, or through B&O's recovery.
    - **Don't start it blind:** it can start a wheel firmware update or a cache format from properties. Read the deodexed `onCreate` first.
  - **What /bno is** (from `export_bno_ids.sh` and `icn83xx_version_update.sh`): an **ext4** filesystem on `/dev/block/platform/sdhci-tegra.3/by-name/BNO` (p10, 6 MiB) holding one-line text files: `serialid`, `productid`, `typenum`, `itemnum`, `repairs`, `pcb`, `secure`, `countryregion`, `adbPort`, `touchfrequency` (and `recovery`, B&O's boot-loop command). At boot, if `touch /bno/serialid` fails, every `ro.bno.*` becomes 0 (what we see now: serialid/typenum/itemnum = 0, secure = 1). With `secure` = 0 the script sets `service.adb.root 1`. It also sets the hostname `BeoSound-Moment-<serial>-JB`.
    - **So the repair is simple once we have root:** back up p10, `mke2fs -t ext4` it (if it won't mount or `e2fsck` can't fix it), write the files (`serialid` from the label, `typenum`, `itemnum`; the rest can be left to the script's defaults), reboot. Then B&O's own app should start normally.
    - Root is the blocker: shell adb can't read `/bno`, `/cache/recovery` or `init.*.rc`, and `dmesg` came back empty. Routes: nvflash (read p10 out, and write a fixed image built on the Mac), or a patched boot image.
  - **Scripts ready (2026-12-01), see `nvflash/README.md`:** `moment-nvflash.sh` (getbct, boot, table, full backup; read only), `bno-build.sh` (6 MiB ext4 image with serialid/typenum/itemnum/secure=1/countryregion, no touchfrequency or recovery; tested with e2fsck), `bno-write.sh` (writes BNO only, after checks and a typed confirmation, then reads back). Needs x86 Linux, a charged battery, and is untested on a Moment.
  - **A healthy /bno, from another owner's unit (2026-12-04):** all ten files present, values with a trailing newline (`serialid` 9 bytes), mode 600 except `secure` (644), `lost+found` from the factory (2013), every file dated 2000-01-01 00:04. The date is because `export_bno_ids.sh` `touch`es every file at every boot: a metadata write to /bno on every start. Type number **2998** confirmed. `touchfrequency` is `/firmware/ICN8305-85K.bin`, `adbPort` 5555.
    - **With /bno broken, the touch firmware is reflashed at every boot:** `touchfrequency` falls back to `icn83xx.bin`, and `icn83xx_version_update.sh` then force-flashes the 85K firmware (version +1) and tries to save that to /bno, which fails, so it repeats on the next boot. `bno-build.sh` now writes the 85K value, so a rebuilt /bno skips both the flash and the write.
  - **Blinking on 2026-11-30 21:53:** our app's process died without a Java crash ("app died, no saved state", no "Force finishing"), so a native crash or the low-memory killer; launcher3 then started B&O's app in a loop because the /data wipe had removed our app's "Always" home setting. Fixed by setting home again; cause of the death needs root (tombstones, dmesg). Logs: `device/logs/`.
  - **Next:** deodex the production app (needs `tools/baksmali-2.5.2.jar`) to confirm what `MainActivity` does on start, then decide between `am start` and fixing /bno directly through nvflash.
- **Questions for a B&O service technician** (asked; B&O's answer of 2026-12-09 is at the end of this file):
  1. **ServiceTool:** does the current ServiceTool still support the BeoSound Moment Jukebox, including its serial number setting? Can B&O, or a dealer, write the serial (known, from the label)? Does that still work when the factory-data partition is corrupt, or does ServiceTool also format or rebuild it?
  2. **Module 999:** are spare tablet modules still available (a new one comes with serial 00000000)? Is there a factory image or reflash procedure for the Jukebox, like the SoundHeart's USB `sfupdate`?
  3. **Known fault:** do they know the "logo, then flickering" loop after the battery runs flat or is swapped? What was the official repair? Does the reserve supercap or mini battery on the PCB matter, and what does it back up?
  4. **Type numbers:** what is the difference between Jukebox type 2979 and 2998? Does the type number also have to be written to the device, or only the serial?
  5. **Background:** which company built the tablet and its software (build `eng.bogo.20170425`)? Is there documentation for `com.bang_olufsen.production_app` and how ServiceTool talks to it?
  - Batteries: replacements are easy to get, so no need to ask about them.
- **Older unit:** only boots into Tegra 3 APX (emergency) mode; it killed two batteries. In 2024 [tofurky/tegra30_debrick](https://github.com/tofurky/tegra30_debrick) (boot ROM exploit + nvflash v1.13) got in:
  ```
  chip uid: 0x0000…(redacted)   chip id: 0x30 major 1 minor 3   sku 0x83
  sbk burned: false   dk burned: false   jtag: enabled   boot device: emmc
  retrieving bct into: BCT_READBACK_N7.BIN   ← hung here
  ```
  dmesg showed APX disconnecting/reconnecting with `device descriptor read/64, error -71` on xhci: a flaky USB link, so the hang may not mean dead flash. Next time use a USB 2 port or powered USB 2 hub and a solid cable.
- **What the unburned SBK opens up for the newer (working) unit** (confirm `sbk burned: false` on it first):
  1. **Full backup first**, read only: `nvflash --read <id> <file>` for every partition in the table above, at least BNO (19), LNX (12), SOS (10), APP (13), BCT/PT/EBT. Do it off the dock, on a (new) battery, with a stable USB link.
     **Never** use tegra30_debrick's `utils/flash.cfg` for `--create` or writes: it is the Nexus 7 layout and would overwrite the B&O partitions.
  2. Then optionally a patched LNX boot image: `ro.secure=0` (root adb) and `service.adb.tcp.port=5555` (Wi-Fi adb survives reboots), which gives root access to `/bno`, `/cache/recovery/last_log` and the raw block devices without USB.
  3. The older unit's eMMC can be compared/restored from the newer unit's images (keep per-device /bno data apart).
- **Plan:** new battery for the newer unit and a more stable USB connection (thin right-angle / flex micro-USB lead). Then: `cat /proc/partitions` and `dmesg` checks, a read-only nvflash dump script for the Moment table.

## Session 2026-12-04: another owner's restarting unit (logs in `device/`, not in git)

- **Symptom:** the logo comes back over and over (the "restarting" case in GUIDE.md), on a different owner's unit. Logs: `last_kmsg` (6 boots), logcat, shell `id`/`dumpsys battery`/`dmesg` captured in a loop during the adb window.
- **Cause: a corrupted /data, not power.** Every boot ends at about 14.7 s in the same place:
  `EXT4-fs error (device mmcblk0p11): ext4_mb_generate_buddy:738: group 16, 26103 blocks in bitmap, 26085 in gd` → `Aborting journal` → `journal commit I/O error` → `Kernel panic - not syncing: EXT4-fs (device mmcblk0p11): panic forced after error` → `Rebooting in 10 seconds`. The trigger is an unlink (`sys_unlink` → `ext4_evict_inode` → `ext4_free_blocks`) early in Android startup.
  - p11 (UDA, /data) and p5 (CAC) are mounted `errors=panic` (with `journal_async_commit,data=writeback,nodelalloc`), so any ext4 error is a kernel panic.
  - **Why it never heals (likely):** the panic comes right after the journal abort, so the error flag probably never reaches disk; the boot-time check sees a clean fs and mounts it again. B&O's boot-loop rescue (`persist.sys.boot.*` counters, `format_partition.sh`) keeps its state on /data and never runs.
- **His /bno is healthy:** p10 mounts ("mounting unchecked fs" warning only) and the BNO scripts reach "BNO properties settings : complete". So not the flickering fault.
- **Battery gauge absent:** `bq27541_probe: no battery present(-121)` (I2C error, in all 6 boots) and every `BatteryService ... Path not found`. He has a **new battery**. Ours, also new, gave odd readings at first (0 %, then 50 %), but its gauge *answered*; his doesn't answer at all. Likely a new pack so flat that its protection circuit has switched it off (the gauge is powered by the pack), or a connector not fully seated. Either way the tablet runs on dock power alone. The panic itself is not a power problem: the same block counts (26103 vs 26085) in every boot are on-disk state. He had problems before the swap (Remko, 2026-12-04), so the damage probably dates from the old battery failing; that fits B&O's rescue having already fired once (see the boot-loop counter below). The swap may have added a power cut, but it is not the origin.
- Same as ours, and harmless: `/cache` (CAC) fails to mount repeatedly; `klogctl: Operation not permitted` for shell `dmesg`. `/proc/last_kmsg` *is* readable as shell, and adb is up (~9.4 s) before the panic.
- **Fix, in order of risk:** (1) `fastboot erase userdata` (or `UDA`) from the boot menu's Fastboot Protocol: may be refused by the locked bootloader, harmless to try; (2) B&O recovery from the boot menu (formats partitions, which is the goal here; may show the "!" screen); (3) nvflash: back up with `WITH_UDA=1`, write a fresh ext4 image to UDA only (needs a `uda-write.sh` like `bno-write.sh`; not written yet). Plus a new battery.
- **His recovery partition (SOS) is intact, checked by the system itself:** every boot logs `I/recovery: Recovery image already installed`. That is `/system/etc/install-recovery.sh` (service `flash_recovery`, runs as root): `applypatch -c EMMC:.../by-name/SOS:5586944:<sha1>`, i.e. a SHA1 check of SOS against the build. On a mismatch it rebuilds SOS from LNX + `/system/recovery-from-boot.p` (present on our unit, 292186 bytes). So any unit that reaches early Android has a verified, or freshly rebuilt, recovery, ours included. On ours `init.svc.flash_recovery` = stopped (ran); the log line had rolled out of the buffer. Check on a boot: `adb logcat -d | grep "I/recovery"`.
- **B&O's rescue did fire once on his unit:** `verify_boot_loop.sh` logs `persist.sys.boot.loop` = 1 at every boot, and only `format_partition.sh` sets it to 1. It increments to 2 each boot, but the write to /data is lost in the panic, so it reads 1 again. Since boot never completes, `reset_boot_prop.sh` never deletes `/bno/recovery`, so that file probably still holds `FORMAT_CACHE` (first trigger) or `FORMAT_DATA`. Booting recovery would run that: FORMAT_DATA fixes him, FORMAT_CACHE does nothing useful. Unreadable as shell (mode 600).
- `adb reboot recovery` works for the shell user within the ~5 s adb window (`adb wait-for-device reboot recovery`), equivalent to the boot menu's Recovery.
- **GUIDE.md updated:** "The restarting tablet" now separates power from a damaged /data, with the `last_kmsg` check and the wipe steps.
- **New battery in the newer (working) unit, 2026-12-04:** charged on the dock from about 3.77 V at roughly 1.1 A, to "Full" at 4.19 V (20:45). The pack's gauge read 0%, then 50% (uncalibrated, cycle count 0), then 100% / 33.8 Wh once full; trust voltage and current over the percentage on a new pack. After the swap wiped /data, `moment-setup.sh` restored the apps, and the tablet then ran **5 hours without a reboot or flicker** (uptime 18104 s) with our Jukebox as home. Next: move this battery to the APX unit for the nvflash backup.
- **The old battery in this unit was already a replacement:** it has the same sticker as the new pack, down to the same serial (Remko, 2026-12-04). So a previous owner already swapped it, and these replacement packs carry a copied label. A battery's serial says nothing about its age or origin, and this unit's /bno may have been corrupted around that earlier swap.
- **Crash-loop guard, tested 2026-12-04:** our Jukebox is the preferred HOME ("Always"), but **launcher3 stayed alive from boot** with its activity under ours. When our app died at 21:08 (no Java crash; it was in its Settings), launcher3 came to the front and restarted B&O's app once a second for 3 minutes. Fix: `am force-stop com.bang_olufsen.launcher3` after setting home. Then the stack holds only our app.
  - Test: `am force-stop nl.remoment.beomoment` made Android ask for HOME about 2800 times in a row (a force-stopped home package on 4.1). The Watchdog killed system_server (a runtime restart: boot animation, uptime kept). It came back on **our** app, launcher3 and B&O's app stayed down, and `persist.sys.boot.loop/stuck` stayed 0, so B&O's rescue didn't fire. Don't test with force-stop again: `kill` the process instead.
  - Found on the way: the Moment variant asks for playlist collages from `content://com.bang_olufsen.beomoment.image/sliced` (B&O's authority, not exported to us), so those images fail with a SecurityException. Somewhere a URI string still carries the old authority: patch it.
- **2026-12-05, the other owner tried recovery** (`adb wait-for-device reboot recovery`): grey triangle with "!", `adb devices` showed the unit in `recovery` state, then it rebooted by itself into the same panic loop. So recovery runs (it isn't damaged) but did not wipe /data. Likely: `/bno/recovery` holds `FORMAT_CACHE` (or nothing B&O's recovery acts on), and `/cache/recovery/command` is unreadable because CAC doesn't mount. The rescue can't fire a second time to write `FORMAT_DATA`: `verify_boot.sh` only acts after its 90 s sleep, and the panic comes at ~15 s.
  - Next: recovery's adbd answers `adb pull` (the sync service needs no shell), so `adb wait-for-recovery pull /tmp/recovery.log` during that window should show what it read and why it stopped. Then decide between fastboot erase (if not yet tried) and nvflash `uda-write.sh`.
  - The Moment has no buttons (solder pads only), so everything goes over adb: `adb wait-for-device reboot bootloader` should land in fastboot (untested on a Moment: on Tegra 3 it usually skips the menu). GUIDE.md step 1 now uses that.
- **2026-12-08, the other owner, recovery log:** `adb pull /tmp/recovery.log` in recovery state → `remote Permission denied`. So recovery's adbd does serve sync (pull) without a shell, but **not as root** (secure build in recovery too). Root-only files (`/tmp/recovery.log`, `/bno/recovery`, `/cache/recovery/*`) stay out of reach from recovery. Fastboot erase (step 1) is next; after that, nvflash.
- **Format rather than erase (2026-12-08):** `fastboot format userdata` builds an ext4 image on the computer and flashes it; `erase` leaves UDA blank, and 4.1 doesn't mkfs /data itself (with Nexus 7-style `encryptable` in the fstab, an unmountable /data likely gives CryptKeeper's "Encryption unsuccessful" screen; unverified, `fstab.bot7` is unreadable as shell). Current platform-tools (fastboot 37.0.1) ship a `mke2fs.conf` with ext4 = `has_journal,extent,huge_file,dir_nlink,extra_isize,uninit_bg`: no `metadata_csum`/`64bit`, so a 3.1 kernel can mount it. Format needs `getvar partition-type/size:userdata` from the bootloader (else `format:ext4`), and a locked bootloader may refuse both.
- **Fastboot partition name:** on the Moment the data partition is `UDA`; `userdata` works only if B&O's bootloader keeps the Nexus 7 name mapping (unverified). Check first with `fastboot getvar partition-size:userdata` (or `UDA`): UDA is 1491456 × 4 KiB = `0x16c200000` (5826 MiB); BNO would be `0x600000`.
- **2026-12-08 evening, other owner, fastboot result:** `adb reboot bootloader` lands in fastboot ✅: the screen shows the Nexus 7-style fastboot menu (Bootloader / Continue / Reboot-bootloader / Reboot / Poweroff, "Press <Power Key> to select, <Volume Up> or <Volume Down> for selection move"), and fastboot commands work over USB while it's shown, so no buttons are needed. No Recovery or forced-recovery entry in it. `getvar partition-size:userdata` = `0x000000016c200000` (= UDA, so B&O's bootloader keeps the Nexus 7 name mapping) and `partition-type:userdata` = `ext4`. `fastboot format userdata` built the image (mke2fs 1.47.2, 1491456 4k blocks, sparse 4516 KB) but the download was refused: `FAILED (remote: 'Bootloader is locked.')`. So the locked bootloader refuses writes. Left: `fastboot erase userdata` (probably refused too), then nvflash: APX entry without buttons (try `adb reboot forced-recovery`, which Tegra kernels map to the RCM bit in PMC scratch0; unverified on this kernel), x86 Linux, a battery that answers, and a `uda-write.sh` that writes a full-size ext4 image to UDA only.
- **2026-12-08, other owner: `fastboot erase userdata` → `OKAY [0.038s]`.** The locked bootloader refuses `format` (a download/flash) but allows `erase`. 38 ms for 5.7 GiB means a discard/trim or only the start of the partition, not a full overwrite: if the backup superblocks survive, the boot-time e2fsck might find the old filesystem again. Next: `fastboot reboot`, then watch what Android does with UDA (setup screen, CryptKeeper "Encryption unsuccessful", or a loop without the ext4 panic), and grab logcat/last_kmsg in the longer adb window.
- **2026-12-08 logs after the erase (`device/tom/*-8-12.txt`): the erase did nothing.** UDA still mounts with journal replay (`EXT4-fs (mmcblk0p11): recovery complete`, 6.46 s) and panics on the identical `group 16, 26103 blocks in bitmap, 26085 in gd` at 14.7 s. The locked bootloader answers `OKAY` to `erase userdata` without erasing (or the eMMC ignored it). So fastboot can't change UDA; nvflash (APX) is the remaining write route. `persist.sys.boot.loop` = 2 now.
  - Battery: `no battery present` (6× on 2026-12-04) is gone, so the gauge now answers.
- **The `/cache` mount errors are harmless (correction).** CAC mounts fine at 6.41 s (`mmcblk0p5: recovery complete`, `mounted filesystem`), together with UDA. The 99 `fs_mgr: Cannot mount filesystem ... CAC at /cache` lines up to 8.5 s are later `mount_all` retries on an already-mounted CAC; our working unit logs the same and has /cache mounted. So the earlier guess that recovery's "!" came from an unreadable /cache is unlikely: more likely recovery found no command, or only `FORMAT_CACHE`.
- **What triggers the panic (other owner):** in all three boots of the 2026-12-04 logcat, the last line before the panic is `I/UsageStats: Deleting usage file : usage-20241122` (system_server, right after "Activity Manager"). AOSP 4.1 `UsageStatsService.readStatsFromFile()`: when today's file `usage-<yyyyMMdd>` doesn't exist, `checkFileLimitFLOCK()` deletes the oldest files beyond 5, then creates today's. The RTC restarts at 2000-01-01 (no network time ever arrives), so today's file never exists, the same oldest file is deleted at every boot, its blocks are in group 16 → `ext4_free_blocks` → panic. Avoiding it needs the clock set to a date that has a usage file (shell can't set time: no CAP_SYS_TIME) or root on /data. `fastboot boot` is out too: the lock refuses any download (`Sending ... FAILED (remote: 'Bootloader is locked.')`). Even without this delete, any later free or allocation in group 16 would panic the same way.
- **Ideas for the other owner's unit, all UNTESTED (2026-12-08):** UDA can't be changed from fastboot (`erase` is a no-op, `format` refused), so these come before nvflash, cheapest first.
  - **1. MASTER_CLEAR broadcast:** `adb wait-for-device shell am broadcast -a android.intent.action.MASTER_CLEAR`, sent inside the ~15 s adb window before the panic (~14.7 s). The system itself writes `--wipe_data` to `/cache/recovery/command` and reboots into recovery, which a shell can't do (`recovery --wipe_data` doesn't exist outside the recovery ramdisk, and `/cache/recovery/command` isn't writable). The receiver is permission-gated: a `SecurityException` means the shell lacks it (harmless). Even if accepted, B&O's recovery must honour `--wipe_data` (it didn't wipe on 2026-12-05, but that run had no command file). Wipes /data (and probably /cache); check `ro.bno.*` afterwards.
  - **2. `fastboot oem unlock`:** on our unit it wiped userdata/cache itself (inside the bootloader, so the lock doesn't gate it) and still failed to unlock. It may do the real wipe that `erase` did not. Costs the owner's /data; might wait for an on-screen Volume/Power confirm he can't give (no buttons). Our own unit stays "do not retry".
  - **3. Recovery menu via the solder pads:** short power/volume pads while recovery shows the "!". Only works if B&O's recovery has a menu (it may be trimmed and just reboot); then the broadcast in 1 is the only way to drive it. Needs the pad layout first. **Probably a dead end (Remko, 2026-12-08):** the forum posts only give key combos to enter recovery and then say it starts automatically, so B&O's recovery is likely a trimmed automatic rescue with no menu; it acts on files (`/bno/recovery`, maybe `/cache/recovery/command`), which makes idea 1 the only way to feed it a wipe. **Reading the "!" (Remko):** on the other owner's unit the screen is a grey triangle with a "!" (no Android robot), so it is B&O's own recovery UI, not stock, and stock meanings don't apply. Remko remembers reading that it should show a spinning circle while it works, so the "!" would be an error or "nothing to do" state (unconfirmed). If so, recovery found no command or failed before starting, not a wipe it refused. With idea 1 a spinner would mean it worked; a "!" again would point at recovery not reading `/cache/recovery/command` (its own fstab, unreadable `recovery.log`).
  - **4. nvflash (APX):** back up everything including UDA (`WITH_UDA=1`), then `e2fsck -fy` the UDA copy on Linux to repair group 16 and keep the owner's data; write the repaired (or a fresh blank ext4) image to UDA only. Open: APX entry without buttons (`adb reboot forced-recovery` unverified, else the APX pad to ground at power-on).
  - **Dodging the trigger instead:** a valid RTC date early in boot would skip the `usage-20241122` delete, but any later free in group 16 panics too, and the shell can't set time. Not reliable.
  - **Last resort:** read the eMMC directly (ISP/desolder).
- **2026-12-09, Tom tried the recovery menu through his soldered wires (idea 3, TESTED).** On the "!" screen (grey triangle), **Vol+ shows a stock-style menu**: "Android system recovery <3e>", Volume up/down to move, power to select: *reboot system now / apply update from ADB / wipe data/factory reset / wipe cache partition*. So B&O's recovery is **not** trimmed (earlier guess in idea 3 was wrong); the "!" is its "no command" screen, as in stock. He ran *wipe data/factory reset* and *wipe cache partition*; both reported complete (yellow text: formatting /data, data wipe complete, cache wipe complete), then the tablet came back to **the same boot loop**.
  - Reading: a wipe that says "complete" but changes nothing is the same as `fastboot erase userdata` (OKAY, no effect). Either the panic is not the old filesystem (but the log pointed at group 16 of UDA), or **writes to UDA do not stick** (eMMC read-only after wear, or a discard that is ignored). If writes don't stick, nvflash won't help either. **Check first:** logs of a boot *after* the recovery wipe: is it still `26103 blocks in bitmap, 26085 in gd` at ~14.7 s with journal `recovery complete`? A fresh mkfs would show a different count, no journal replay, and no `usage-20241122` delete. Also ask for a photo or the exact text of the wipe screen (any `E:` line).
  - Open lead, UNTESTED: **"apply update from ADB"** is now reachable. `adb sideload` runs in recovery without a shell. Recovery 3e only accepts zips signed with a key in its `/res/keys`; the build is `eng.*` so it may be the AOSP test key (never checked: `ro.build.tags` is not in the log; read it from the working unit). A zip signed with the test key would run `update-binary` as root in recovery and could write or `dd` single partitions. A wrong signature is rejected ("signature verification failed") and does no harm.
  - Idea 1 (MASTER_CLEAR) is now low value: the same recovery wipe has been done by hand.
- **How to open the recovery menu (Tom, 2026-12-09, with soldered +/- and power wires):** (a) hold Vol+ during a reboot to get the "!" screen; (b) on the "!", hold power for 1-2 s, press Vol+ briefly, release power: the menu shows. Then Vol+/- to move, power to select. He got in several times, so it's repeatable now. The forum posts about pressing Vol+/- "many times, randomly" describe this. Still open: whether Vol- at startup gives the boot menu (Fastboot Protocol / Recovery) or the same screens, and what a *second* wipe shows.
- **2026-12-09, logs after Tom's recovery wipe (`device/tom/*2.txt`, 12:00): identical to before.** `last_kmsg2`: UDA (`mmcblk0p11`) still mounts with `recovery complete` (6.47 s) and panics on the same `group 16, 26103 blocks in bitmap, 26085 in gd` at 14.95 s (was 14.68 s). A real `mke2fs` would give a new filesystem: no journal to replay and a different block count. The screen showed the full wipe text and nothing else (no `E:` line), and the kernel logs no mmc/I/O error (eMMC: Samsung `SEM08G`, 7.28 GiB, ext4 ordered/writeback with `errors=panic`).
  - **So three different wipes (fastboot erase, recovery data wipe, recovery cache wipe) all "succeed" without changing the disk.** Hypotheses, in order: (1) UDA's eMMC no longer persists writes/discards (read-only after wear, silent); (2) recovery's `/data` entry points at another node than `mmcblk0p11` (unlikely, same fstab family); (3) the format runs but only touches a small region (a lazy mke2fs that leaves old group 16 data), unlikely given the journal replay.
  - **Consequence for nvflash:** it may not write either. Before investing in the repair image, test write-back on a small, backed-up partition: read it, write the same bytes, read again, compare. If the read-back is unchanged *and* a changed test write doesn't stick, the eMMC is read-only and no software route can fix UDA; the remaining options are a new/replaced eMMC or running without UDA (not possible here). nvflash can also read the `mmcblk0boot0/1` and check the eMMC's write-protect/EXT_CSD state.
- **2026-12-09 13:19, Tom's write test: CORRECTS the "writes don't stick" reading above.** `df /data` = 5G size, **248M used**, 5G free; `ls -la /data/local/tmp` empty; `echo test > /data/local/tmp/wt; sync` worked, and the file's clock reads `2000-01-01 01:39`. 248M used is what an *empty* fresh ext4 of 5.7 GiB costs (journal ~128M + inode tables ~100M), so **the recovery data wipe did format /data** and writes do land. The kernel clock restarts at 2000 each boot, so `01:39` suggests the tablet has been **up about 1 h 39 min** (not rebooting every 15 s). The `*2` logs from 12:00 may therefore predate the wipe taking effect, or the identical `26103/26085` numbers are a deterministic result on a fresh fs (to check). Needed: `adb shell cat /proc/uptime`, what the screen shows now (setup wizard?), and a fresh `last_kmsg` only if it reboots again. Hypothesis (1) "eMMC drops writes" is dropped unless the loop returns.
- **2026-12-09 13:40, Tom's write test, second run: reverts the entry above ("wipe worked") and returns to "writes don't stick".** `wt` is written and listed straight after `sync` (01:39, then 01:40 on the second try), but **after the reboot it is gone** and `/data/local/tmp` is empty again, although `sync` had committed it well before the panic (~14.7 s). The `01:39`→`01:40` clock is also not uptime (two boots one minute apart): the RTC keeps counting from its last reset, so my "up 1 h 39" reading was wrong; the tablet is still rebooting.
  - What fits: the eMMC (or its FTL) accepts writes and reads them back until the next reset, then reverts: a worn/read-only-in-practice device. It also explains why `recovery complete` (journal replay) shows at every boot: the replay's own writes, and the superblock's "clean" flag, are lost too. And the 248M used on `/data` is then the *old* filesystem (not a fresh mkfs), so the recovery wipe did not stick either.
  - Caveat: a write that lands just before the panic could be lost without the media being at fault; the journal abort is at 14.7 s and the `sync` came earlier, so this is unlikely but not proven.
  - Next test, which settles it: nvflash write-and-read-back on the disposable CAC partition after a full backup (see above). nvflash writes through the Tegra bootloader's own SDMMC driver, so if it also reverts after a power cycle, no software route fixes this eMMC.
- **2026-12-09, build signing of the working unit (read over adb Wi-Fi, no changes):** `ro.build.tags=release-keys`, `ro.build.type=user`, fingerprint `BangOlufsen/bot7_mini/bot7_mini:4.1.2/JZO54K/eng.bogo.20170425.130015:user/release-keys` (the `eng.` is only the version string). So recovery's "apply update from ADB" most likely checks B&O's own release key: an AOSP test-key zip would be rejected ("signature verification failed", harmless). The signed-zip lead is **unlikely** unless recovery's `/res/keys` turns out to hold the test key.
  - Odd: the same unit reports `ro.secure=0` and `ro.debuggable=1`, yet `adb shell id` is `uid=2000(shell)` and `adb root` was denied earlier. The properties disagree with adbd's behaviour; not investigated.
  - **Standing permission (Remko, 2026-12-09):** if we ever get root on a unit, everything that was a dead end only because of missing root may be tried again (reads first, single backed-up partitions only, as always).
- **B&O's answer, 2026-12-09** (customer service, passing on their Technical Department's replies to the questions sent):
  1. Restoring the serial / ServiceTool: contact an authorised B&O technician.
  2. Factory image or advice for a tablet that only starts in APX mode: "change the Jukebox screen", i.e. replace the tablet. No image or procedure.
  3. The loop after a flat battery, and the backup battery or supercapacitor: contact an authorised technician.
  4. The GitHub repo and the service manual: the manuals are for professional use only and are not public documentation; B&O gives no guidance on reproducing, quoting or distributing them. They asked for no changes to the repo.
  - Reading: no help from B&O beyond the dealer network, and no permission to quote the manual. So the manual's quotes, procedures and page references were taken out of the tracked files (`PROGRESS.md`, `index.html`) and kept locally in `device/service-manual-notes.md`. Facts that we also found on the units (type 2998, the 8-digit label serial, the /bno layout) stay. The first commit (`ee5b976`) still contains the quotes in the public history.
  - Possible next step: ask a B&O store whether any dealer still runs ServiceTool for the Moment.
- **2026-12-09, Tom: a second boot-menu combo found.** Vol+ and Vol− held together (not the single-key combo used before) gives a richer menu: *Boot Normally / Fastboot Protocol / Recovery Kernel / Recovery / **Forced Recovery***. "Forced Recovery" is very likely the real APX/RCM entry (the PMC-scratch0 bit the boot ROM checks before any bootloader runs), matching the untested `adb reboot forced-recovery` idea already logged above — a solder-free route into APX, if confirmed. **To test:** select it, then check the Mac for `0955:7330` (`lsusb`/`system_profiler SPUSBDataType`/`ioreg -p IOUSB -l`). Tom separately reached the plain Nexus 7-style fastboot menu (Bootloader/Continue/Reboot-bootloader/Reboot/Poweroff) from a different path; not yet confirmed which of the new menu's entries leads there.
- **2026-12-09, Gemini's "format CAC/UDA" suggestions (Tom, via a forum "cyber" conversation): tried, and mostly wrong.**
  - `adb shell mke2fs ... /dev/block/mmcblk0p5` needs root to write a raw block device as this shell user (already a known dead end: "`/cache` write — permission denied"); Tom also can't type it inside the ~15s window before the panic, same problem as always.
  - `fastboot format:ext4 CAC` failed before it could even try: `CAC type is , but ext4 was requested` / `Couldn't parse partition size '0x'`. The bootloader doesn't know a partition called `CAC`; only its Nexus 7-style alias (as with `userdata` for UDA) might work — untested whether `cache` does. **Even if the name is fixed, this still has to get past the same wall already hit:** `fastboot format userdata` was `FAILED (remote: 'Bootloader is locked.')`, and nothing suggests cache is treated differently.
  - **The "flash a 512 MiB UDA image to dodge group 16" idea is already contradicted by our own data.** Group 16 starts around 2 GiB into UDA (ext4 default ~128 MiB/group × 16), so a 512 MiB filesystem would never reach it — *if* the fault were a spatially localized bad block. But Tom's own 2026-12-09 test wrote a file to `/data/local/tmp` (near the very start of the partition, nowhere near group 16) and it still reverted after reboot. The revert isn't localized to group 16; it looks like nothing written to this eMMC survives a reset, anywhere. A smaller image doesn't route around that.
  - Gemini's claim that "CAC is fixed, because boot reached 14.95s" doesn't hold up: the panic was already at 14.68-14.95s before any of today's attempts (2026-12-08 logs), so the timing is not new evidence of anything changing.
  - **Net effect:** none of this changes the open question. The nvflash CAC write-back test (`nvflash/cac-writetest.sh`, already written) remains the one test that can actually tell a failing eMMC apart from a filesystem/recovery-specific issue, because it writes and reads back outside Android/ext4 entirely, across a real power cycle.
- **2026-12-09, a UART header near the eMMC (Remko, found on both his units, so likely on all of them):** 4 pads labelled `VCC / TX / RX / GND`, next to a `SanDisk SDIN7DP2-8G` eMMC (a different vendor/part than the `Samsung SEM08G` logged from the other owner's unit's kernel log — eMMC part may differ unit to unit, or by production run). Not part of the eMMC's own interface (eMMC talks MMC bus, not UART); almost certainly the Tegra 3's debug/console UART, broken out near memory as is common on this class of board.
  - **Why it matters:** likely streams boot ROM/bootloader/kernel console output, possibly more verbose than `last_kmsg`/logcat, maybe with its own prompt before Linux starts. Could show why a write doesn't stick, or boot-ROM/BCT-level messages APX doesn't expose.
  - **How, safely (UNTESTED):** 3.3V TTL, not RS-232 — use a 3.3V USB-to-TTL adapter. Wire RX/TX crossed (adapter TX → board RX, adapter RX ← board TX) and GND; leave VCC disconnected unless the adapter needs a level reference and the board is otherwise unpowered — don't power the board from it. Try 115200 baud first, then 921600, 57600. Read-only (just listening), so low risk; the thing to get right is the wiring, not the data.
- **2026-12-10, Tom: a clean reboot reverts writes too, not just the panic (confirms and sharpens the eMMC theory).** Wrote two files, force-synced, one read back fine; after a plain `adb reboot` (no crash, no panic involved) both were gone, `/data/local/tmp`'s own timestamp was back to **2024-04-05 11:07**, and the filesystem's write counter was back at its usual starting figure — same as every boot. So the revert is not caused by the journal abort or the panic (a clean reboot has neither); the storage itself returns to a state frozen at that one date on every reset, panic or not.
  - **Best-fitting explanation:** a worn eMMC whose controller silently drops the flush/commit of its own write cache. The kernel's `sync` returns success and a same-session read sees the new data (served from the cache), but the physical NAND is never actually updated; on any reset the volatile cache is lost and the device serves back the last write that *did* commit — apparently 5 April 2024, 11:07 on this unit, maybe a factory or prior-owner reset. This fits everything seen so far (fastboot erase, two recovery wipes, a plain file write, all "succeeding" and reverting) and doesn't need a localized bad block.
  - Confirms: the nvflash CAC write-back test is still the right next step, because it's the one test that bypasses Android's filesystem layer and the kernel's view of `sync` entirely, and will show plainly whether the eMMC's own commit is the failure.
- **2026-12-10, Tom's friend raised B&O's GPL obligations.** The kernel (`3.1.10`) and other GPL components on this tablet carry source-disclosure obligations on B&O/whoever built the image, separate from anything they owe for support. Worth a careful look (what's actually GPL vs proprietary B&O code, whether a written offer for source was ever included with the product) before asking B&O for anything on that basis — not yet researched.
- **2026-12-11/12, Tom: APX confirmed on the other owner's unit (tegrarcm, not tegra30_debrick).** `lsusb` shows `0955:7330`, tegrarcm's miniloader was accepted, and it read back `tablet.bct` (6128 bytes, matches a Tegra 3 BCT and his earlier `bct_dump` output line for line). Chip ECID `0x015d8ebb34041806`. Confirms (independently, via a different tool) what the project already assumed: no secure boot key burned, so no exploit is needed, same as this repo's `nvflash/` scripts already assume.
  - **Before going further (Remko, flagged to Tom's agent):** his next step is a custom-built helper payload (ported from NVIDIA's "Beaver" reference board, matched only by sharing the same two power-chip part numbers, TPS65911 + TPS62366A) that programs PMIC voltages and brings up DRAM to expose the chip as a USB disk. Sharing power-chip part numbers does not mean sharing the same configured output voltages (board straps differ); a wrong voltage applied to the CPU core or DRAM, even briefly, risks real hardware damage, not just a failed read. **The BCT he already has should state this exact board's own intended voltage configuration** — check the payload's hardcoded values against that before running it, rather than trusting a reference-board guess. Also treat "the chip ID matches the serial number" skeptically: Tegra ECID and a product's printed serial are normally unrelated numbering schemes; worth checking against the physical label rather than taking as confirmed.
  - **Simpler alternative to suggest:** this repo's own `nvflash/moment-nvflash.sh` (tegra30_debrick's `fusee-launcher` + its RAM-only, years-tested Nexus 7 "grouper" bootloader) should do the same read-only BCT/partition-table/backup, with nothing custom-built or voltage-guessed. Worth trying that path for the actual dump instead of the bespoke payload, now that APX and the BCT read are both confirmed working on this unit.
- **2026-12-12, checked (web search): does tegra30_debrick's `bootloader-grouper-4.23.img` match this board's power chips?** Partly. The main PMIC, a TI TPS65911 at I2C 0x2d, is the same on Nexus 7 2012 (grouper), Cardhu, Beaver and this tablet (Tom's find) — most of the board's power sequencing goes through it, driven by the BCT, and `moment-nvflash.sh boot` already passes this tablet's own dumped BCT (`BCT_moment.bin`), not Nexus 7's. **But the secondary CPU-core buck converter differs:** grouper's own U-Boot source programs a TPS62361B at I2C 0x60; this tablet has a TPS62366A (a related but different TI part). That path isn't covered by the BCT substitution — if `bootloader-grouper-4.23.img`'s compiled code writes directly to TPS62361B's register map, and this board actually answers at 0x60 as a TPS62366A, that's a real mismatch. Also: some Nexus 7/grouper units use a Maxim MAX77663 instead of the TI PMIC at all, so "the Nexus 7 bootloader" isn't even uniform across Nexus 7 units. Net: lower risk than a bespoke, untested Beaver-matched payload, but `moment-nvflash.sh boot`'s own "RAM only, not flashed" framing undersold this; a bad write to the wrong buck converter's register map is still a real way to damage the board, not just fail to boot. Worth getting someone to confirm the grouper SPL's exact 0x60 writes before relying on this unmodified for the real `boot`/`backup` run (only `getbct`, read-only and before `--setbct --go`, is unaffected).
- **2026-12-12, checked further: Cardhu matches grouper here, not this tablet.** Cardhu's own U-Boot config (`CONFIG_TEGRA_VDD_CORE_TPS62361B_SET3`) and device tree (`vdd_core: tps62361@60`) also target a TPS62361B at 0x60, same as grouper's SPL. So the mismatch found above isn't "grouper differs from the NVIDIA reference boards" — both NVIDIA references and Nexus 7 use TPS62361B; this tablet (per Tom's kernel-log ID) uses TPS62366A instead. Borrowing Cardhu's bootloader instead of grouper's would hit the same gap. Only something built against Beaver's own confirmed secondary-buck part (if it really is TPS62366A there, unconfirmed by search) would close it — which is presumably why Tom's custom payload targeted Beaver specifically once the kernel log named this chip. Doesn't change the earlier conclusion, just narrows it: the risk in `moment-nvflash.sh boot`/`backup` is this one chip's register map, not a wider board mismatch.

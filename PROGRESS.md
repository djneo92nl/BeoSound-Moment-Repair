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
- **B&O service manual v1.4** (`~/Downloads/750859037-BeoSound-Moment-UK-3538234-SM-ver-1-4.pdf`, 78 pages):
  - The interface (Jukebox) is type 2979 or 2998; the hub (SoundHeart) is 2997; the complete set is 2980–2988.
  - **Serial:** "label placed on the tablet (8 digits)", and visible in production mode under "Show Device IDs", 6th line.
  - **Production mode** (it reboots into B&O's production app; `com.bang_olufsen.production_app` is installed on our tablet):
    - From SW 2.0: off the hub, tap the wheel 4×, swipe up then down, turn volume down 360°.
    - Before 2.0: tap the wheel centre 4×, tap the top-right of the display within 3 s, tap above the middle, enter password `2807`.
    - Both go through the Jukebox app, which crashes on our unit. Maybe the production app can be started directly with `am start`.
  - **ServiceTool** (B&O's dealer software on a PC) connects to the Jukebox **over Wi-Fi to the production app's IP address**. It can:
    - read system info;
    - change the Wi-Fi region;
    - **write the serial number**: "When the Module 999 [the tablet module] is replaced … the new one comes with the serial number 00000000, which must be replaced with the serial number of the replaced (old) Module 999 (8 digits printed on label)." So the production app is what writes the /bno IDs, through a network protocol.
  - SW recovery: a LAN update or a USB stick (`sfupdate`) in the SoundHeart's SERVICE USB socket, both prepared by ServiceTool. That updates the SoundHeart, not obviously the tablet.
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
- **Questions for a B&O service technician** (the tablet and its software were made by another company, so service procedures are the best bet; mention we follow service manual page 3.9; no need to bring up the patched app):
  1. **ServiceTool:** does the current ServiceTool still support the BeoSound Moment Jukebox, including "Serial number setting" (page 3.9)? Can B&O, or a dealer, write the serial (known, from the label)? Does that still work when the factory-data partition is corrupt, or does ServiceTool also format or rebuild it?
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

# Restoring a BeoSound Moment

A guide for owners whose Moment tablet stopped working. B&O no longer supports the Moment, but most "dead" units are less dead than they look. This is what we've learned so far, from a few owners on the BeoWorld forum and from taking our own units apart.

Status marks:
- ✅ seen working on a real unit
- 🧪 prepared but not yet tried on a Moment
- ❓ still unknown

## First: your Moment still plays music

A Moment is two products:

- the **base** (the speaker, "SoundHeart"). It holds the amplifier, the network connection and all the playback.
- the **tablet** (the "Jukebox" with the wooden wheel). It is only a remote control for the base.

In every unit we know of, **the base still works** ✅. It shows up in B&O's current phone app, over Wi‑Fi or a network cable. It plays your sources and can be updated there. So while you work on the tablet, use your phone as the remote.

## What is your tablet doing?

Put the tablet on its base and watch what happens.

| What you see | What it probably is | Go to |
|---|---|---|
| B&O logo, then the screen **flickers** without end | Android runs, but B&O's app crashes over and over because the tablet lost its own serial number | [The flickering tablet](#the-flickering-tablet) |
| B&O logo, coloured animation, blank, **the B&O logo again**, repeating | the whole tablet restarts: power, or a damaged `/data` partition | [The restarting tablet](#the-restarting-tablet) |
| Black screen; a computer sees a USB device `0955:7330` ("APX") | the tablet's boot chip can't start the system, often worn storage | [The APX tablet](#the-apx-tablet) |
| A "Safe mode" label, maybe an "OpenCV Manager package was not found" dialog | safe mode, usually from holding a volume button or shorting the volume pad at startup | Answer No to the dialog and power-cycle. Safe mode doesn't repair anything |

## Before you start

- **Find the label.** The tablet has an 8‑digit serial on a sticker inside, near the micro‑USB port on the main board. Write it down, together with the type and item numbers. A repair of the flickering fault needs exactly this number.
- **Note the base's serial** too, from its label or from the B&O app (Settings › About). A tablet and its base share the first 4 digits and usually differ by tens to hundreds after that. That helps confirm which tablet belongs to which base.
- **Get a data cable.** Many micro‑USB cables only charge. If a computer never sees the tablet, try another cable first.
- **What not to do.** These steps have made units worse:
  - `fastboot oem unlock`: it wiped the user data and still failed.
  - "Recovery" in the volume-button boot menu: B&O's recovery formats partitions. (The one exception is a [damaged `/data`](#restarting-because-data-is-damaged), where a format is the fix.)
  - The "short RESET and Vol− to ground" trick from the forum: it gets you into recovery or safe mode, not a fix.

## The restarting tablet

If the B&O logo comes back every time, the tablet resets completely during startup. There are two causes, and they look the same from the outside:

- **Power.** Startup is the moment of highest load (screen, Wi‑Fi and processor at once), and a worn battery can't hold the voltage.
- **A damaged `/data` partition** ✅. A power cut leaves an error in the filesystem that holds your settings and apps. The tablet's system crashes on purpose when it finds an error there, at the same moment in every startup.

### Tell them apart

adb comes up a few seconds before the crash, and Android keeps the log of the previous startup. With the tablet on its base and a data cable connected, run this while it's restarting:

```sh
adb wait-for-device shell cat /proc/last_kmsg > last_kmsg.txt
```

Open `last_kmsg.txt` and look near the end:

- `EXT4-fs error (device mmcblk0p11)` followed by `Kernel panic ... panic forced after error`: `/data` is damaged. Go to [Restarting because /data is damaged](#restarting-because-data-is-damaged).
- No panic, or the log just stops: most likely power. Continue below.

On the same tablet, `bq27541 ... no battery present` near the top means the battery gauge doesn't answer: the battery is disconnected, not fully plugged in, or so flat that its protection has switched it off (this can happen with a new pack too). A new pack may show odd percentages at first; that's normal, as long as it answers.

### Restarting because of power

1. **Replace the battery.** These units are 10+ years old, and every battery we've seen was worn out. The tablet charges **only on the base**, not over USB.
2. **Check the base contacts.** Clean the dock pins and make sure the tablet sits firmly. A bad contact gives the same symptom, and it can cut the power at the worst moment.
3. If it boots past the animation and keeps running, you're done. If it now **flickers** instead, continue with the next section.

Two owners are trying this now. We'll update this section with how it goes ❓.

### Restarting because /data is damaged

`/data` (partition `mmcblk0p11`, UDA) holds settings, Wi‑Fi and installed apps. Your serial and type numbers are on `/bno`, a different partition, so wiping `/data` loses nothing that can't be set up again. The tablet won't repair it by itself. The crash happens before the error gets recorded, so the check at the next startup finds nothing wrong, and B&O's own boot-loop rescue keeps its counters on `/data` and never gets to run.

**Fix the power first.** A damaged `/data` usually comes from a power cut, and with the same battery it will happen again.

Then wipe `/data`, trying the gentlest way first:

1. **Fastboot** 🧪. The tablet has no buttons, only solder pads, so start fastboot over adb while it's restarting: `adb wait-for-device reboot bootloader`. Then on the computer run `fastboot devices` (it should list the tablet) and check which partition the name points at, which only reads: `fastboot getvar partition-size:userdata` should contain `16c2` (UDA, 5.7 GiB, `0x16c200000`); if `userdata` is unknown, try `UDA`. Stop on any other size. Then `fastboot format userdata` (if fastboot says the type is unknown or unsupported: `fastboot format:ext4 userdata`), then `fastboot reboot`. A format writes a fresh, empty filesystem, built on the computer. Only if format is refused, try `fastboot erase userdata` (or `fastboot erase UDA`): that leaves the partition blank, and Android 4.1 doesn't create a filesystem by itself, so it may then show an "Encryption unsuccessful" screen with a reset button. The locked bootloader may refuse, which does no harm. If `fastboot devices` stays empty, the tablet may be sitting in the boot menu instead: take it off the base (and unplug the battery if it has charge) to switch it off. On one of our units the bootloader's own wipe left a tablet that started normally.
2. **B&O's recovery** ❓ with `adb wait-for-device reboot recovery` while it's restarting. It formats partitions, which here is the goal, but it does what B&O's boot-loop rescue left for it, which may be only the cache. On one unit it showed a grey "!" triangle and rebooted after a while, without wiping `/data`. The recovery partition itself is checked by Android at every startup: `Recovery image already installed` in the log means it's intact ✅.
3. **nvflash** 🧪, with the same tools as [the flickering tablet](nvflash/README.md): back up the partitions (with `WITH_UDA=1`), then write a freshly formatted image to UDA only. This needs a Linux computer and a small extra script; ask on the forum.

After the wipe, Android starts as on a new tablet: set up Wi‑Fi and your settings again.

## The flickering tablet

This is the best-understood fault ✅. The tablet has a tiny partition (`/bno`) that holds its serial, type and item numbers. A power cut while it's being written (a dying battery is the usual cause) leaves it unreadable. Android still starts, but B&O's app refuses to run without a serial, crashes, and is restarted about once a second. That restart loop is the flicker.

The good news: **Android is running, so the tablet can be reached over USB** (adb) ✅. On these units adb is on by default and asks for no confirmation.

### 1. Look at it

Install Android's platform tools on a computer. Then connect the tablet with a data cable to the micro‑USB port inside and run:

```sh
adb devices                       # should list one device
adb shell getprop | grep bno      # empty or 0 values: /bno is broken
adb shell ls -l /bno
```

With these results we can confirm it's the same fault.

### 2. Make it usable now: run a patched app beside B&O's

The patch scripts in [`nexus7/`](nexus7/README.md) turn the tablet's own app into a normal app that doesn't need the serial ✅. You build it from the APK on **your own** tablet; B&O's code is not shared here. It installs **next to** B&O's app and becomes the home screen, so the flicker stops. The wooden wheel works when the tablet is on its base ✅.

`moment-setup.sh` installs it and sets it as the home screen in one go ✅.

One downside remains: while `/bno` is broken, user data can be wiped after a power cut, and the app has to be installed again ✅. A good battery makes this rare.

### 3. Repair it properly: rebuild `/bno` 🧪

The real fix is to write the serial from the label back into `/bno`. Then B&O's own app starts normally again. These units don't have the Tegra secure boot key burned in ✅, so NVIDIA's recovery tool (nvflash) can read and write the storage. The scripts in [`nvflash/`](nvflash/README.md) do this:

1. **Back up everything first** (read only).
2. Build a new `/bno` image with your serial, type and item number.
3. Write only that one partition, then read it back.

This needs an x86 Linux PC, a charged battery and a solid USB cable. It hasn't been run on a Moment yet: we'll do it on our own unit first and report back.

## The APX tablet

The tablet only shows up as an NVIDIA "APX" device and never starts Android. This usually means the bootloader or storage is damaged ❓. Since the secure boot key isn't burned, nvflash can talk to it 🧪. The first step is to read what can still be read and find out whether the storage itself still works. Don't throw these away yet, but they're the hardest case.

## No tablet at all?

The tablet is a Nexus 7 (2012) class device (Tegra 3, 1280 × 800). The same patched app runs on a **first-generation Nexus 7** ✅. It needs the patch scripts and the APK from a Moment, and it gets on-screen playback buttons in place of the wheel. Your phone with B&O's app works too.

## Help us fill this in

Every unit teaches us something. If you have a Moment with any of these faults, please share (without posting your serial publicly):

1. What the screen does: flicker, a restart with the logo, black/APX, or safe mode.
2. The battery: age, and whether it's been replaced.
3. Whether `adb devices` sees it, plus the output of the commands in step 1. For a restarting tablet, `last_kmsg.txt` from [Tell them apart](#tell-them-apart).
4. Whether the base works in B&O's app, and which software version it runs.

The technical details behind all of this are in [`PROGRESS.md`](PROGRESS.md) and [`REPORT.md`](REPORT.md).

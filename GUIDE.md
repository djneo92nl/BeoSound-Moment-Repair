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
| B&O logo, coloured animation, blank, **the B&O logo again**, repeating | the whole tablet restarts: almost always power | [The restarting tablet](#the-restarting-tablet) |
| Black screen; a computer sees a USB device `0955:7330` ("APX") | the tablet's boot chip can't start the system, often worn storage | [The APX tablet](#the-apx-tablet) |
| A "Safe mode" label, maybe an "OpenCV Manager package was not found" dialog | safe mode, usually from holding a volume button or shorting the volume pad at startup | Answer No to the dialog and power-cycle. Safe mode doesn't repair anything |

## Before you start

- **Find the label.** The tablet has an 8‑digit serial on a sticker inside, near the micro‑USB port on the main board. Write it down, together with the type and item numbers. A repair of the flickering fault needs exactly this number.
- **Note the base's serial** too, from its label or from the B&O app (Settings › About). A tablet and its base share the first 4 digits and usually differ by tens to hundreds after that. That helps confirm which tablet belongs to which base.
- **Get a data cable.** Many micro‑USB cables only charge. If a computer never sees the tablet, try another cable first.
- **What not to do.** These steps have made units worse:
  - `fastboot oem unlock`: it wiped the user data and still failed.
  - "Recovery" in the volume-button boot menu: B&O's recovery formats partitions.
  - The "short RESET and Vol− to ground" trick from the forum: it gets you into recovery or safe mode, not a fix.

## The restarting tablet

If the B&O logo comes back every time, the tablet loses power or resets completely during startup. Startup is the moment of highest load (screen, Wi‑Fi and processor at once), and a worn battery can't hold the voltage.

1. **Replace the battery.** These units are 10+ years old, and every battery we've seen was worn out. The tablet charges **only on the base**, not over USB.
2. **Check the base contacts.** Clean the dock pins and make sure the tablet sits firmly. A bad contact gives the same symptom, and it can cut the power at the worst moment.
3. If it boots past the animation and keeps running, you're done. If it now **flickers** instead, continue with the next section.

Two owners are trying this now. We'll update this section with how it goes ❓.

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
3. Whether `adb devices` sees it, plus the output of the commands in step 1.
4. Whether the base works in B&O's app, and which software version it runs.

The technical details behind all of this are in [`PROGRESS.md`](PROGRESS.md) and [`REPORT.md`](REPORT.md).

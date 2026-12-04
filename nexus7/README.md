# B&O Jukebox app on a Nexus 7 (2012)

The Moment's own tablet app (`com.bang_olufsen.beomoment` 2.2.2.3900), patched to run as a normal app on a first-gen Nexus 7, which is the same hardware class as the Moment tablet (Tegra 3, 1280x800, Android 4.1+). **Runs on a Nexus 7 (grouper, Android 5.1.1, 2026-11-29): starts and shows the first-time setup (language picker); attaching to the speaker not tried yet.**

## Build

```sh
sh nexus7/build.sh                                   # → nexus7/out/JukeboxApp-nexus7.apk
TYPENUM=1234 ITEMNUM=1234567 sh nexus7/build.sh     # with the numbers from the tablet's label
```

Needs Android Studio's Java, `build-tools/36.0.0` (zipalign, apksigner) and `tools/apktool_2.11.1.jar`. Each run decodes `bin/JukeboxApp.apk` fresh into `nexus7/work`, so nothing from an earlier patch leaks in. The signing key `nexus7/nexus7.keystore` (password `remoment`) is made on the first run. **Keep it**: an update signed with another key needs an uninstall first, which deletes the app's data.

What `patch.py` changes:

| Change | Why |
|---|---|
| removes `sharedUserId="android.uid.system"` | the original only installs when signed with B&O's platform key |
| serial, type and item number as constants (`SERIAL`, `TYPENUM`, `ITEMNUM`; defaults `00000000`, `0000`, `0000000`) | the app reads them from `ro.bno.*` and crashes when they are empty (`BpProductInfo`: serial ≥ 8, type ≥ 4, item ≥ 7 characters). They only reach B&O's cloud registration, analytics and the About screen |
| `AlarmManager.setTime/setTimeZone`, `PowerManager.reboot`, `Settings.System.put*` go through `nl.remoment.compat.Safe` | these need system rights; the helper swallows the `SecurityException` instead of crashing |
| `JukeboxWheelListener` loads `libJB_WoodWheel_lib.so` inside a try/catch | the wood wheel's driver is in the Moment tablet's `/system/lib`, not in the APK; without the catch the first-time setup crashes with `UnsatisfiedLinkError` |
| `NetworkManager$4`: build flavour check `"moment"` → `"standard"` | the setup's Wi-Fi step drops Wi-Fi, rejoins, and waits for a connected broadcast while ConnectivityManager already says connected; on Android 5 the network is validated first, so that never matches and the step times out after 25 s ("Kan geen verbinding maken met …"). With the emulator flavour's shortcut it completes at once when the tablet is already on the chosen network. **Join the Wi-Fi in Android's own settings first, then pick the same network in the setup**; choosing a different network still hits the timeout |
| `BeoPortalHelper$1`: a refused BeoPortal request completes the setup step instead of failing it | BeoPortal (still online, 2026-11) answers "The product requested credentials for a service that is not attached" for the made-up serial, which blocked the setup. The tablet then lacks B&O's Deezer endpoint and TuneIn partner id; browsing through the speaker is not affected |
| `VolumeKeys`: the Nexus volume keys act as the touch wheel (touch, ±2 per key down and repeat, release; for both faces) | volume control without a wheel |
| quick wins (`patch_quick_wins`): MultiRoom page always shown (was only on test unit `24052212`); analytics neither recorded nor uploaded; Logentries remote logging to `127.0.0.1`; auto-update off, no "what's new" / GDPR screens; sticky immersive full screen in every `BaseActivity` | no phoning home, no B&O OTA for the Moment tablet, no `adb policy_control` needed |
| join us (`patch_join_us`, `compat/JoinUs.java`): the Browse › link tab lists every product of the BeoLink system, not only the ones playing. Tapping a playing product links to it as before; tapping an idle one makes it join what we play (`POST /BeoZone/Zone/ActiveSources/` on that product, with our hub's current source) | the app could only join others, not invite them |
| now-playing art (`patch_now_playing_art`, `compat/Art.java`): the artist image, else the album cover, else the track image; also for a track with only an `artistName` (the original sets no image there) | the big now-playing image is the artist's. A Moment speaker fills artist images from no DLNA server (it never reads them from the artist containers, checked 2026-12-04: `image: []` on every harvested artist), so it stayed empty. Installed on the Moment 2026-12-04 |
| Nexus 7 only (`patch_playback_buttons`): B&O's hidden debug panel on the now-playing screen, shown as Previous / Play-Pause / Next | no wheel on a Nexus 7 |
| versionName `2.2.2.3900-nexus7` | to see in About which build runs |

The script stops if a call count differs from what it expects (another APK version).

## Variant for the original Moment tablet

```sh
VARIANT=moment sh nexus7/build.sh      # → nexus7/out/JukeboxApp-moment.apk
```

B&O's own app stays installed on the tablet (platform-signed in `/system`, it cannot be replaced with our key), so this variant installs **beside it** as package `nl.remoment.beomoment`: apktool's `renameManifestPackage` (resource ids unchanged), the image provider authority `nl.remoment.beomoment.image`, and the process name in `HealthCheckManager`. Java class names are unchanged, so the touch wheel library in the tablet's `/system/lib` binds to `JukeboxWheelListener` as before (if a normal app may use its device; if not, the try/catch keeps the app running). Installed and set up on the tablet (2026-11-29).

```sh
adb shell getevent -lt                          # turn the wheel: which events does it send?
adb install -r nexus7/out/JukeboxApp-moment.apk
adb shell am start -n nl.remoment.beomoment/com.bang_olufsen.jukebox.ui.BootActivity
```

This variant's `BootActivity` also answers **HOME** (`patch_home`). B&O's launcher3 restarts the crashing original about once a second and buries everything on screen, and `pm disable` gets killed on the tablet. So make our app the default home instead. The tablet has no buttons, so do it over adb: press Home, then tap Jukebox and Always. The coordinates are for the landscape chooser:

```sh
adb shell 'am force-stop com.bang_olufsen.beomoment; input keyevent 3; sleep 1; input tap 510 390; sleep 1; input tap 500 520'
adb shell dumpsys package preferred   # BootActivity listed as preferred HOME
```

Undo: Settings › Apps › Jukebox › Clear defaults, or uninstall.

## Install

On the Nexus 7: Settings › About tablet › tap *Build number* seven times (4.2+; 4.1 shows Developer options already), then Developer options › USB debugging. Same Wi-Fi as the Moment.

```sh
adb install -r nexus7/out/JukeboxApp-nexus7.apk
adb shell am start -n com.bang_olufsen.beomoment/com.bang_olufsen.jukebox.ui.BootActivity
adb logcat -v time | grep -iE "beomoment|jukebox|AndroidRuntime"   # watch for a crash
adb uninstall com.bang_olufsen.beomoment                           # remove again
```

The launcher shows two entries: **Jukebox** (`BootActivity`) is the app. The second one without a name (`FirstTimeSettingActivity`) is in the original manifest too.

## What to expect

Set the Nexus to the Moment's density, or the layouts (made for 1280 x 800 dp, 160 dpi) are 1.33x too big: the Nexus reports 213 dpi (tvdpi), so the app would see only 960 x 600 dp and e.g. the three album covers across do not fit. **Verified:** at 160 the Playlists page shows three covers across like on the Moment. It changes the whole Nexus, which is fine for a tablet that only runs this app.

```sh
adb shell wm density 160     # undo: adb shell wm density reset
```

The app hides Android's status and navigation bars itself (sticky immersive, Android 4.4+); a swipe from the edge brings them back for a moment.


- First start runs the original first-time setup: it looks for the Moment on the network (mDNS `_beoremote._tcp`) and attaches to it.
- Works: everything that talks to the speaker (playback, queue, volume, sources, Deezer/TuneIn/DLNA browsing through the speaker, mood wheel), as far as those services still answer.
- Does not work: the touch wheel (no hardware; the Nexus volume keys set the tablet's own volume, not the speaker's), setting the clock and time zone, static Wi-Fi settings, the app's self-update, B&O cloud features that check the serial/type/item numbers.
- Unknown until tried: any other spot that needs system rights and crashes. Send the `AndroidRuntime` lines from logcat and patch it the same way in `patch.py`.

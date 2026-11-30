# BeoSound Moment: the Jukebox tablet app, how it works and how it was restored

Report of the MomentRestore work, 2026-11-28/29. Sources: the decompiled tablet app (`bin/JukeboxApp_src`, jadx; `bin/JukeboxApp_smali`, apktool), the device notes in `PROGRESS.md`, the BeoSound Moment's API map recorded by ReMoment Server (`ase:map`, firmware 2.2.22636), and test runs on a Nexus 7 (2012). Statements about code come from reading it; statements marked **verified** were seen on hardware.

---

## 1. Summary

- The BeoSound Moment is two parts: the **base station** ("SoundHeart", the speaker, product type `BEOSOUND_MOMENT_SOUNDHEART`) and a **tablet** ("Jukebox", an Android 4.1.2 Tegra 3 tablet with a reversible touch wheel) that is only a remote control for it.
- The tablet app (`com.bang_olufsen.beomoment` 2.2.2.3900) controls the speaker entirely over the local network through B&O's **BeoNetRemote (BNR) REST API** on port 8080 (the same API as every B&O "ASE" product). Nothing on the speaker depends on the tablet.
- The broken tablet fails because its **`/bno` factory partition is unreadable**: the `ro.bno.*` properties (serial, type and item number) are empty, and the app's B&O cloud client refuses an empty serial and crashes at boot. The app itself has no other dependency on the tablet's identity.
- The app was **patched to run as an ordinary app on a Nexus 7 (2012)**, the same hardware class. **Verified:** it installs, completes the first-time setup (Wi-Fi, finds and attaches to the speaker, B&O cloud step skipped) and starts harvesting the speaker's DLNA library.
- B&O's cloud (**BeoPortal**) is **still online** (verified 2026-11-29): it accepted the registration and answered the credentials request with a proper SOAP error.
- Side results: a gap analysis of the app's API use against ReMoment Server's ASE driver with an implementation plan (`remomentserver/docs/architecture/ase-moment-features.md`), and touch wheel support in RemomentAndroid.

---

## 2. The device and why the tablet broke

| | |
|---|---|
| Tablet | Android 4.1.2 (JZO54K), build `eng.bogo.20170425.130015`, Tegra 3, 1 GB RAM, 1280 x 800 IPS, hardware `bot7` / `bot7_mini` |
| Access | `adb` as the shell user (uid 2000), no root, bootloader locked (an unlock attempt wiped userdata/cache and failed: do not retry) |
| Power | charges only from its dock, not over USB |
| Partitions | `mmcblk0p1` SOS (recovery), `p2` DTB, `p3` LNX (kernel), `p4` APP (`/system`), `p5` CAC (`/cache`), `p6` MSC, `p7` USP, `p8` ERM, `p9` MDA, **`p10` BNO (B&O factory data, mounted at `/bno/`)**, `p11` UDA (userdata) |

At boot a system service reads `/bno/` and sets read-only properties. The app reads them through reflection on `android.os.SystemProperties` (`jukebox/util/DeviceInfoUtil`):

| Property | Used as | Check |
|---|---|---|
| `ro.bno.serialid` | serial number | ≥ 8 characters |
| `ro.bno.typenum` | type number | ≥ 4 |
| `ro.bno.itemnum` | item number | ≥ 7 |
| `ro.bno.pcb` | PCB number | – |
| `runtime.wheel.hw` | touch wheel hardware version | – |

With the partition gone all are empty, and the app crashes in `BootActivity`:

```
java.lang.IllegalArgumentException: serialNumber length < 8: 0
    at com.bang_olufsen.bpc.config.BpProductInfo.<init>(BpProductInfo.java:32)
    at com.bang_olufsen.jukebox.beoportal.BeoPortalModule.provideProductInfo(BeoPortalModule.java:54)
```

Ruled out on the tablet: `adb root` (production build), `su` (absent), `setprop ro.bno.*` (read-only), `/data/local.prop`, editing `/system/build.prop` (read-only mount), writing `/cache`. A patched APK cannot be installed on the original tablet either, because the app declares `android:sharedUserId="android.uid.system"`: Android only accepts it signed with the tablet's **platform key**, which only B&O has.

---

## 3. The app at a glance

| | |
|---|---|
| Package | `com.bang_olufsen.beomoment`, versionName 2.2.2.3900, versionCode 3900 |
| SDK | `minSdk 16` (Android 4.1), `targetSdk 25`, built against 7.1.1 |
| Runs as | `android.uid.system` (shared user id), hence platform-signed |
| Native code | `armeabi-v7a` only: Realm (`librealm-jni`), Apple mDNS (`libmdns`), Fresco (`libimagepipeline`, `libgifimage`), RenderScript support. Plus **`libJB_WoodWheel_lib.so`, not in the APK** but in the tablet's `/system/lib` |
| Libraries | Dagger 2 (dependency injection), RxJava 1, Retrofit 2 + OkHttp 3, Gson, Realm (local database), Fresco (images), Butter Knife, Calligraphy (fonts), slf4j + logback, Logentries (remote logging), Guava |
| Code packages | `com.bang_olufsen.jukebox` (the app), `.beomoment` (first-time setting, wheel listener), `.bnrc` (BNR client), `.bpc` (BeoPortal client), `.deezer`, `.tunein`, `.model` |

### Permissions it asks for

`REBOOT`, `ACCESS_CACHE_FILESYSTEM`, `SET_TIME`, `READ_LOGS`, `INTERNET`, network and Wi-Fi state and change, `CHANGE_WIFI_MULTICAST_STATE` (mDNS), `ACCESS_FINE_LOCATION`, `WAKE_LOCK`, external storage, `WRITE_SETTINGS`, `CLEAR_APP_CACHE`, `SHUTDOWN`, `MASTER_CLEAR`, `DEVICE_POWER`, `SET_TIME_ZONE`, `WRITE_SECURE_SETTINGS`, `SYSTEM_ALERT_WINDOW`. Several only work for a system app; section 10 lists what that means off the original tablet.

### Activities and services

| Component | Role |
|---|---|
| `jukebox.ui.BootActivity` (launcher) | starts the system, then first-time setup, "what's new" or the main screen |
| `beomoment.view.firsttimesetup.FirstTimeSettingActivity` (second launcher entry) | leftover entry in the manifest |
| `jukebox.ui.fts.FirstTimeSetupActivity` | first-time setup (section 4) |
| `jukebox.ui.MainActivity` | the main vertical pager (section 6) |
| `SettingsActivity`, `ResetActivity`, `NetworkChangeActivity`, `RescueActivity`, `WhatIsNewActivity`, `GdprAcceptActivity`, `UpdateActivity` | settings, reset, Wi-Fi change, rescue mode, release notes, GDPR acceptance, self-update |
| `software_update.UpdateService` | downloads and installs tablet updates |
| `analytics.AnalyticsService` + `AnalyticsAlarmReceiver` | batches analytics to B&O |
| `content.compactrealm.CompactRealmService` | periodic Realm database compaction |
| `logging.Diagnostics` (exported receiver) | diagnostics trigger |
| `image.ComposedImageProvider` | content provider for composed cover images |

---

## 4. Startup and first-time setup

`BootActivity.onCreate`:
1. `App.initialize()` builds the Dagger graph. Building `BeoPortalModule.provideProductInfo` creates `BpProductInfo(serial, type, item)`: this is where the broken tablet crashes.
2. Localization, diagnostics/analytics settings, extended logging.
3. If no speaker is attached (`ProductAttachmentManager.isAttached()`, a product id in shared preferences): store `jukebox_version`, set brightness to full and start **first-time setup**.
4. Otherwise: start hourly time sync, schedule Realm compaction, schedule automatic software updates, then show "what's new" once after an update, else `MainActivity`.

### First-time setup steps (not attached)

`FirstTimeSetupNonAttachedModule` lists them in order:

| # | Step | What it does |
|---|---|---|
| 1 | Language | language picker ("Kies taal") |
| 2 | Country | region |
| 3 | Keyboard | keyboard layout |
| 4 | Network | the **tablet's** Wi-Fi: scan, pick, password, connect (`os.NetworkManager`) |
| 5 | SoundHeart attach | find the speaker by mDNS, select it, attach (store its product id and JID) |
| 6 | BeoPortal | register with B&O's cloud and fetch the Deezer/TuneIn service endpoints |
| 7–9 | Wireless / wired / TV speakers | WiSA and power-link speaker setup on the speaker |
| 10–12 | Deezer, TuneIn, DLNA | log the speaker into Deezer/TuneIn, pick the DLNA server |
| 13 | Complete | GDPR terms, done |

Steps 6–12 are placeholders until the speaker is attached; after attaching, `FirstTimeSetupAttachedModule` supplies the real ones.

---

## 5. Talking to the speaker: the BNR client (`com.bang_olufsen.bnrc`)

### Discovery

`bnrc.discovery` browses mDNS for **`_beoremote._tcp`** with Apple's DNS-SD (`libmdns`, `AppleDnssdService`), keeps a list of products (`BnrProductManager`) and checks them with `/Ping`. Base URL `http://<ip>:8080`.

### Services (from `bnrc.root.Root`)

`BeoDevice/`, `BeoContent/`, `BeoZone/`, `BeoSecurity/`, `BeoNotify/`, `BeoInput/`, `Ping`.

### A hypermedia API

The client hard-codes very few paths. Resources carry `_links` (`self`, `/relation/modify`, `/relation/create`, `/relation/delete`, `/relation/insert`, `/relation/move`, `/relation/vote`, `/relation/playpointer`, `/relation/album`, …) and `_capabilities` (`editable` fields, `value` enums, `range`s); the client follows the links (`BnrLink`, `BnrTemplatedLink` with `{param}` placeholders) and wraps bodies in a named object (`Wrapper`: `{"playQueueItem": {…}}`). Hard-coded entry points:

- `/BeoZone/Zone/?list=recursive+features`, `?list=recursive+groups`, `/BeoZone/System`
- zone paths relative to the zone: `./ActiveSources/`, `./Sources/`, `./PlayQueue/` (`?instantplay`, `?offset=&count=`), `./PlayQueue/PlayPointer`, `./Products/`, `./Settings/`, `./Sound/{Adjustment,BufferSetup,Mode,Mode/Active,SpeakerGroup,SpeakerGroup/Active,SpeakerWiredSetup,SpeakerWirelessSetup,Volume}/`, `./Sound/Volume/{Speaker,Headphone}/{Level,DefaultLevel,ContinuousLevelAction,Muted}`
- commands (`CommandsApi`, `POST` with `{"toBeReleased": false}`): `Stream/{Play,Pause,Stop,Forward,Backward,Wind,Rewind}`, `List/{Shuffle,Repeat,StepUp,StepDown,PreviousElement}`, `Cursor/*`, `Menu/*`, `Device/*`, `Generic/{Red,Green,Blue,Yellow}`, `Record/Record` (the video ones are unused on the Moment)

### What the app does with it

| Area | Calls |
|---|---|
| Playback | stream commands; `PlayQueue` read (paged), add (`?instantplay` replaces the queue), insert before/after, move (`?movebeforeid=`), delete; **PlayPointer** `POST {"playPointer":{"playQueueItemId", "position"}}` to jump to an item or seek; queue `PUT {"repeat": off\|repeatCurrentItem\|repeatAll}` / `{"random": off\|random}`; Deezer Flow vote `PUT …?voteaction=up\|down` |
| Volume | speaker level, mute, continuous level action (ramps), default level; headphone variants |
| Sources | `Sources`, `ActiveSources` (select, multiroom `primaryExperience`), `System/Products` (linked products: borrow source, priority, IR reroute, integrate, remove), `System/Settings` (network delay) |
| Sound | adjustment (bass, treble, loudness), mode, speaker group, buffer setup, wired (power-link) and wireless (WiSA) speaker setup |
| Device profiles (`BeoDevice`) | association (link the controller to the speaker), Bluetooth, credentials, DLNA settings, factory reset, harvest settings, line-in, log reporting, modules information, network settings, power management (standby, sleep timer, idle and play timeout), regional settings, remote control pairing, software update, terms and conditions |
| Content (`BeoContent`) | `music/deezerProfile` (artists, albums, playlists, tracks, top/recommended per genre, themed stations, friends), `music/dlnaProfile` (album, artist, genre, playList, track), `music/moodWheelProfile/moodWheelItem` (+ `/track`), `radio/netRadioProfile/favoriteList` |
| Notifications | `GET BeoNotify/Notifications`, a long-lived HTTP stream of JSON events |

### Notifications the app listens to

`NOW_PLAYING_*` (stored music, net radio, DVB, legacy), `NOW_PLAYING_ENDED`, `PROGRESS_INFORMATION`, `VOLUME`, `SOURCE`, `SOURCE_EXPERIENCE_CHANGED`, `SOURCE_LIST_CHANGED`, `PLAY_QUEUE_CHANGED`, `CONTENT_{DEEZER,DLNA,MOODWHEELITEM,NETRADIO_FAVORITELIST,DVB_FAVORITELIST,STB_FAVORITELIST}_CHANGED`, `CREDENTIAL_CHANGED`, `HARVEST_PROGRESS_INFORMATION`, `SOFTWARE_UPDATE_STATE`, `SOFTWARE_UPDATE_MODE_CHANGED`, `SYSTEM_PRODUCT_CHANGED`, `SYSTEM_SETTINGS_CHANGED`, `STREAMING_STATUS`, `NETWORK_SERVICE_STATUS`, `PRODUCT_CONFIGURATION_STATE`, `SHUTDOWN`, `RESOURCE_CHANGED`, plus input/room-compensation events not used on the Moment.

### Secrets: `BeoSecurity` sessions

Passwords (Wi-Fi, Deezer/TuneIn accounts) never travel in clear (`bnrc.security`):

1. The app makes an **RSA-1024** key pair and `POST BeoSecurity/Sessions {"publicKey": "-----BEGIN PUBLIC KEY-----\n…-----END PUBLIC KEY-----\n"}`.
2. The speaker answers `{sessionId, sessionKeyAndIv}`.
3. `sessionKeyAndIv` is decrypted with **RSA/OAEP (SHA-1, MGF1)**: bytes 0–15 are an AES-128 key, 16–31 the IV.
4. The password is encrypted with **AES-128-CBC, PKCS#5**, base64.
5. It is sent to the resource's create/modify link with `?sessionId=…` (e.g. `POST BeoDevice/credentials/credential?sessionId=…` with `{"account": {"service", "username", <encrypted password>}}`).

Nothing is stored on the tablet: the key pair is new for each write. So no device secret is involved in controlling the speaker.

---

## 6. The user interface

`MainActivity` is a **vertical pager** (`VerticalViewPager` with a no-transition transformer):

| Page | Fragment |
|---|---|
| 0 | Search |
| 1 | Browse (tabs: Link, Playlists, Radio, Collection, Discover) |
| 2 | Now Playing (the default) |
| 3 | MoodWheel |
| 4 | MultiRoom, **only when the serial is `24052212`** (`getCount()` returns 5 instead of 4: a hidden test unit) |

Now Playing has no on-screen transport buttons: the touch wheel does that. Overlays: notifications panel (battery, network status, messages), sleep overlay (the `SleepManager` dims and blanks the screen when idle, wakes on touch, wheel or orientation change), disconnected overlay.

### The mood wheel

Two sources feed it:

- **Speaker moods (Gracenote).** `BeoContent/music/moodWheelProfile/moodWheelItem` lists 100 moods (`id` like `0-65338`, `ring`: core / familiar / discovery, `mood.name`, `graceNote.id`), each with a `/relation/track` list of matching tracks from the **DLNA library the speaker harvested**. Empty until a DLNA server is selected and harvested. Played by putting a `moodWheelItem` in the queue.
- **Deezer moods.** `MoodWheelDeezerLoader` downloads `https://jukeboxmoodwheel.firebaseio.com/moods.json` (B&O's Firebase, the bundled `assets/moods.json` as fallback): 100 moods with Gracenote id, name and RGB colour, each mapped to a **Deezer playlist**, whose tracks it fetches from `api.deezer.com`.

The wheel layout is `moods.json`'s order: 100 coloured segments counter-clockwise from the top, three rings.

---

## 7. Content on the tablet: the harvest

`content.ContentManager` keeps a **local Realm database** mirroring what the speaker offers. On attach it "starts harvesting" (logged as `Connected to attached product. Starting harvest...`) with loaders:

| Loader | Source | Into Realm |
|---|---|---|
| `DlnaLoader` | `BeoContent/music/dlnaProfile/*` (the speaker's own harvest of the selected DLNA server), checked by `revision` | artists, albums, tracks, genres, playlists |
| `NetRadioLoader` | `BeoContent/radio/netRadioProfile/favoriteList` | radio favourites |
| `MoodWheelBnrLoader` | the speaker's mood wheel items | moods and their tracks |
| `MoodWheelDeezerLoader` | Firebase `moods.json` + Deezer playlists | Deezer mood tracks |
| `MoodWheelMoodLoader` | `assets/moods.json` | mood names, colours |
| `DeezerFavoriteLoader` | Deezer favourites | favourites |

Harvesting pauses when the screen sleeps and resumes on `CONTENT_*_CHANGED` and `HARVEST_PROGRESS_INFORMATION` notifications. This is the "indexing the DLNA server" seen after setup. `CompactRealmService` compacts the database on a schedule.

---

## 8. Cloud services

| Service | Address | Used for |
|---|---|---|
| **BeoPortal** (`com.bang_olufsen.bpc`) | `http://beoportal.bang-olufsen.com/Beo.Portal.*` | SOAP with **WS-Security encryption** (XML encryption with an RSA-wrapped AES master key, certificates `NonGPHCore-live.cer` / `-staging.cer` in assets): `RegisterProduct` / `RenewPassphrase` (device id + passphrase, from serial, type and item number), `RequestCredentials` (the Deezer endpoint URL, TuneIn account endpoint and partner id the app needs), `GetUpdate` / `AcknowledgeSoftwareVersion*` (tablet updates), `GetCurrentUTCTime` (time sync). **Verified online 2026-11-29** |
| Deezer | `https://api.deezer.com/` | catalogue and mood playlists; the user token comes from the speaker's credentials (`DeezerTokenProvider`) |
| TuneIn | `https://opml.radiotime.com/` | radio directory (needs the partner id from BeoPortal) |
| Firebase | `https://jukeboxmoodwheel.firebaseio.com/moods.json` | Deezer mood wheel mapping |
| Analytics | `https://cloud.bang-olufsen.com/api/v1/analytics` | usage events (serial, type number, touch wheel use, …) |
| Logentries | (remote logging appender) | logs tagged with the serial |

None of them is needed to play music on the speaker: BNR is enough.

### Tablet software update

`JukeboxUpdateManager`: ask BeoPortal for an update, download the OTA package, `RecoverySystem.verifyPackage`, copy it to `/cache/`, write `/cache/recovery/command` (`--update_package=… --wipe_cache`) and `PowerManager.reboot("recovery")`. System rights only.

---

## 9. Hardware integration on the tablet

### The touch wheel

The wheel is reversible (a **wood** and an **aluminium** face) and reaches the app two ways:

1. **Key events** with B&O scan codes, handled in `BaseActivity.dispatchKeyEvent` → `KeyEventManager.onEvent(KeyEvent)`, matched by **scan code**, acted on at key release.
2. **`libJB_WoodWheel_lib.so`** in `/system/lib`, loaded by `beomoment…JukeboxWheelListener` (native `registerWoodWheelCallback()`, the library calls back `onEvent(int keyCode)` → `KeyEventManager.onEvent(int)`), matched by **key code**.

| Event | Wood (key / scan) | Aluminium (key / scan) |
|---|---|---|
| Play/pause | 220 / 744 | 227 / 752 |
| Volume up | 221 / 745 | 228 / 753 |
| Volume down | 222 / 746 | 229 / 754 |
| Next | 223 / 747 | 230 / 755 |
| Previous | 224 / 748 | 231 / 756 |
| Thumbs up | 225 / 749 | 232 / 757 |
| Thumbs down | 226 / 750 | 233 / 758 |
| Wheel touch | 234 / 761 | 235 / 762 |
| Wheel release | 237 / 751 | 238 / 759 |
| Standby | – / 763 | – / 764 |
| Wake up | 236 / 143 | |

`TouchWheelManager` only acts while the speaker is connected, and only on the face that `OrientationManager` says is up (accelerometer: `TOP_EDGE_UP` / `ALU_SIDE_UP` count as aluminium). Volume moves **±2 per step only between touch and release**; play/pause, next and previous are transport commands; thumbs up/down are a Deezer Flow **vote**. When the tablet is turned over it sets `runtime.speakerconfig` (`0xf0` aluminium, `0x0f` wood), presumably for the tablet's own audio. `ProductionModeManager` can intercept wheel sequences (a factory test mode).

### Other system integration

| Manager | Does |
|---|---|
| `OrientationManager` | face up/down from the accelerometer |
| `SleepManager` | screen timeout and dimming, wake on events |
| `OsEventsManager` | battery (shuts the tablet down at critical level, if it holds `SHUTDOWN`), connectivity, screen on/off |
| `GeneralSettingsManager` | brightness (`Settings.System`), time and time zone (`AlarmManager.setTime/setTimeZone`) |
| `NetworkSettingsManager`, `NetworkManager` | Wi-Fi scan, join, static IP through hidden `LinkProperties` fields |
| `ResetSettingsManager` | factory reset (`MASTER_CLEAR` broadcast) |
| `TimeSyncManager` | hourly clock sync from BeoPortal |

---

## 10. Running the app off the original tablet

### Options considered

| Option | Verdict |
|---|---|
| Repair the original tablet | Blocked: no root, locked bootloader, `/system` and `ro.*` read-only, and a patched APK needs B&O's platform key |
| **Patched app on a Nexus 7 (2012)** | **Done, works** (section 11) |
| Emulator | Possible for the UI, but the native libraries need 32-bit ARM, and the emulator's NAT blocks mDNS to the speaker |
| Own controller (ReMoment) | In progress: RemomentAndroid + ReMoment Server's ASE driver (sections 12, 13) |

### What off-tablet means for the app

| Needs system rights | Effect when patched |
|---|---|
| `sharedUserId` system | removed |
| set clock / time zone, reboot, recovery update | silently skipped |
| `Settings.System` writes (brightness, static Wi-Fi) | brightness works on Android < 6 (`WRITE_SETTINGS` is normal there); others skipped |
| low-battery shutdown | the app checks the permission itself and only logs |
| `runtime.speakerconfig` | ignored (reflection, already caught) |
| touch wheel library | missing; caught (section 11) |

---

## 11. The Nexus 7 port

Everything is in `nexus7/` and rebuilds from the original APK each time:

```sh
sh nexus7/build.sh                                   # → nexus7/out/JukeboxApp-nexus7.apk
TYPENUM=1234 ITEMNUM=1234567 sh nexus7/build.sh     # with the numbers from the tablet's label
```

It decodes `bin/JukeboxApp.apk` with apktool 2.11.1 (`tools/`), runs `nexus7/patch.py`, rebuilds, zipaligns and signs (v1 + v2, `--min-sdk-version 16`) with `nexus7/nexus7.keystore` (password `remoment`; keep it, another key means uninstall and losing the app's data). The patch script stops when a call count or a code pattern differs from what it expects.

### Patches

| # | Patch | Why |
|---|---|---|
| 1 | remove `sharedUserId="android.uid.system"` | install with our own key |
| 2 | `DeviceInfoUtil` serial/type/item as constants (defaults `00000000`, `0000`, `0000000`) | the boot crash |
| 3 | `nl.remoment.compat.Safe` wraps `AlarmManager.setTime` (4 calls), `setTimeZone` (2), `PowerManager.reboot` (1), `Settings.System.putInt` (5), `putString` (4) | `SecurityException` without system rights |
| 4 | `JukeboxWheelListener` loads `libJB_WoodWheel_lib.so` in a try/catch | **verified** crash `UnsatisfiedLinkError` when first-time setup opened |
| 5 | `NetworkManager$4`: flavour `"moment"` → `"standard"` | **verified** fix: the Wi-Fi step dropped Wi-Fi, rejoined (in 1.5 s) and then waited for a broadcast while `ConnectivityManager` already said "connected". On Android 5 the network is validated first, so the check never matched and the step timed out after 25 s ("Kan geen verbinding maken met …"). The emulator flavour's shortcut completes when the tablet is already on the chosen network: join Wi-Fi in Android's settings first |
| 6 | `BeoPortalHelper$1`: a refused request completes the step | **verified**: BeoPortal answered "The product requested credentials for a service that is not attached" for the made-up serial. The tablet then lacks B&O's Deezer endpoint and TuneIn partner id; browsing through the speaker is unaffected |
| 7 | `nl.remoment.compat.VolumeKeys`: the Nexus volume keys play wheel touch, a ±2 step per key down (and per repeat while held), release; each for both faces | volume without a wheel. **Installed, not yet tried** |
| 8 | quick wins: MultiRoom page always shown (it was in the app all along, hidden unless the serial was `24052212`); analytics neither recorded nor uploaded; Logentries remote logging to `127.0.0.1`; auto-update off; no "what's new" / GDPR screens; sticky immersive full screen in every screen | **verified**: the app starts with them, auto-update reports off, full screen works |
| 9 | versionName `2.2.2.3900-nexus7` | visible in About |

### Install

```sh
adb install -r nexus7/out/JukeboxApp-nexus7.apk
adb shell am start -n com.bang_olufsen.beomoment/com.bang_olufsen.jukebox.ui.BootActivity
adb logcat -v time | grep -iE "beomoment|jukebox|AndroidRuntime"
```

Decline Play Protect's upload offer and choose *Install anyway* if it warns.

### Status (Nexus 7 grouper, Android 5.1.1)

**Verified:** installs; starts; language, country, keyboard; Wi-Fi (with patch 5); finds and attaches to the speaker; BeoPortal step passes (with patch 6); the DLNA harvest starts; the main screen with library covers, full screen (patch 8). **Not yet tried:** daily use, the MultiRoom page, the mood wheel, Deezer/TuneIn from the tablet, volume keys (patch 7).

Online services checked 2026-11-29 (plain public requests): B&O's Firebase `moods.json` answers (moods with their Deezer playlist ids), `api.deezer.com` answers, TuneIn's OPML directory answers, BeoPortal answered the app during setup.

---

## 12. API coverage: the app versus ReMoment Server's ASE driver

ReMoment Server (`~/Code/remomentserver`, `app/Integrations/BangOlufsen/Ase`) controls the same API. The tablet uses much that the driver does not:

| Missing in the driver | Value for a Moment without its tablet |
|---|---|
| `BeoContent` browsing (Deezer, DLNA, mood wheel, net radio) and playing any content item | high: the Moment experience |
| PlayPointer: jump to a queue item, seek | high |
| repeat/random as a state (the Moment's `List` has no toggle features; the queue reports `random` and `repeat`) | high |
| credentials + `BeoSecurity` sessions (speaker's Deezer/TuneIn login), secure Wi-Fi join | high after a reset |
| DLNA server selection and harvest (also feeds the mood wheel) | high |
| Deezer Flow vote, default volume, regional settings, idle/play timeout, line-in sensitivity | medium |
| buffer setup, linked products, association, software update, terms, logs, modules, factory reset | low |

The driver has a few things the app does not: snapshots (MyButtons), stand and motorized speaker, digits, volume range. Not on the Moment (from its API map): headphone volume (range 0/0), `System/Settings`, `remoteControlPairing`, `List/Shuffle`, `List/Repeat`.

**Plan:** `remomentserver/docs/architecture/ase-moment-features.md`: every feature behind a per-model `ase_features` list in `config/devices.php` (the Moment first), a per-device override (`php artisan ase:feature`) for trying them on the Essence, M3, M5, V1 and converter, phases (probe → gate → queue control → content → accounts → DLNA → settings → extras → other models) and a test matrix.

---

## 13. RemomentAndroid on the original tablet

`~/Code/RemomentAndroid` is a ReMoment remote styled after the original, installed as the HOME app on the broken tablet. Added: `TouchWheel` (volume ±2 through `PUT /volume` with coalesced steps and an on-screen number, play/pause, next/previous, thumbs as like, standby), matched by **scan code** in `dispatchKeyEvent`. **Unverified.**

Finding from the Nexus run: the **wood face reaches the app through `libJB_WoodWheel_lib.so`, not as key events**. So RemomentAndroid probably sees only the aluminium face. Check on the tablet with `adb shell getevent -lt` while turning the wheel. If the wood face is silent there, RemomentAndroid can load `/system/lib/libJB_WoodWheel_lib.so` through a class with the same name (`com.bang_olufsen.beomoment.model.notificationhandler.JukeboxWheelListener`, native `registerWoodWheelCallback()`, callback `onEvent(int)`), unless the driver needs system rights for its device node.

RemomentAndroid's mood wheel uses ReMoment's own audio analysis (arousal/valence). A "speaker mood wheel" mode would map a touched segment to the speaker's `moodWheelItem` (ids `0-<gracenote id>`, matching `moods.json`) once the server has `BeoContent` support (plan phases B and D).

---

## 14. Open questions and next steps

1. Install the volume-key build on the Nexus and try it.
2. Use the Nexus daily: mood wheel, DLNA browsing, Deezer through the speaker; collect any new crash from logcat and add a patch.
3. On the original tablet: `adb shell getevent -lt` for the wheel; decide how RemomentAndroid reads the wood face.
4. Real type and item numbers (from the label) for a cleaner BeoPortal registration; whether BeoPortal then hands out the Deezer/TuneIn credentials.
5. ReMoment Server: phase 0 probes on the Moment (seek unit, queue modify link while playing, one `playQueueItem` per content kind, encrypted password field name), then the plan's phases.
6. Whether Deezer, TuneIn and Gracenote still serve the Moment in 2026.

---

## Appendix A. Files

| Path | What |
|---|---|
| `bin/JukeboxApp.apk` | original app |
| `bin/JukeboxApp_src/` | jadx output (Java, resources) |
| `bin/JukeboxApp_smali/` | apktool output of the first attempt (only `DeviceInfoUtil` edited) |
| `bin/JukeboxApp_patched.apk` | first attempt: unsigned, placeholders, superseded |
| `PROGRESS.md` | device notes, root cause, what was ruled out |
| `nexus7/build.sh`, `nexus7/patch.py`, `nexus7/README.md` | the Nexus 7 build |
| `nexus7/out/JukeboxApp-nexus7.apk` | the result |
| `nexus7/nexus7.keystore` | signing key (keep) |
| `tools/apktool_2.11.1.jar` | apktool |
| `remomentserver/docs/architecture/ase-moment-features.md` | server plan |
| `remomentserver/storage/app/ase-maps/*-beosound-moment-soundheart.json` | the Moment's recorded API map |
| `RemomentAndroid/app/src/main/java/nl/djneo/remoment/android/TouchWheel.java` | wheel support in the remote |

## Appendix B. The Moment's API (recorded map, 119 paths)

`BeoContent/music/{deezerProfile,dlnaProfile,moodWheelProfile}`, `BeoContent/radio/netRadioProfile/favoriteList`; `BeoDevice` with `association/weak`, `bluetoothSettings/{device,deviceSettings}`, `credentials/credential` (services deezer, tuneIn, spotify, beoCloud), `dlnaSettings`, `factoryReset/{configurationState,factoryReset}`, `harvestSettings`, `lineInSettings`, `logReporting/*`, `modulesInformation`, `networkSettings/{wired,wireless,wireless/networks}`, `powerManagement/{idleTimeout,playTimeout,sleepTimer,standby}`, `productFriendlyName`, `regionalSettings/{country,dateTimeMode,language,region}`, `softwareUpdate/{mode,state}`, `termsAndConditions/acknowledgement`; `BeoHome/trigger/{timerList,triggerSequenceList}`; `BeoSecurity/Sessions`; `BeoZone/System/Products`; `BeoZone/Zone/{ActiveSources,Light,List,PlayQueue,PlayQueue/PlayPointer,Snapshot,Sound/{Adjustment,BufferSetup,Mode,SpeakerWiredSetup,SpeakerWirelessSetup,Volume},Sources,Stand,Stream/*}`.

Moment specifics: speaker volume range 20–50 (maximum editable up to 90); queue `supportedItems`: `track`, `album`, `artist`, `playList` (dlna, deezer), `station` (deezer, tuneIn), `favoriteList` (netRadio), `favoriteListStation`, `moodWheelItem`; supported media types include FLAC, AIFF, WAV, MP3, AAC/M4A and WMA.

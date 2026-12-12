#!/bin/sh
# Puts the Moment tablet back in shape after a /data wipe (see PROGRESS.md): installs our apps,
# restores the Jukebox app's setup, makes Jukebox the home app, stops B&O's launcher3 and switches on adb over Wi-Fi.
#
#   sh moment-setup.sh            # tablet on USB (and on the dock)
#   sh moment-setup.sh backup     # save the Jukebox app's setup now (confirm on the tablet)
#
# With more than one device attached (an emulator), pick the tablet first:
#   ANDROID_SERIAL=<serial from adb devices> sh moment-setup.sh   (USB)
#   ANDROID_SERIAL=<tablet ip>:5555 sh moment-setup.sh backup     (Wi-Fi)
#
# The backup file holds the speaker pairing; it stays on this Mac (backups/, not in git).
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
BACKUP="$HERE/backups/jukebox.ab"
JUKEBOX_APK="$HERE/nexus7/out/JukeboxApp-moment.apk"
REMOMENT_APK="$HOME/Code/ReMomentOnMoment/app/build/outputs/apk/debug/app-debug.apk"
DOOM_APK="$HOME/Code/MomentDoom/app/build/outputs/apk/debug/app-debug.apk"

echo "== waiting for the tablet"
adb wait-for-device

if [ "${1:-}" = backup ]; then
    mkdir -p "$HERE/backups"
    echo "== backup: tap 'Back up my data' on the tablet (leave the password empty)"
    adb backup -f "$BACKUP" nl.remoment.beomoment
    ls -l "$BACKUP"
    exit 0
fi

echo "== installing"
for apk in "$JUKEBOX_APK" "$REMOMENT_APK" "$DOOM_APK"; do
    if [ -f "$apk" ]; then adb install -r "$apk" | tail -1; else echo "missing, skipped: $apk"; fi
done

if [ -f "$BACKUP" ]; then
    echo "== restore: tap 'Restore my data' on the tablet (leave the password empty)"
    adb restore "$BACKUP"
fi

echo "== screen on for 10 minutes (Jukebox sets its own timeout once it runs)"
adb shell content update --uri content://settings/system --bind value:i:600000 --where "name=\'screen_off_timeout\'"
adb shell input keyevent 26 >/dev/null 2>&1 || true   # power key: wakes it if it was off

echo "== home: Jukebox, Always"
# Landscape chooser with Jukebox, LauncherActivity and ReMoment on Moment (screenshots/moment-home-chooser-3.png).
adb shell 'am force-stop com.bang_olufsen.beomoment; input keyevent 3; sleep 2; input tap 465 390; sleep 1; input tap 500 520'
sleep 2
if adb shell dumpsys package preferred | grep -q 'nl.remoment.beomoment/com.bang_olufsen.jukebox.ui.BootActivity'; then
    echo "   ok: Jukebox is the home app"
    # launcher3 has been running since boot, under our app. If our app dies, it comes to the front again and
    # restarts B&O's crashing app once a second (seen 2026-12-04). Stopped, Android goes straight back to our
    # HOME. Never force-stop our own app to test this: on 4.1 that floods HOME starts until the Watchdog
    # restarts Android.
    adb shell 'am force-stop com.bang_olufsen.launcher3; am force-stop com.bang_olufsen.beomoment; input keyevent 3'
    if adb shell ps | grep -q com.bang_olufsen.launcher3; then
        echo "   !! launcher3 still running"
    else
        echo "   ok: launcher3 stopped"
    fi
else
    echo "   NOT set: press Home on the tablet's screen chooser yourself: Jukebox, then Always"
fi

echo "== adb over Wi-Fi"
IP=$(adb shell getprop dhcp.wlan0.ipaddress | tr -d '\r')
adb tcpip 5555
sleep 3
if [ -n "$IP" ]; then adb connect "$IP:5555"; else echo "   no Wi-Fi address yet: join Wi-Fi, then adb connect <ip>:5555"; fi
echo "== done"

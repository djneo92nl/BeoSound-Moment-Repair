"""Patch a freshly decoded (apktool d) B&O Jukebox APK so it runs as a normal app on a Nexus 7 (2012).

Usage: python3 -I patch.py <decoded-dir>
Environment: SERIAL, TYPENUM, ITEMNUM (the values the B&O app normally reads from the tablet's
/bno partition; only used for B&O cloud registration, analytics and the About screen).

What it changes:
1. AndroidManifest.xml: drops android:sharedUserId="android.uid.system", so the APK can be
   signed with our own key and installed with adb.
2. DeviceInfoUtil: serial, type and item number are constants instead of ro.bno.* properties
   (BpProductInfo refuses a serial < 8, type < 4 or item < 7 characters and the app crashes at boot).
3. Calls that need system rights (set the clock / time zone, reboot, write system settings) go
   through a small helper that swallows the SecurityException instead of crashing.
4. versionName gets a "-nexus7" suffix, so the About screen shows which build runs.
"""

import glob
import os
import re
import sys

HELPER_CLASS = "Lnl/remoment/compat/Safe;"

HELPER_SMALI = """.class public final Lnl/remoment/compat/Safe;
.super Ljava/lang/Object;
.source "Safe.smali"

# Privileged calls of the B&O app, made harmless for a normal (non-system) app.

.method public static setTime(Landroid/app/AlarmManager;J)V
    .registers 4
    :try_start_0
    invoke-virtual {p0, p1, p2}, Landroid/app/AlarmManager;->setTime(J)V
    :try_end_0
    .catch Ljava/lang/RuntimeException; {:try_start_0 .. :try_end_0} :catch_0
    return-void
    :catch_0
    return-void
.end method

.method public static setTimeZone(Landroid/app/AlarmManager;Ljava/lang/String;)V
    .registers 2
    :try_start_0
    invoke-virtual {p0, p1}, Landroid/app/AlarmManager;->setTimeZone(Ljava/lang/String;)V
    :try_end_0
    .catch Ljava/lang/RuntimeException; {:try_start_0 .. :try_end_0} :catch_0
    return-void
    :catch_0
    return-void
.end method

.method public static reboot(Landroid/os/PowerManager;Ljava/lang/String;)V
    .registers 2
    :try_start_0
    invoke-virtual {p0, p1}, Landroid/os/PowerManager;->reboot(Ljava/lang/String;)V
    :try_end_0
    .catch Ljava/lang/RuntimeException; {:try_start_0 .. :try_end_0} :catch_0
    return-void
    :catch_0
    return-void
.end method

.method public static putInt(Landroid/content/ContentResolver;Ljava/lang/String;I)Z
    .registers 4
    :try_start_0
    invoke-static {p0, p1, p2}, Landroid/provider/Settings$System;->putInt(Landroid/content/ContentResolver;Ljava/lang/String;I)Z
    move-result v0
    :try_end_0
    .catch Ljava/lang/RuntimeException; {:try_start_0 .. :try_end_0} :catch_0
    return v0
    :catch_0
    const/4 v0, 0x0
    return v0
.end method

.method public static putString(Landroid/content/ContentResolver;Ljava/lang/String;Ljava/lang/String;)Z
    .registers 4
    :try_start_0
    invoke-static {p0, p1, p2}, Landroid/provider/Settings$System;->putString(Landroid/content/ContentResolver;Ljava/lang/String;Ljava/lang/String;)Z
    move-result v0
    :try_end_0
    .catch Ljava/lang/RuntimeException; {:try_start_0 .. :try_end_0} :catch_0
    return v0
    :catch_0
    const/4 v0, 0x0
    return v0
.end method
"""

# (pattern of the original call, replacement target, expected number of call sites)
CALLS = [
    (r"invoke-virtual(/range)? (\{[^}]*\}), Landroid/app/AlarmManager;->setTime\(J\)V",
     HELPER_CLASS + "->setTime(Landroid/app/AlarmManager;J)V", 4),
    (r"invoke-virtual(/range)? (\{[^}]*\}), Landroid/app/AlarmManager;->setTimeZone\(Ljava/lang/String;\)V",
     HELPER_CLASS + "->setTimeZone(Landroid/app/AlarmManager;Ljava/lang/String;)V", 2),
    (r"invoke-virtual(/range)? (\{[^}]*\}), Landroid/os/PowerManager;->reboot\(Ljava/lang/String;\)V",
     HELPER_CLASS + "->reboot(Landroid/os/PowerManager;Ljava/lang/String;)V", 1),
    (r"invoke-static(/range)? (\{[^}]*\}), Landroid/provider/Settings\$System;->putInt\(Landroid/content/ContentResolver;Ljava/lang/String;I\)Z",
     HELPER_CLASS + "->putInt(Landroid/content/ContentResolver;Ljava/lang/String;I)Z", 5),
    (r"invoke-static(/range)? (\{[^}]*\}), Landroid/provider/Settings\$System;->putString\(Landroid/content/ContentResolver;Ljava/lang/String;Ljava/lang/String;\)Z",
     HELPER_CLASS + "->putString(Landroid/content/ContentResolver;Ljava/lang/String;Ljava/lang/String;)Z", 4),
]


def fail(msg):
    sys.exit("patch.py: " + msg)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def patch_manifest(root):
    path = os.path.join(root, "AndroidManifest.xml")
    text = read(path)
    new = text.replace(' android:sharedUserId="android.uid.system"', "")
    if new == text:
        fail("sharedUserId not found in the manifest")
    write(path, new)
    print("manifest: sharedUserId removed")


def constant_getter(text, name, value):
    pattern = re.compile(
        r"(\.method public static " + name + r"\(\)Ljava/lang/String;\n).*?(\.end method)", re.S)
    body = '    .registers 1\n\n    const-string v0, "%s"\n\n    return-object v0\n' % value
    new, n = pattern.subn(lambda m: m.group(1) + body + m.group(2), text)
    if n != 1:
        fail("DeviceInfoUtil.%s not found" % name)
    return new


def patch_device_info(root, serial, typenum, itemnum):
    path = os.path.join(root, "smali", "com", "bang_olufsen", "jukebox", "util", "DeviceInfoUtil.smali")
    text = read(path)
    text = constant_getter(text, "getSerialNumber", serial)
    text = constant_getter(text, "getTypeNumber", typenum)
    text = constant_getter(text, "getItemNumber", itemnum)
    write(path, text)
    print("DeviceInfoUtil: serial=%s typenum=%s itemnum=%s" % (serial, typenum, itemnum))


def patch_calls(root):
    helper_dir = os.path.join(root, "smali", "nl", "remoment", "compat")
    os.makedirs(helper_dir, exist_ok=True)
    write(os.path.join(helper_dir, "Safe.smali"), HELPER_SMALI)

    counts = [0] * len(CALLS)
    for dirpath, _, files in os.walk(root):
        if not os.path.basename(dirpath).startswith("smali") and "/smali" not in dirpath:
            continue
        for name in files:
            if not name.endswith(".smali") or name == "Safe.smali":
                continue
            path = os.path.join(dirpath, name)
            text = read(path)
            changed = text
            for i, (pattern, target, _) in enumerate(CALLS):
                changed, n = re.subn(
                    pattern,
                    lambda m, t=target: "invoke-static%s %s, %s" % (m.group(1) or "", m.group(2), t),
                    changed)
                counts[i] += n
            if changed != text:
                write(path, changed)

    for (pattern, target, expected), n in zip(CALLS, counts):
        label = target.split("->")[1].split("(")[0]
        print("wrapped %-12s %d call(s)" % (label, n))
        if n != expected:
            fail("expected %d call(s) of %s, found %d: the APK is not the one this script was written for"
                 % (expected, label, n))


def patch_wheel_library(root):
    """The wood wheel's driver is a library in the Moment tablet's /system/lib, not in the APK:
    loading it is wrapped in a try/catch so its absence only means no wheel."""
    path = os.path.join(root, "smali", "com", "bang_olufsen", "beomoment", "model",
                        "notificationhandler", "JukeboxWheelListener.smali")
    text = read(path)
    load = '    const-string v0, "JB_WoodWheel_lib"\n'
    if text.count(load) != 1:
        fail("wheel library load not found in JukeboxWheelListener")
    text = text.replace(load, "    :try_start_wheel\n" + load)
    pattern = re.compile(
        r"(    invoke-virtual \{p0\}, Lcom/bang_olufsen/beomoment/model/notificationhandler/JukeboxWheelListener;"
        r"->registerWoodWheelCallback\(\)V\n)(\s*\.line \d+\n)?(\s*return-void\n)")
    text, n = pattern.subn(
        lambda m: m.group(1)
        + "    :try_end_wheel\n"
        + "    .catch Ljava/lang/Throwable; {:try_start_wheel .. :try_end_wheel} :catch_wheel\n"
        + (m.group(2) or "") + m.group(3)
        + "    :catch_wheel\n    return-void\n",
        text)
    if n != 1:
        fail("wheel callback registration not found in JukeboxWheelListener")
    write(path, text)
    print("JukeboxWheelListener: missing wheel library tolerated")


def patch_wifi_connect(root):
    """The first-time setup always drops Wi-Fi and joins the chosen network again, then waits for a
    broadcast saying Wi-Fi is connected *while* ConnectivityManager already reports it connected.
    On Android 4.1 that holds; from 5.0 Android first validates the network, so the broadcast comes
    too early, the check fails and the setup times out after 25 s ("Kan geen verbinding maken").
    The code already skips the reconnect when the tablet is on that network, but only on B&O's
    emulator flavour ("moment".equalsIgnoreCase("standard")): make the flavour "standard", so the
    step completes when the tablet is already on the chosen Wi-Fi (join it in Android's settings)."""
    path = os.path.join(root, "smali", "com", "bang_olufsen", "jukebox", "os", "NetworkManager$4.smali")
    text = read(path)
    old = '    const-string v5, "moment"\n'
    if text.count(old) != 1 or '"Simulating connection on emulator..."' not in text:
        fail("Wi-Fi connect flavour check not found in NetworkManager$4")
    write(path, text.replace(old, '    const-string v5, "standard"\n'))
    print("NetworkManager: setup Wi-Fi step accepts the network the tablet is already on")


def patch_beoportal_step(root):
    """The setup's BeoPortal step asks B&O's cloud for the Deezer and TuneIn endpoints of this
    product; with a made-up serial the cloud answers "The product requested credentials for a
    service that is not attached" and the setup cannot go on. Let the step complete anyway: the
    tablet then has no B&O Deezer endpoint / TuneIn partner id (its own Deezer and TuneIn browsing
    may fail), everything that goes through the speaker is unaffected."""
    path = os.path.join(root, "smali", "com", "bang_olufsen", "jukebox", "settings", "BeoPortalHelper$1.smali")
    text = read(path)
    old = "    invoke-static {v1}, Lrx/Completable;->error(Ljava/lang/Throwable;)Lrx/Completable;\n"
    if text.count(old) != 1:
        fail("BeoPortal setup error path not found in BeoPortalHelper$1")
    write(path, text.replace(old, "    invoke-static {}, Lrx/Completable;->complete()Lrx/Completable;\n"))
    print("BeoPortalHelper: setup step completes when BeoPortal refuses")


VOLUME_KEYS_SMALI = """.class public final Lnl/remoment/compat/VolumeKeys;
.super Ljava/lang/Object;
.source "VolumeKeys.smali"

# The Nexus volume keys as the Moment's touch wheel: a press is wheel touch, one volume step per
# key down (also the repeats while held), wheel release on key up. They go in through
# KeyEventManager.onEvent(int), the path of B&O's wheel library, as B&O key codes. Each event is
# sent for both wheel faces (wood 221/222/234/237, aluminium 228/229/235/238); TouchWheelManager
# keeps only the face its OrientationManager says is up. Volume moves only while "touched", 2 per step.

.method public static handle(Lcom/bang_olufsen/jukebox/sensor/KeyEventManager;Landroid/view/KeyEvent;)Z
    .registers 6

    invoke-virtual {p1}, Landroid/view/KeyEvent;->getKeyCode()I
    move-result v0
    const/16 v1, 0x18
    if-eq v0, v1, :up
    const/16 v1, 0x19
    if-eq v0, v1, :down
    const/4 v0, 0x0
    return v0

    :up
    const/16 v2, 0xdd
    const/16 v3, 0xe4
    goto :have

    :down
    const/16 v2, 0xde
    const/16 v3, 0xe5

    :have
    invoke-virtual {p1}, Landroid/view/KeyEvent;->getAction()I
    move-result v0
    if-nez v0, :not_down

    invoke-virtual {p1}, Landroid/view/KeyEvent;->getRepeatCount()I
    move-result v0
    if-nez v0, :step
    const/16 v1, 0xea
    invoke-virtual {p0, v1}, Lcom/bang_olufsen/jukebox/sensor/KeyEventManager;->onEvent(I)V
    const/16 v1, 0xeb
    invoke-virtual {p0, v1}, Lcom/bang_olufsen/jukebox/sensor/KeyEventManager;->onEvent(I)V

    :step
    invoke-virtual {p0, v2}, Lcom/bang_olufsen/jukebox/sensor/KeyEventManager;->onEvent(I)V
    invoke-virtual {p0, v3}, Lcom/bang_olufsen/jukebox/sensor/KeyEventManager;->onEvent(I)V
    goto :done

    :not_down
    const/4 v1, 0x1
    if-ne v0, v1, :done
    const/16 v1, 0xed
    invoke-virtual {p0, v1}, Lcom/bang_olufsen/jukebox/sensor/KeyEventManager;->onEvent(I)V
    const/16 v1, 0xee
    invoke-virtual {p0, v1}, Lcom/bang_olufsen/jukebox/sensor/KeyEventManager;->onEvent(I)V

    :done
    const/4 v0, 0x1
    return v0
.end method
"""


def patch_volume_keys(root):
    """No touch wheel on a Nexus: its volume keys set the speaker's volume through the wheel's code
    (and no longer the tablet's own media volume while the app is in front)."""
    helper_dir = os.path.join(root, "smali", "nl", "remoment", "compat")
    os.makedirs(helper_dir, exist_ok=True)
    write(os.path.join(helper_dir, "VolumeKeys.smali"), VOLUME_KEYS_SMALI)

    path = os.path.join(root, "smali", "com", "bang_olufsen", "jukebox", "sensor", "KeyEventManager.smali")
    text = read(path)
    head = ".method public onEvent(Landroid/view/KeyEvent;)Z\n    .locals 5\n"
    start = text.find(head)
    prologue = text.find("    .prologue\n", start)
    if start < 0 or prologue < 0:
        fail("KeyEventManager.onEvent(KeyEvent) not found")
    prologue += len("    .prologue\n")
    hook = ("    invoke-static {p0, p1}, Lnl/remoment/compat/VolumeKeys;->handle("
            "Lcom/bang_olufsen/jukebox/sensor/KeyEventManager;Landroid/view/KeyEvent;)Z\n"
            "    move-result v0\n"
            "    if-eqz v0, :volume_keys_not_handled\n"
            "    return v0\n"
            "    :volume_keys_not_handled\n")
    write(path, text[:prologue] + hook + text[prologue:])
    print("KeyEventManager: volume keys act as the touch wheel")


def smali_path(root, cls):
    """smali/<pkg>/<Class>.smali for a class name like com.bang_olufsen.jukebox.ui.BaseActivity."""
    return os.path.join(root, "smali", *cls.split(".")) + ".smali"


def replace_method_body(root, cls, method, body):
    """Replace a method's whole body (between its .method line and .end method)."""
    path = smali_path(root, cls)
    text = read(path)
    pattern = re.compile(r"(^\.method [^\n]*\b" + re.escape(method) + r"\n).*?(^\.end method)", re.S | re.M)
    new, n = pattern.subn(lambda m: m.group(1) + body + m.group(2), text)
    if n != 1:
        fail("method %s not found in %s" % (method, cls))
    write(path, new)


def replace_once(root, cls, old, new):
    path = smali_path(root, cls)
    text = read(path)
    if text.count(old) != 1:
        fail("%r not found once in %s" % (old.strip(), cls))
    write(path, text.replace(old, new))


RETURN_VOID = "    .locals 0\n\n    return-void\n"
RETURN_FALSE = "    .locals 1\n\n    const/4 v0, 0x0\n\n    return v0\n"

IMMERSIVE_SMALI = """.class public final Lnl/remoment/compat/Immersive;
.super Ljava/lang/Object;
.source "Immersive.smali"

# Full screen without Android's status and navigation bars (the Moment tablet has none):
# IMMERSIVE_STICKY | LAYOUT_FULLSCREEN | LAYOUT_HIDE_NAVIGATION | LAYOUT_STABLE | FULLSCREEN |
# HIDE_NAVIGATION = 0x1706. A swipe from the edge shows the bars for a moment. Before Android 4.4
# the sticky flag is unknown and ignored.

.method public static apply(Landroid/app/Activity;)V
    .registers 3
    invoke-virtual {p0}, Landroid/app/Activity;->getWindow()Landroid/view/Window;
    move-result-object v0
    invoke-virtual {v0}, Landroid/view/Window;->getDecorView()Landroid/view/View;
    move-result-object v0
    const/16 v1, 0x1706
    invoke-virtual {v0, v1}, Landroid/view/View;->setSystemUiVisibility(I)V
    return-void
.end method
"""


def patch_quick_wins(root):
    """Small improvements for a Nexus 7: show the MultiRoom page, stop phoning home, no self-update,
    no "what's new"/GDPR screens, full screen."""
    # The MultiRoom page was only shown on test unit 24052212 (getCount() 5 instead of 4).
    replace_method_body(root, "com.bang_olufsen.jukebox.ui.MainActivity$VerticalPagerAdapter", "getCount()I",
                        "    .locals 1\n\n    const/4 v0, 0x5\n\n    return v0\n")
    print("MainActivity: MultiRoom page shown")

    # Analytics: record nothing, never schedule the upload, and the upload URL leads nowhere.
    replace_method_body(root, "com.bang_olufsen.jukebox.analytics.AnalyticsEvent", "register()V", RETURN_VOID)
    replace_method_body(root, "com.bang_olufsen.jukebox.analytics.AnalyticsAlarmReceiver",
                        "startAlarm(Landroid/content/Context;)V", RETURN_VOID)
    replace_once(root, "com.bang_olufsen.jukebox.analytics.AnalyticsService",
                 '"https://cloud.bang-olufsen.com/api/v1/analytics"', '"http://127.0.0.1:9/"')
    print("analytics: off")

    # Remote logging (Logentries, logs tagged with the serial): its appender is used in several
    # places, so it stays, but its host is this tablet. Logcat and the local log files are unchanged.
    replace_once(root, "com.logentries.net.LogentriesClient",
                 '    const-string v0, "data.logentries.com"\n', '    const-string v0, "127.0.0.1"\n')
    print("remote logging: off")

    # Self-update: B&O's tablet OTA reboots into recovery with a package for the Moment tablet.
    replace_method_body(root, "com.bang_olufsen.jukebox.software_update.UpdateManager",
                        "isAutoUpdateEnabled()Z", RETURN_FALSE)
    replace_method_body(root, "com.bang_olufsen.jukebox.software_update.UpdateManager",
                        "scheduleAutoSoftwareUpdate()V", RETURN_VOID)
    # "What's new" after an update, and the GDPR acceptance it leads to.
    replace_method_body(root, "com.bang_olufsen.jukebox.software_update.UpdateManager",
                        "shouldShowWhatsNew()Z", RETURN_FALSE)
    print("self-update and what's new: off")

    # Full screen in every app screen (BaseActivity), no adb policy_control needed.
    helper_dir = os.path.join(root, "smali", "nl", "remoment", "compat")
    os.makedirs(helper_dir, exist_ok=True)
    write(os.path.join(helper_dir, "Immersive.smali"), IMMERSIVE_SMALI)
    path = smali_path(root, "com.bang_olufsen.jukebox.ui.BaseActivity")
    text = read(path)
    if "onWindowFocusChanged(Z)V" in text:
        fail("BaseActivity already has onWindowFocusChanged")
    text += """
.method public onWindowFocusChanged(Z)V
    .locals 0

    invoke-super {p0, p1}, Landroid/support/v7/app/AppCompatActivity;->onWindowFocusChanged(Z)V

    if-eqz p1, :not_focused

    invoke-static {p0}, Lnl/remoment/compat/Immersive;->apply(Landroid/app/Activity;)V

    :not_focused
    return-void
.end method
"""
    write(path, text)
    print("BaseActivity: full screen")


ORIGINAL_PACKAGE = "com.bang_olufsen.beomoment"


def patch_package(root, package):
    """On the original Moment tablet the B&O app stays installed (platform-signed in /system), so an
    APK signed with our key cannot replace it: install beside it under another package name. apktool
    renames the manifest package at build time and keeps the resources' package (R ids unchanged);
    the content provider authority and a process-name lookup carry the package name and follow it."""
    if package == ORIGINAL_PACKAGE:
        return
    if not re.match(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$", package):
        fail("PACKAGE %r is not a valid package name" % package)

    path = os.path.join(root, "apktool.yml")
    text = read(path)
    new, n = re.subn(r"renameManifestPackage: [^\n]*", "renameManifestPackage: " + package, text)
    if n != 1:
        fail("renameManifestPackage not found in apktool.yml")
    write(path, new)

    authority = ORIGINAL_PACKAGE + ".image"
    manifest = os.path.join(root, "AndroidManifest.xml")
    text = read(manifest)
    old = 'android:authorities="%s"' % authority
    if text.count(old) != 1:
        fail("provider authority not found in the manifest")
    write(manifest, text.replace(old, 'android:authorities="%s.image"' % package))

    path = smali_path(root, "com.bang_olufsen.jukebox.image.ComposedImageProvider")
    text = read(path)
    if text.count('"%s"' % authority) != 2:
        fail("provider authority not found twice in ComposedImageProvider")
    write(path, text.replace('"%s"' % authority, '"%s.image"' % package))

    replace_once(root, "com.bang_olufsen.jukebox.diagnostics.HealthCheckManager",
                 '    const-string v6, "%s"\n' % ORIGINAL_PACKAGE, '    const-string v6, "%s"\n' % package)
    print("package: %s (provider %s.image)" % (package, package))


def patch_version(root, variant):
    path = os.path.join(root, "apktool.yml")
    text = read(path)
    new, n = re.subn(r"(versionName: )'?([0-9.]+)'?", r"\g<1>\2-" + variant, text)
    if n != 1:
        fail("versionName not found in apktool.yml")
    write(path, new)
    print("versionName: -%s suffix" % variant)


def patch_home(root):
    """Moment only: BootActivity also answers HOME, so it can replace B&O's launcher3, which restarts
    the crashing original app about once a second and buries everything else on screen."""
    path = os.path.join(root, "AndroidManifest.xml")
    text = read(path)
    old = ('<category android:name="android.intent.category.LAUNCHER"/>\n'
           '            </intent-filter>\n'
           '        </activity>\n'
           '        <activity android:label="@string/jukebox" android:name="com.bang_olufsen.jukebox.ui.rescue.RescueActivity"')
    if text.count(old) != 1:
        fail("BootActivity intent filter not found")
    new = old.replace('</intent-filter>', '</intent-filter>\n'
                      '            <intent-filter>\n'
                      '                <action android:name="android.intent.action.MAIN"/>\n'
                      '                <category android:name="android.intent.category.HOME"/>\n'
                      '                <category android:name="android.intent.category.DEFAULT"/>\n'
                      '            </intent-filter>', 1)
    write(path, text.replace(old, new))
    print("BootActivity: HOME intent filter")

    # Home hands over to ReMoment on Moment when the user chose it (nl.remoment.compat.HomeSwitch, from compat/).
    replace_once(root, "com.bang_olufsen.jukebox.ui.BootActivity",
                 "    invoke-super {p0, p1}, Landroid/support/v7/app/AppCompatActivity;->onCreate(Landroid/os/Bundle;)V\n",
                 "    invoke-super {p0, p1}, Landroid/support/v7/app/AppCompatActivity;->onCreate(Landroid/os/Bundle;)V\n\n"
                 "    invoke-static {p0}, Lnl/remoment/compat/HomeSwitch;->onBoot(Landroid/app/Activity;)Z\n\n"
                 "    move-result v4\n\n"
                 "    if-eqz v4, :remoment_no_switch\n\n"
                 "    return-void\n\n"
                 "    :remoment_no_switch\n")

    # Settings > General: a ReMoment section with the switch and the adb button (nl.remoment.compat.SwitchButton).
    path = os.path.join(root, "res", "layout", "fragment_settings_general.xml")
    text = read(path)
    end = "    </LinearLayout>\n</ScrollView>"
    if text.count(end) != 1:
        fail("end of fragment_settings_general.xml not found")
    section = (
        '        <TextView android:layout_gravity="left" android:layout_width="wrap_content" android:layout_height="wrap_content" android:text="ReMoment" style="@style/SettingsLabel.Headline" />\n'
        '        <TextView android:enabled="false" android:layout_gravity="left" android:layout_width="wrap_content" android:layout_height="wrap_content" android:text="Switch this tablet to ReMoment on Moment; its settings switch back. adb: USB debugging, and the address for adb connect." style="@style/SettingsText.Description" />\n'
        '        <LinearLayout android:orientation="horizontal" android:layout_width="fill_parent" android:layout_height="wrap_content" android:layout_marginTop="@dimen/settings_spacing_large" android:weightSum="29.0">\n'
        '            <nl.remoment.compat.SwitchButton android:tag="remoment" android:layout_width="0.0dip" android:text="Use ReMoment" android:layout_weight="11.0" style="@style/SettingsButton" />\n'
        '            <View android:layout_width="0.0dip" android:layout_height="wrap_content" android:layout_weight="1.0" />\n'
        '            <nl.remoment.compat.SwitchButton android:tag="adb" android:layout_width="0.0dip" android:text="adb" android:layout_weight="5.0" style="@style/SettingsButton" />\n'
        '        </LinearLayout>\n')
    write(path, text.replace(end, section + end))
    print("BootActivity: ReMoment hand-over; Settings > General: ReMoment switch and adb button")


MRP = "Lcom/bang_olufsen/jukebox/multiroom/MultiRoomProduct;"
MRPM = "Lcom/bang_olufsen/jukebox/multiroom/MultiRoomProductManager;"
SOURCE = "Lcom/bang_olufsen/bnrc/zone/resources/source/Source;"
SOURCE_PRODUCT = "Lcom/bang_olufsen/bnrc/zone/resources/source/Source$Product;"
LINK = "Lcom/bang_olufsen/jukebox/ui/browse/link/"

MRP_METHODS = """
# --- added by patch.py (join us) ---
.method public isListable()Z
    .locals 1
    iget-boolean v0, p0, {MRP}->mIsAvailable:Z
    if-eqz v0, :no
    iget-boolean v0, p0, {MRP}->mIsIntegrated:Z
    if-nez v0, :no
    const/4 v0, 0x1
    return v0
    :no
    const/4 v0, 0x0
    return v0
.end method

# The jid of the product whose source this product plays; "" when it plays nothing (idle products).
.method public getSourceJid()Ljava/lang/String;
    .locals 1
    iget-object v0, p0, {MRP}->mSource:{SOURCE}
    if-eqz v0, :none
    iget-object v0, v0, {SOURCE}->product:{SOURCE_PRODUCT}
    if-eqz v0, :none
    iget-object v0, v0, {SOURCE_PRODUCT}->jid:Ljava/lang/String;
    return-object v0
    :none
    const-string v0, ""
    return-object v0
.end method

.method public getBaseUrl()Ljava/lang/String;
    .locals 1
    iget-object v0, p0, {MRP}->mRawProduct:Lcom/bang_olufsen/bnrc/BnrProduct;
    invoke-virtual {v0}, Lcom/bang_olufsen/bnrc/BnrProduct;->baseUrl()Ljava/lang/String;
    move-result-object v0
    return-object v0
.end method
"""

MRPM_METHODS = """
# --- added by patch.py (join us) ---
.method public getAttachedBaseUrl()Ljava/lang/String;
    .locals 1
    iget-object v0, p0, {MRPM}->mAttachedProduct:Lcom/bang_olufsen/bnrc/BnrProduct;
    if-eqz v0, :none
    invoke-virtual {v0}, Lcom/bang_olufsen/bnrc/BnrProduct;->baseUrl()Ljava/lang/String;
    move-result-object v0
    return-object v0
    :none
    const/4 v0, 0x0
    return-object v0
.end method

.method public computeListableProductsCount()I
    .locals 3
    const/4 v0, 0x0
    iget-object v1, p0, {MRPM}->mProducts:Ljava/util/Map;
    invoke-interface {v1}, Ljava/util/Map;->keySet()Ljava/util/Set;
    move-result-object v1
    invoke-interface {v1}, Ljava/util/Set;->iterator()Ljava/util/Iterator;
    move-result-object v1
    :loop
    invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
    move-result v2
    if-eqz v2, :done
    invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v2
    check-cast v2, {MRP}
    invoke-virtual {v2}, {MRP}->isListable()Z
    move-result v2
    if-eqz v2, :loop
    add-int/lit8 v0, v0, 0x1
    goto :loop
    :done
    return v0
.end method
"""

ON_ITEM_TAPPED = """
# --- added by patch.py (join us): a playing product is linked as before (we join it), an idle one joins us ---
.method protected onItemTapped(I)V
    .locals 4
    iget-object v0, p0, {LINK}ProductListPage;->mAdapter:{LINK}ProductListAdapter;
    invoke-virtual {v0, p1}, {LINK}ProductListAdapter;->getItem(I){MRP}
    move-result-object v0
    invoke-virtual {v0}, {MRP}->isLinkable()Z
    move-result v1
    if-eqz v1, :join
    invoke-virtual {p0, p1}, {LINK}ProductListPage;->onItemTappedLink(I)V
    return-void
    :join
    invoke-virtual {p0}, {LINK}ProductListPage;->getParent()Lcom/bang_olufsen/jukebox/ui/browse/BaseBrowseViewStackAdapter;
    move-result-object v1
    check-cast v1, {LINK}LinkViewStackAdapter;
    invoke-virtual {v1}, {LINK}LinkViewStackAdapter;->getMultiRoomManager(){MRPM}
    move-result-object v1
    invoke-virtual {v1}, {MRPM}->getAttachedBaseUrl()Ljava/lang/String;
    move-result-object v1
    invoke-virtual {v0}, {MRP}->getBaseUrl()Ljava/lang/String;
    move-result-object v2
    invoke-virtual {v0}, {MRP}->getName()Ljava/lang/String;
    move-result-object v3
    invoke-static {v1, v2, v3}, Lnl/remoment/compat/JoinUs;->join(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)V
    return-void
.end method
"""


def fill(template):
    return (template.replace("{MRPM}", MRPM).replace("{MRP}", MRP).replace("{SOURCE_PRODUCT}", SOURCE_PRODUCT)
            .replace("{SOURCE}", SOURCE).replace("{LINK}", LINK))


def patch_join_us(root):
    """Link tab: list every B&O product of the BeoLink system, not only the playing ones. Tapping a playing
    product links to it as before; tapping an idle one makes it join what we play (nl.remoment.compat.JoinUs)."""
    for cls, methods in (("com.bang_olufsen.jukebox.multiroom.MultiRoomProduct", MRP_METHODS),
                         ("com.bang_olufsen.jukebox.multiroom.MultiRoomProductManager", MRPM_METHODS)):
        path = smali_path(root, cls)
        write(path, read(path) + fill(methods))

    # The list and its updates: listable (available, not integrated) instead of linkable.
    for cls in ("ProductListPage$1", "ProductListPage$2"):
        replace_once(root, "com.bang_olufsen.jukebox.ui.browse.link." + cls,
                     MRP + "->isLinkable()Z", MRP + "->isListable()Z")
    replace_once(root, "com.bang_olufsen.jukebox.ui.browse.link.LinkViewStackAdapter$1",
                 MRPM + "->computeLinkableProductsCount()I", MRPM + "->computeListableProductsCount()I")

    # getSource().product.jid crashes for idle products (no source): use the null-safe getSourceJid().
    jid_chain = re.compile(
        r"invoke-virtual \{(\w+)\}, " + re.escape(MRP + "->getSource()" + SOURCE) + r"\n\n"
        r"    move-result-object (\w+)\n\n"
        r"    iget-object \2, \2, " + re.escape(SOURCE + "->product:" + SOURCE_PRODUCT) + r"\n\n"
        r"    iget-object \2, \2, " + re.escape(SOURCE_PRODUCT + "->jid:Ljava/lang/String;"))
    total = 0
    for cls in ("ProductListAdapter", "ProductListAdapter$ProductViewHolder", "ProductListPage"):
        path = smali_path(root, "com.bang_olufsen.jukebox.ui.browse.link." + cls)
        text, n = jid_chain.subn(lambda m: "invoke-virtual {%s}, %s->getSourceJid()Ljava/lang/String;\n\n"
                                           "    move-result-object %s" % (m.group(1), MRP, m.group(2)), read(path))
        write(path, text)
        total += n
    if total != 4:
        fail("expected 4 getSource().product.jid chains in the link tab, found %d" % total)

    # Taps: keep the original as onItemTappedLink, put the dispatcher in front.
    replace_once(root, "com.bang_olufsen.jukebox.ui.browse.link.ProductListPage",
                 ".method protected onItemTapped(I)V", ".method protected onItemTappedLink(I)V")
    path = smali_path(root, "com.bang_olufsen.jukebox.ui.browse.link.ProductListPage")
    write(path, read(path) + fill(ON_ITEM_TAPPED))
    print("link tab: all BeoLink products listed; tapping an idle one makes it join us")


def patch_now_playing_art(root):
    """Now playing shows only the artist's image; fall back to the album, then the track image when the artist
    has none (nl.remoment.compat.Art). A DLNA library like ReMoment has album covers but no artist pictures."""
    cls = "com.bang_olufsen.jukebox.playback.model.metadata.MusicMetadata"
    image = "Lcom/bang_olufsen/bnrc/common/Image;"
    data = "Lcom/bang_olufsen/bnrc/notifications/Notifications$BnrNowPlayingStoredMusicNotification$Data;"
    # From the hub's now-playing notification (v0 holds the notification data).
    replace_once(root, cls,
                 "    iget-object v12, v0, %s->artistImage:%s\n" % (data, image),
                 "    invoke-static {v0}, Lnl/remoment/compat/Art;->storedMusic(Ljava/lang/Object;)Ljava/lang/Object;\n\n"
                 "    move-result-object v12\n\n"
                 "    check-cast v12, %s\n" % image)
    # From a play-queue track (v12 the main artist, p1 the track).
    replace_once(root, cls,
                 "    iget-object v0, v12, Lcom/bang_olufsen/bnrc/content/models/Artist;->image:%s\n" % image,
                 "    invoke-static {v12, p1}, Lnl/remoment/compat/Art;->track(Ljava/lang/Object;Ljava/lang/Object;)"
                 "Ljava/lang/Object;\n\n"
                 "    move-result-object v0\n\n"
                 "    check-cast v0, %s\n" % image)
    # From a play-queue track without an artists list (only artistName): the original sets no image at all.
    replace_once(root, cls,
                 "    const/4 v10, 0x0\n\n    .line 115\n",
                 "    const/4 v0, 0x0\n\n"
                 "    invoke-static {v0, p1}, Lnl/remoment/compat/Art;->track(Ljava/lang/Object;Ljava/lang/Object;)"
                 "Ljava/lang/Object;\n\n"
                 "    move-result-object v0\n\n"
                 "    check-cast v0, %s\n\n"
                 "    invoke-static {v0}, Lcom/bang_olufsen/jukebox/bnrc/ContentConverter;->fromBnrModel(%s)"
                 "Lcom/bang_olufsen/model/Image;\n\n"
                 "    move-result-object v10\n\n"
                 "    .line 115\n" % (image, image))
    print("now playing: album / track art when the artist has no image")


def patch_playback_buttons(root):
    """Nexus 7 only: shows B&O's hidden debug panel on the now-playing screen as Previous / Play-Pause / Next.
    Its buttons already call PlaybackManager.backward(), togglePlayPause() and forward(). ButterKnife binds all
    seven buttons as required views, so the debug ones (queue, votes) stay in the layout, hidden."""
    # Every copy of the layout: Android 4.2+ uses layout-v17, older ones layout/.
    paths = sorted(glob.glob(os.path.join(root, "res", "layout*", "fragment_now_playing.xml")))
    if len(paths) != 2:
        fail("fragment_now_playing.xml: expected 2 copies (layout, layout-v17), found %d" % len(paths))

    def hidden(name):
        return ('        <View android:id="@id/%s_dummy_button" android:visibility="gone"'
                ' android:layout_width="0.0dip" android:layout_height="0.0dip" />\n' % name)

    def button(name, icon, label):
        return ('        <ImageButton android:id="@id/%s_dummy_button" android:layout_width="96.0dip"'
                ' android:layout_height="96.0dip" android:src="@android:drawable/%s" android:scaleType="fitCenter"'
                ' android:padding="16.0dip" android:contentDescription="%s"'
                ' style="?android:attr/borderlessButtonStyle" />\n' % (name, icon, label))

    panel = ('<LinearLayout android:orientation="horizontal" android:layout_gravity="bottom|right"'
             ' android:id="@id/debug_touch_wheel_buttons" android:layout_width="wrap_content"'
             ' android:layout_height="wrap_content" android:layout_margin="@dimen/activity_margin_horizontal">\n'
             + hidden("clear_play_queue") + hidden("refetch_queue") + hidden("vote_up") + hidden("vote_down")
             + button("backward", "ic_media_previous", "Previous")
             + button("play", "ic_media_play", "Play/Pause")
             + button("forward", "ic_media_next", "Next")
             + '    </LinearLayout>')
    for path in paths:
        text = read(path)
        m = re.search(r'<GridLayout [^>]*android:id="@id/debug_touch_wheel_buttons".*?</GridLayout>', text, re.S)
        if not m:
            fail("%s: debug_touch_wheel_buttons panel not found" % path)
        for name in ("clear_play_queue", "refetch_queue", "backward", "forward", "vote_up", "vote_down", "play"):
            if '@id/%s_dummy_button"' % name not in m.group(0):
                fail("%s: %s_dummy_button missing" % (path, name))
        write(path, text[:m.start()] + panel + text[m.end():])
    print("now playing: on-screen Previous / Play-Pause / Next buttons (%d layouts)" % len(paths))


def main():
    if len(sys.argv) != 2:
        fail("usage: python3 -I patch.py <decoded-dir>")
    root = sys.argv[1]
    serial = os.environ.get("SERIAL", "00000000")   # what a new B&O spare tablet module carries
    typenum = os.environ.get("TYPENUM", "0000")
    itemnum = os.environ.get("ITEMNUM", "0000000")
    if len(serial) < 8 or len(typenum) < 4 or len(itemnum) < 7:
        fail("SERIAL needs 8+, TYPENUM 4+ and ITEMNUM 7+ characters (BpProductInfo checks this)")
    if '"' in serial + typenum + itemnum or "\\" in serial + typenum + itemnum:
        fail("SERIAL, TYPENUM and ITEMNUM may not contain quotes or backslashes")

    patch_manifest(root)
    patch_device_info(root, serial, typenum, itemnum)
    patch_calls(root)
    patch_wheel_library(root)
    patch_wifi_connect(root)
    patch_beoportal_step(root)
    patch_volume_keys(root)
    patch_quick_wins(root)
    patch_join_us(root)
    patch_now_playing_art(root)
    if os.environ.get("VARIANT") == "moment":
        patch_home(root)
    else:
        patch_playback_buttons(root)
    patch_package(root, os.environ.get("PACKAGE", ORIGINAL_PACKAGE))
    patch_version(root, os.environ.get("VARIANT", "nexus7"))


if __name__ == "__main__":
    main()

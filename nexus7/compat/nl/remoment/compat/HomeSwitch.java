package nl.remoment.compat;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.provider.Settings;
import android.widget.Toast;

import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.util.Collections;

/**
 * Switching between this app and ReMoment on Moment (nl.djneo.remoment.android). Both are
 * home apps; a normal app cannot change Android's default home, so each remembers which one
 * the user chose and the one Android opens for Home hands over. A launch carrying
 * {@link #EXTRA} means "you are the chosen one now" and is never handed back, so the two
 * cannot bounce between each other.
 */
public final class HomeSwitch {
    public static final String REMOMENT = "nl.djneo.remoment.android";
    public static final String EXTRA = "nl.remoment.ACTIVATE";
    private static final String KEY = "remoment_active";

    private HomeSwitch() {}

    private static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences("remoment_switch", Context.MODE_PRIVATE);
    }

    /** From BootActivity.onCreate: true when it handed over to ReMoment (and finished). */
    public static boolean onBoot(Activity a) {
        try {
            Intent i = a.getIntent();
            if (i == null) return false;
            if (i.getBooleanExtra(EXTRA, false)) {
                prefs(a).edit().putBoolean(KEY, false).commit();
                return false;
            }
            if (!i.hasCategory(Intent.CATEGORY_HOME) || !prefs(a).getBoolean(KEY, false)) return false;
            if (!launch(a)) return false;
            a.finish();
            return true;
        } catch (RuntimeException e) {
            return false;
        }
    }

    /** The settings button: remember ReMoment as the chosen app and open it. */
    public static void switchToRemoment(Context c) {
        try {
            if (c.getPackageManager().getLaunchIntentForPackage(REMOMENT) == null) {
                Toast.makeText(c, "ReMoment on Moment is not installed", Toast.LENGTH_LONG).show();
                return;
            }
            prefs(c).edit().putBoolean(KEY, true).commit();
            launch(c);
        } catch (RuntimeException e) {
            Toast.makeText(c, "Cannot open ReMoment: " + e.getMessage(), Toast.LENGTH_LONG).show();
        }
    }

    private static boolean launch(Context c) {
        Intent t = c.getPackageManager().getLaunchIntentForPackage(REMOMENT);
        if (t == null) return false;
        t.putExtra(EXTRA, true);
        t.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        c.startActivity(t);
        return true;
    }

    /**
     * The adb button. An app cannot switch on adb over Wi-Fi (that needs root), so this opens
     * Developer options for USB debugging and shows the address for adb connect.
     */
    public static void developerOptions(Context c) {
        Toast.makeText(c, "Wireless adb: connect USB once, run 'adb tcpip 5555', then 'adb connect "
                + ipAddress() + ":5555'", Toast.LENGTH_LONG).show();
        try {
            c.startActivity(new Intent(Settings.ACTION_APPLICATION_DEVELOPMENT_SETTINGS)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        } catch (RuntimeException e) {
            try {
                c.startActivity(new Intent(Settings.ACTION_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            } catch (RuntimeException ignored) {
                // No Settings app.
            }
        }
    }

    static String ipAddress() {
        try {
            for (NetworkInterface ni : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                for (InetAddress a : Collections.list(ni.getInetAddresses())) {
                    if (!a.isLoopbackAddress() && a instanceof Inet4Address) return a.getHostAddress();
                }
            }
        } catch (Exception ignored) {
            // No interfaces readable.
        }
        return "<tablet ip>";
    }
}

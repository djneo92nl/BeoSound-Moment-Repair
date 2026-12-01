package nl.remoment.compat;

import android.app.Application;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Iterator;

/**
 * "Join us": makes another B&O product join what our hub is playing. The reverse of the app's own link, which
 * sends another product's source to our hub: here the hub's current source goes to the other product, with the
 * same request (POST /BeoZone/Zone/ActiveSources/ {"primaryExperience":{"source":...}}).
 * Called from the link tab when an idle (not linkable) product is tapped.
 */
public final class JoinUs {
    private static final String TAG = "JoinUs";
    private static final String ACTIVE_SOURCES = "/BeoZone/Zone/ActiveSources/";

    private JoinUs() {
    }

    public static void join(final String hubUrl, final String otherUrl, final String name) {
        final Handler main = new Handler(Looper.getMainLooper());
        final String who = name != null ? name : "the product";
        toast(main, "Asking " + who + " to join…");
        new Thread(new Runnable() {
            @Override
            public void run() {
                String message;
                try {
                    if (hubUrl == null || otherUrl == null) {
                        throw new IOException("no address for the hub or the product");
                    }
                    JSONObject source = hubSource(hubUrl);
                    if (source == null) {
                        message = "Nothing is playing here for " + who + " to join";
                    } else {
                        JSONObject body = new JSONObject().put("primaryExperience", new JSONObject().put("source", source));
                        Log.i(TAG, "POST " + otherUrl + ACTIVE_SOURCES + " " + body);
                        int code = request("POST", otherUrl + ACTIVE_SOURCES, body.toString()).code;
                        message = code / 100 == 2 ? who + " joins" : who + " refused to join (" + code + ")";
                    }
                } catch (Exception e) {
                    Log.w(TAG, "join failed", e);
                    message = "Could not ask " + who + " to join";
                }
                toast(main, message);
            }
        }, "JoinUs").start();
    }

    /** The hub's current primary source, as sent to the hub by the app's own link; null when nothing plays. */
    private static JSONObject hubSource(String hubUrl) throws Exception {
        Response r = request("GET", hubUrl + ACTIVE_SOURCES, null);
        if (r.code / 100 != 2) {
            throw new IOException("ActiveSources: HTTP " + r.code);
        }
        JSONObject root = new JSONObject(r.body);
        if (root.has("activeSources")) {
            root = root.getJSONObject("activeSources");
        }
        JSONObject experience = root.optJSONObject("primaryExperience");
        JSONObject source = experience != null ? experience.optJSONObject("source") : null;
        if (source == null || !source.has("id")) {
            return null;
        }
        return withoutLinks(source);
    }

    /** Drops "_links", "_capabilities" and the like: the app's own link request does not send them. */
    private static JSONObject withoutLinks(JSONObject in) throws Exception {
        JSONObject out = new JSONObject();
        Iterator<?> keys = in.keys();
        while (keys.hasNext()) {
            String key = (String) keys.next();
            if (key.startsWith("_")) {
                continue;
            }
            Object value = in.get(key);
            if (value instanceof JSONObject) {
                value = withoutLinks((JSONObject) value);
            } else if (value instanceof JSONArray) {
                continue;   // e.g. the listener list: not part of a source
            }
            out.put(key, value);
        }
        return out;
    }

    private static final class Response {
        final int code;
        final String body;

        Response(int code, String body) {
            this.code = code;
            this.body = body;
        }
    }

    private static Response request(String method, String url, String body) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        try {
            c.setConnectTimeout(5000);
            c.setReadTimeout(10000);
            c.setRequestMethod(method);
            c.setRequestProperty("Accept", "application/json");
            if (body != null) {
                byte[] bytes = body.getBytes("UTF-8");
                c.setDoOutput(true);
                c.setRequestProperty("Content-Type", "application/json");
                c.setFixedLengthStreamingMode(bytes.length);
                OutputStream out = c.getOutputStream();
                out.write(bytes);
                out.close();
            }
            int code = c.getResponseCode();
            InputStream in = code < 400 ? c.getInputStream() : c.getErrorStream();
            ByteArrayOutputStream buf = new ByteArrayOutputStream();
            if (in != null) {
                byte[] b = new byte[4096];
                for (int n; (n = in.read(b)) > 0; ) {
                    buf.write(b, 0, n);
                }
                in.close();
            }
            return new Response(code, buf.toString("UTF-8"));
        } finally {
            c.disconnect();
        }
    }

    private static void toast(Handler main, final String text) {
        main.post(new Runnable() {
            @Override
            public void run() {
                try {
                    Application app = (Application) Class.forName("android.app.ActivityThread")
                            .getMethod("currentApplication").invoke(null);
                    Toast.makeText(app, text, Toast.LENGTH_LONG).show();
                } catch (Exception e) {
                    Log.i(TAG, text);
                }
            }
        });
    }
}

package nl.remoment.compat;

import java.lang.reflect.Field;
import java.util.List;

/**
 * Now playing shows only the artist's image. A DLNA library without artist pictures (ReMoment) then shows no art,
 * while the album has a cover. These pick the artist image as before, and fall back to the album, then the track.
 * Reflection, because compat/ is compiled without B&O's classes; the arguments and results are
 * com.bang_olufsen.bnrc.common.Image and the models that hold one.
 */
public final class Art {
    private Art() {
    }

    /** For Notifications$BnrNowPlayingStoredMusicNotification$Data: artistImage, albumImage, trackImage. */
    public static Object storedMusic(Object data) {
        return first(get(data, "artistImage"), get(data, "albumImage"), get(data, "trackImage"));
    }

    /** For a content Track and its main Artist: artist.image, track.parentAlbum.image, track.image. */
    public static Object track(Object artist, Object track) {
        return first(get(artist, "image"), get(get(track, "parentAlbum"), "image"), get(track, "image"));
    }

    private static Object first(Object... images) {
        for (Object image : images) {
            Object infos = get(image, "imageInfos");
            if (infos instanceof List && !((List<?>) infos).isEmpty()) {
                return image;
            }
        }
        return images[0];   // as before: the artist image, even when empty or null
    }

    private static Object get(Object o, String name) {
        if (o == null) {
            return null;
        }
        for (Class<?> c = o.getClass(); c != null; c = c.getSuperclass()) {
            try {
                Field f = c.getDeclaredField(name);
                f.setAccessible(true);
                return f.get(o);
            } catch (NoSuchFieldException e) {
                // look in the superclass
            } catch (Exception e) {
                return null;
            }
        }
        return null;
    }
}

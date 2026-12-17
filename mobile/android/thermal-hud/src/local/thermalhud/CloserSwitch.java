package local.thermalhud;

import android.content.ComponentName;
import android.content.ContentResolver;
import android.content.Context;
import android.content.pm.PackageManager;
import android.provider.Settings;
import android.util.Log;

/**
 * Turns {@link OverlayCloser} on while a DroiDeck session runs and off otherwise, so apps that
 * refuse to run while any accessibility service is on (a banking app did, 2026-12-17, and the
 * closer was switched off for it) work outside games. Needs WRITE_SECURE_SETTINGS, granted over
 * adb: `pm grant local.thermalhud android.permission.WRITE_SECURE_SETTINGS`. Without it nothing
 * is switched and the closer stays as set by hand. Undo: `pm revoke` the same permission.
 */
final class CloserSwitch {
    private static boolean warned;

    private CloserSwitch() {
    }

    static boolean granted(Context c) {
        return c.checkSelfPermission(android.Manifest.permission.WRITE_SECURE_SETTINGS)
                == PackageManager.PERMISSION_GRANTED;
    }

    static void set(Context c, boolean on) {
        if (!granted(c)) {
            if (!warned) {
                warned = true;
                Log.w(HudListener.TAG, "WRITE_SECURE_SETTINGS not granted; closer not switched");
            }
            return;
        }
        ComponentName cn = new ComponentName(c, OverlayCloser.class);
        String[] names = {cn.flattenToString(), cn.flattenToShortString()};
        ContentResolver r = c.getContentResolver();
        try {
            String cur = Settings.Secure.getString(r, Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES);
            String next = on ? A11yList.with(cur, names) : A11yList.without(cur, names);
            if (next.equals(cur == null ? "" : cur)) {
                return;
            }
            Settings.Secure.putString(r, Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES, next);
            Settings.Secure.putInt(r, Settings.Secure.ACCESSIBILITY_ENABLED, next.isEmpty() ? 0 : 1);
            Log.i(HudListener.TAG, "overlay closer turned " + (on ? "on" : "off")
                    + (on ? " (DroiDeck session started)" : " (no DroiDeck session)"));
        } catch (RuntimeException e) {
            Log.e(HudListener.TAG, "cannot switch the overlay closer " + (on ? "on" : "off"), e);
        }
    }
}

package local.thermalhud;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.hardware.display.DisplayManager;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;
import android.util.Log;
import android.util.TypedValue;
import android.view.Display;
import android.view.Gravity;
import android.view.WindowManager;
import android.widget.TextView;

import java.util.HashMap;
import java.util.Map;

/**
 * Shows the temperature badge on every display (phone panel and DeX monitor) while a DroiDeck
 * session runs. DroiDeck posts an ongoing "session" notification for exactly that time, so a
 * notification listener is the trigger; it works on DeX, where app-launch triggers do not.
 * The same trigger switches the GTA overlay closer on and off ({@link CloserSwitch}).
 */
public class HudListener extends NotificationListenerService
        implements SharedPreferences.OnSharedPreferenceChangeListener, DisplayManager.DisplayListener {

    static final String TAG = "ThermalHud";
    static final String PREFS = "hud";
    static final String KEY_MODE = "mode";
    static final String MODE_AUTO = "auto";
    static final String MODE_ALWAYS = "always";
    static final String MODE_OFF = "off";
    static final String DROIDDECK = "com.droiddeck.launcher";
    private static final long POLL_MS = 2000;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Map<Integer, Badge> badges = new HashMap<>();
    private Readings readings;
    private final FpsMeter fpsMeter = new FpsMeter();
    private SharedPreferences prefs;
    private DisplayManager displays;
    private boolean sessionActive;
    /** True while DroiDeck's ongoing session notification exists; read by OverlayCloser. */
    static volatile boolean droiddeckSession;
    private boolean ticking;

    private static final class Badge {
        final WindowManager wm;
        final TextView view;

        Badge(WindowManager wm, TextView view) {
            this.wm = wm;
            this.view = view;
        }
    }

    private final Runnable tick = new Runnable() {
        @Override
        public void run() {
            refresh();
            handler.postDelayed(this, POLL_MS);
        }
    };

    @Override
    public void onListenerConnected() {
        readings = new Readings(this);
        prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        prefs.registerOnSharedPreferenceChangeListener(this);
        displays = getSystemService(DisplayManager.class);
        displays.registerDisplayListener(this, handler);
        recomputeSession();
        apply();
    }

    @Override
    public void onListenerDisconnected() {
        if (prefs != null) {
            prefs.unregisterOnSharedPreferenceChangeListener(this);
        }
        if (displays != null) {
            displays.unregisterDisplayListener(this);
        }
        hideAll();
    }

    @Override
    public void onNotificationPosted(StatusBarNotification sbn) {
        if (DROIDDECK.equals(sbn.getPackageName())) {
            recomputeSession();
            apply();
        }
    }

    @Override
    public void onNotificationRemoved(StatusBarNotification sbn) {
        if (DROIDDECK.equals(sbn.getPackageName())) {
            recomputeSession();
            apply();
        }
    }

    @Override
    public void onSharedPreferenceChanged(SharedPreferences sp, String key) {
        apply();
    }

    @Override
    public void onDisplayAdded(int displayId) {
        if (ticking) {
            Display d = displays.getDisplay(displayId);
            if (d != null) {
                addBadge(d);
            }
        }
    }

    @Override
    public void onDisplayRemoved(int displayId) {
        Badge b = badges.remove(displayId);
        if (b != null) {
            removeQuietly(b);
        }
    }

    @Override
    public void onDisplayChanged(int displayId) {
        // Size follows the display's short side, which rotation does not change.
    }

    private void recomputeSession() {
        boolean active = false;
        try {
            StatusBarNotification[] all = getActiveNotifications();
            if (all != null) {
                for (StatusBarNotification sbn : all) {
                    if (DROIDDECK.equals(sbn.getPackageName()) && sbn.isOngoing()) {
                        active = true;
                        break;
                    }
                }
            }
        } catch (RuntimeException e) {
            // Seen right after a rebind (SecurityException "unknown notification listener").
            // Not knowing is not "no session": keep the last state, or the closer would be
            // switched off in the middle of a game. The next notification event retries.
            Log.w(TAG, "cannot read active notifications; keeping session=" + sessionActive, e);
            return;
        }
        sessionActive = active;
        droiddeckSession = active;
        CloserSwitch.set(this, active);
    }

    private void apply() {
        String mode = prefs.getString(KEY_MODE, MODE_AUTO);
        boolean show = MODE_ALWAYS.equals(mode) || (MODE_AUTO.equals(mode) && sessionActive);
        if (show && !Settings.canDrawOverlays(this)) {
            Log.w(TAG, "overlay permission missing; badge not shown");
            show = false;
        }
        if (show) {
            for (Display d : displays.getDisplays()) {
                if (!badges.containsKey(d.getDisplayId())) {
                    addBadge(d);
                }
            }
            if (!ticking) {
                ticking = true;
                handler.post(tick);
            }
        } else {
            hideAll();
        }
    }

    private void addBadge(Display display) {
        try {
            Context wc = createDisplayContext(display)
                    .createWindowContext(WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY, null);
            WindowManager wm = wc.getSystemService(WindowManager.class);
            Rect bounds = wm.getMaximumWindowMetrics().getBounds();
            int shortSide = Math.min(bounds.width(), bounds.height());

            TextView view = new TextView(wc);
            view.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
            view.setTextSize(TypedValue.COMPLEX_UNIT_PX, Math.max(18f, shortSide * 0.024f));
            int pad = Math.round(shortSide * 0.008f);
            view.setPadding(pad * 2, pad, pad * 2, pad);
            GradientDrawable bg = new GradientDrawable();
            bg.setColor(0xB0000000);
            bg.setCornerRadius(pad * 1.5f);
            view.setBackground(bg);

            WindowManager.LayoutParams p = new WindowManager.LayoutParams(
                    WindowManager.LayoutParams.WRAP_CONTENT,
                    WindowManager.LayoutParams.WRAP_CONTENT,
                    WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                    WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
                            | WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE
                            | WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
                    PixelFormat.TRANSLUCENT);
            p.gravity = Gravity.TOP | Gravity.END;
            p.x = pad * 2;
            p.y = pad * 2;
            // Above 0.8 Android blocks touches that pass through an untrusted overlay.
            p.alpha = 0.8f;
            p.layoutInDisplayCutoutMode =
                    WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS;
            p.setTitle("ThermalHUD");

            wm.addView(view, p);
            Badge badge = new Badge(wm, view);
            badges.put(display.getDisplayId(), badge);
            render(badge);
        } catch (RuntimeException e) {
            Log.w(TAG, "cannot add badge on display " + display.getDisplayId(), e);
        }
    }

    private void refresh() {
        readings.read();
        fpsMeter.sample();   // async: the value shows on the next tick
        for (Badge b : badges.values()) {
            render(b);
        }
    }

    private void render(Badge b) {
        int level = readings.level();
        b.view.setText(Level.format(fpsMeter.fps, readings.skinC, readings.batteryC, level));
        b.view.setTextColor(Level.color(level));
    }

    private void hideAll() {
        handler.removeCallbacks(tick);
        ticking = false;
        fpsMeter.reset();
        for (Badge b : badges.values()) {
            removeQuietly(b);
        }
        badges.clear();
    }

    private static void removeQuietly(Badge b) {
        try {
            b.wm.removeViewImmediate(b.view);
        } catch (RuntimeException e) {
            Log.w(TAG, "cannot remove badge", e);
        }
    }
}

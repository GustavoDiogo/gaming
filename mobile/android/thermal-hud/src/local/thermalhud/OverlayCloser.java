package local.thermalhud;

import android.accessibilityservice.AccessibilityService;
import android.accessibilityservice.GestureDescription;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PixelFormat;
import android.graphics.Point;
import android.hardware.HardwareBuffer;
import android.hardware.display.DisplayManager;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Log;
import android.view.Display;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.view.accessibility.AccessibilityEvent;

/**
 * Closes GTA IV's Rockstar "Unexpected Error" overlay (see {@link OverlayMatch}) by tapping its
 * Reload button. The overlay appears after gta-trim closes the Rockstar Launcher; until closed it
 * is an animated Chromium page that costs fps.
 *
 * While a DroiDeck session runs (flag kept by {@link HudListener}), every POLL_MS it screenshots
 * each 16:9 display (the DeX monitor; the phone panel is never 16:9), and taps Reload on a full
 * pixel-signature match. {@link CloserPolicy} decides when to tap again, when to back off, and when
 * to post a "Reload keeps failing" notification. Accessibility is needed for takeScreenshot and
 * dispatchGesture; it is enabled over adb (see README), and reads no window content.
 *
 * Self-test over adb: `am broadcast -a local.thermalhud.SELFTEST` draws a fake overlay on the
 * 16:9 display for up to 20 s; logcat tag ThermalHud.Closer reports whether it was tapped.
 */
public class OverlayCloser extends AccessibilityService {
    static final String TAG = "ThermalHud.Closer";
    static final String ACTION_SELFTEST = "local.thermalhud.SELFTEST";
    static final String KEY_CLOSED = "closer_closed_count";
    static final String KEY_LAST = "closer_last_closed";
    private static final long POLL_MS = 5000;
    private static final long RECHECK_MS = 4000;
    private static final long SELFTEST_MS = 20000;
    private static final String CHANNEL = "closer";
    private static final int NOTICE_ID = 2;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private DisplayManager displays;
    private SharedPreferences prefs;
    private NotificationManager notices;
    private final CloserPolicy policy = new CloserPolicy();
    private boolean tapWasSelftest;
    private int lastFailure = -1;
    private long selftestUntil;
    private View selftestView;
    private WindowManager selftestWm;

    private final Runnable tick = new Runnable() {
        @Override
        public void run() {
            if (HudListener.droiddeckSession || SystemClock.uptimeMillis() < selftestUntil) {
                scanAll(false);
            }
            handler.postDelayed(this, POLL_MS);
        }
    };

    private final BroadcastReceiver selftest = new BroadcastReceiver() {
        @Override
        public void onReceive(Context c, Intent i) {
            startSelftest();
        }
    };

    @Override
    protected void onServiceConnected() {
        displays = getSystemService(DisplayManager.class);
        prefs = getSharedPreferences(HudListener.PREFS, MODE_PRIVATE);
        notices = getSystemService(NotificationManager.class);
        NotificationChannel ch = new NotificationChannel(CHANNEL, "GTA overlay closer",
                NotificationManager.IMPORTANCE_HIGH);
        ch.setSound(null, null);
        notices.createNotificationChannel(ch);
        // DUMP: only the adb shell (and the system) may trigger the self-test.
        registerReceiver(selftest, new IntentFilter(ACTION_SELFTEST), "android.permission.DUMP",
                handler, Context.RECEIVER_EXPORTED);
        handler.removeCallbacks(tick);
        handler.post(tick);
        Log.i(TAG, "overlay closer running");
    }

    @Override
    public boolean onUnbind(Intent intent) {
        handler.removeCallbacksAndMessages(null);
        removeSelftestView();
        try {
            unregisterReceiver(selftest);
        } catch (IllegalArgumentException ignored) {
            // never registered
        }
        return super.onUnbind(intent);
    }

    @Override
    public void onAccessibilityEvent(AccessibilityEvent event) {
        // Unused: the closer polls screenshots; it subscribes to no useful events.
    }

    @Override
    public void onInterrupt() {
    }

    @SuppressWarnings("deprecation")
    private void scanAll(boolean recheck) {
        for (Display d : displays.getDisplays()) {
            Point size = new Point();
            d.getRealSize(size);
            if (OverlayMatch.applies(size.x, size.y)) {
                scan(d.getDisplayId(), recheck);
            }
        }
    }

    private void scan(final int displayId, final boolean recheck) {
        takeScreenshot(displayId, getMainExecutor(), new TakeScreenshotCallback() {
            @Override
            public void onSuccess(ScreenshotResult result) {
                lastFailure = -1;
                boolean seen;
                int w;
                int h;
                HardwareBuffer hb = result.getHardwareBuffer();
                try {
                    Bitmap hw = Bitmap.wrapHardwareBuffer(hb, result.getColorSpace());
                    if (hw == null) {
                        Log.w(TAG, "screenshot of display " + displayId + " not readable");
                        return;
                    }
                    final Bitmap sw = hw.copy(Bitmap.Config.ARGB_8888, false);
                    hw.recycle();
                    if (sw == null) {
                        Log.w(TAG, "screenshot copy failed on display " + displayId);
                        return;
                    }
                    w = sw.getWidth();
                    h = sw.getHeight();
                    seen = OverlayMatch.visible(new OverlayMatch.Pixels() {
                        @Override
                        public int rgb(int x, int y) {
                            return sw.getPixel(x, y) & 0xFFFFFF;
                        }
                    }, w, h);
                    sw.recycle();
                } finally {
                    hb.close();
                }
                if (recheck && seen) {
                    Log.w(TAG, "overlay still visible on display " + displayId + " after tapping Reload");
                }
                int act = policy.onScan(seen, SystemClock.uptimeMillis());
                if ((act & CloserPolicy.CLOSED) != 0) {
                    onClosed(displayId);
                }
                if ((act & CloserPolicy.NOTIFY) != 0) {
                    showFailingNotice();
                }
                if ((act & CloserPolicy.TAP) != 0) {
                    tapReload(displayId, w, h);
                }
            }

            @Override
            public void onFailure(int errorCode) {
                // Rate limit (ERROR_TAKE_SCREENSHOT_INTERVAL_TIME_SHORT) or a secure window;
                // log each new code once so a persistent failure is visible without spam.
                if (errorCode != lastFailure) {
                    Log.w(TAG, "screenshot of display " + displayId + " failed, code " + errorCode);
                    lastFailure = errorCode;
                }
            }
        });
    }

    private void onClosed(int displayId) {
        notices.cancel(NOTICE_ID);
        if (tapWasSelftest) {
            Log.i(TAG, "selftest: fake overlay gone after the tap");
            return;
        }
        Log.i(TAG, "overlay closed on display " + displayId);
        prefs.edit()
                .putInt(KEY_CLOSED, prefs.getInt(KEY_CLOSED, 0) + 1)
                .putLong(KEY_LAST, System.currentTimeMillis())
                .apply();
    }

    /** Reload keeps failing: tell the user (heads-up over the game), once per episode. */
    private void showFailingNotice() {
        Log.w(TAG, "Reload failed " + policy.taps() + " times; backing off to one tap per "
                + CloserPolicy.BACKOFF_MS / 1000 + " s");
        if (!notices.areNotificationsEnabled()) {
            Log.w(TAG, "notifications are off for Thermal HUD (pm grant ... POST_NOTIFICATIONS)");
            return;
        }
        Notification n = new Notification.Builder(this, CHANNEL)
                .setSmallIcon(android.R.drawable.stat_notify_error)
                .setContentTitle("GTA overlay won't close")
                .setContentText("Reload keeps failing. Save your game and restart it.")
                .setCategory(Notification.CATEGORY_ERROR)
                .setAutoCancel(true)
                .build();
        notices.notify(NOTICE_ID, n);
    }

    private void tapReload(final int displayId, int w, int h) {
        tapWasSelftest = selftestView != null;
        int[] t = OverlayMatch.tap(w, h);
        Path path = new Path();
        path.moveTo(t[0], t[1]);
        GestureDescription g = new GestureDescription.Builder()
                .setDisplayId(displayId)
                .addStroke(new GestureDescription.StrokeDescription(path, 0, 60))
                .build();
        Log.i(TAG, "overlay found on display " + displayId + ", tapping Reload at " + t[0] + "," + t[1]);
        boolean sent = dispatchGesture(g, new GestureResultCallback() {
            @Override
            public void onCancelled(GestureDescription gesture) {
                Log.w(TAG, "Reload tap cancelled on display " + displayId);
            }
        }, handler);
        if (!sent) {
            Log.w(TAG, "Reload tap could not be dispatched on display " + displayId);
            return;
        }
        handler.postDelayed(new Runnable() {
            @Override
            public void run() {
                scan(displayId, true);
            }
        }, RECHECK_MS);
    }

    // ---- self-test: a fake overlay this service must find and tap ----

    @SuppressWarnings("deprecation")
    private void startSelftest() {
        removeSelftestView();
        Display target = null;
        Point size = new Point();
        for (Display d : displays.getDisplays()) {
            d.getRealSize(size);
            if (OverlayMatch.applies(size.x, size.y)) {
                target = d;
                break;
            }
        }
        if (target == null) {
            Log.w(TAG, "selftest: no 16:9 display (DeX not connected?)");
            return;
        }
        final int w = size.x;
        final int h = size.y;
        final int[] t = OverlayMatch.tap(w, h);
        Context wc = createDisplayContext(target)
                .createWindowContext(WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY, null);
        selftestWm = wc.getSystemService(WindowManager.class);
        final Paint white = new Paint(Paint.ANTI_ALIAS_FLAG);
        white.setColor(0xFFFFFFFF);
        selftestView = new View(wc) {
            private final int[] loc = new int[2];

            @Override
            protected void onDraw(Canvas c) {
                getLocationOnScreen(loc);
                c.drawColor(0xFF000000);
                float sx = w / (float) OverlayMatch.BASE_W;
                float sy = h / (float) OverlayMatch.BASE_H;
                // The real pill spans about x 215-331, y 815-871 at 1920x1080 (the closer samples
                // and taps its right end).
                c.drawRoundRect(215 * sx - loc[0], 815 * sy - loc[1], 331 * sx - loc[0],
                        871 * sy - loc[1], 28 * sy, 28 * sy, white);
            }

            @Override
            public boolean onTouchEvent(MotionEvent e) {
                if (e.getAction() == MotionEvent.ACTION_UP) {
                    getLocationOnScreen(loc);
                    float x = e.getX() + loc[0];
                    float y = e.getY() + loc[1];
                    boolean onPill = Math.abs(x - t[0]) < 60 && Math.abs(y - t[1]) < 30;
                    Log.i(TAG, "selftest: tap at " + Math.round(x) + "," + Math.round(y)
                            + (onPill ? " on the pill: PASS" : " off the pill: FAIL"));
                    removeSelftestView();
                }
                return true;
            }
        };
        WindowManager.LayoutParams p = new WindowManager.LayoutParams(
                WindowManager.LayoutParams.MATCH_PARENT,
                WindowManager.LayoutParams.MATCH_PARENT,
                WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN
                        | WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS
                        | WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
                PixelFormat.OPAQUE);
        p.setTitle("ThermalHUD-selftest");
        selftestWm.addView(selftestView, p);
        selftestUntil = SystemClock.uptimeMillis() + SELFTEST_MS;
        policy.reset();
        Log.i(TAG, "selftest: fake overlay shown on display " + target.getDisplayId());
        handler.postDelayed(new Runnable() {
            @Override
            public void run() {
                if (selftestView != null) {
                    Log.w(TAG, "selftest: not tapped within " + SELFTEST_MS / 1000 + " s: FAIL");
                    removeSelftestView();
                }
            }
        }, SELFTEST_MS);
    }

    private void removeSelftestView() {
        if (selftestView != null) {
            try {
                selftestWm.removeViewImmediate(selftestView);
            } catch (RuntimeException e) {
                Log.w(TAG, "selftest: cannot remove fake overlay", e);
            }
            selftestView = null;
        }
        selftestUntil = 0;
    }
}

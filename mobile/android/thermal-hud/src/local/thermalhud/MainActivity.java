package local.thermalhud;

import android.app.Activity;
import android.app.NotificationManager;
import android.content.ComponentName;
import android.content.SharedPreferences;
import android.graphics.Typeface;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.util.TypedValue;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Live reading, permission check, and the Auto / Always / Off switch for the badge. */
public class MainActivity extends Activity {
    private final Handler handler = new Handler(Looper.getMainLooper());
    private Readings readings;
    private SharedPreferences prefs;
    private TextView reading;
    private TextView info;

    private final Runnable tick = new Runnable() {
        @Override
        public void run() {
            update();
            handler.postDelayed(this, 2000);
        }
    };

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        readings = new Readings(this);
        prefs = getSharedPreferences(HudListener.PREFS, MODE_PRIVATE);

        int pad = dp(20);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(pad, dp(64), pad, pad);

        reading = new TextView(this);
        reading.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        reading.setTextSize(TypedValue.COMPLEX_UNIT_SP, 20);
        root.addView(reading);

        info = new TextView(this);
        info.setPadding(0, dp(16), 0, dp(16));
        root.addView(info);

        root.addView(modeButton("Auto: show during DroiDeck sessions", HudListener.MODE_AUTO));
        root.addView(modeButton("Always show", HudListener.MODE_ALWAYS));
        root.addView(modeButton("Off", HudListener.MODE_OFF));

        TextView legend = new TextView(this);
        legend.setPadding(0, dp(16), 0, 0);
        legend.setText("Green OK: skin under 42°, battery under 40°.\n"
                + "Yellow WARM: skin 42-45° or battery 40-45°. Throttling, fps drops, safe to keep playing.\n"
                + "Red HOT - STOP: skin 45°+ (Samsung SEVERE) or battery 45°+. Take a break.");
        root.addView(legend);

        setContentView(root);
    }

    @Override
    protected void onResume() {
        super.onResume();
        handler.post(tick);
    }

    @Override
    protected void onPause() {
        handler.removeCallbacks(tick);
        super.onPause();
    }

    private Button modeButton(String text, final String mode) {
        Button b = new Button(this);
        b.setText(text);
        b.setOnClickListener(new android.view.View.OnClickListener() {
            @Override
            public void onClick(android.view.View v) {
                prefs.edit().putString(HudListener.KEY_MODE, mode).apply();
                update();
            }
        });
        return b;
    }

    private void update() {
        readings.read();
        int level = readings.level();
        reading.setText(Level.format(readings.skinC, readings.batteryC, level)
                + "\nthermal status " + readings.status);
        reading.setTextColor(Level.color(level));

        boolean overlay = Settings.canDrawOverlays(this);
        boolean listener = getSystemService(NotificationManager.class)
                .isNotificationListenerAccessGranted(new ComponentName(this, HudListener.class));
        info.setText("Mode: " + prefs.getString(HudListener.KEY_MODE, HudListener.MODE_AUTO)
                + "\nOverlay permission: " + (overlay ? "yes" : "NO (Display over other apps)")
                + "\nNotification access: " + (listener ? "yes" : "NO (needed for the badge)")
                + "\nGTA overlay closer: " + closerStatus());
    }

    private String closerStatus() {
        String enabled = Settings.Secure.getString(getContentResolver(),
                Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES);
        String me = new ComponentName(this, OverlayCloser.class).flattenToString();
        boolean on = enabled != null && enabled.contains(me);
        int closed = prefs.getInt(OverlayCloser.KEY_CLOSED, 0);
        long last = prefs.getLong(OverlayCloser.KEY_LAST, 0);
        String auto = CloserSwitch.granted(this)
                ? " (auto: on during DroiDeck sessions)"
                : " (manual: WRITE_SECURE_SETTINGS not granted)";
        return (on ? "on" : "off") + auto + ", closed " + closed + " time(s)"
                + (last > 0 ? ", last " + android.text.format.DateFormat.format("MM-dd HH:mm", last) : "");
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }
}

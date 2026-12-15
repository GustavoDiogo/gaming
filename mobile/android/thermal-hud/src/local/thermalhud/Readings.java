package local.thermalhud;

import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.BatteryManager;
import android.os.PowerManager;
import android.os.SystemClock;

/** Current battery temperature, skin temperature (from thermal headroom) and thermal status. */
final class Readings {
    /** PowerManager returns NaN when headroom is asked for more than once per second. */
    private static final long HEADROOM_MIN_INTERVAL_MS = 1500;

    float skinC = Float.NaN;
    float batteryC = Float.NaN;
    int status = PowerManager.THERMAL_STATUS_NONE;

    private final Context context;
    private final PowerManager power;
    private long lastHeadroomAt = -HEADROOM_MIN_INTERVAL_MS;
    private float lastHeadroom = Float.NaN;

    Readings(Context context) {
        this.context = context;
        this.power = context.getSystemService(PowerManager.class);
    }

    void read() {
        // Sticky system broadcast: a null receiver just returns the last value, no permission.
        Intent battery = context.registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
        int tenths = battery == null ? Integer.MIN_VALUE
                : battery.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, Integer.MIN_VALUE);
        batteryC = tenths == Integer.MIN_VALUE ? Float.NaN : tenths / 10f;

        status = power.getCurrentThermalStatus();

        long now = SystemClock.elapsedRealtime();
        if (now - lastHeadroomAt >= HEADROOM_MIN_INTERVAL_MS) {
            lastHeadroomAt = now;
            float headroom = power.getThermalHeadroom(0);
            if (!Float.isNaN(headroom)) {
                lastHeadroom = headroom;
            }
        }
        skinC = Level.skinFromHeadroom(lastHeadroom);
    }

    int level() {
        return Level.of(status, skinC, batteryC);
    }
}

package local.thermalhud;

/**
 * Pure temperature logic (no Android imports, so it runs under a plain JDK test).
 *
 * Thresholds come from this phone's thermal HAL (`dumpsys thermalservice`, SM-S936B):
 * SKIN hot thresholds LIGHT 40, MODERATE 42, SEVERE 45, CRITICAL 47 C. Samsung throttles the
 * CPU/GPU on SKIN temperature, and the thermal status reported to apps follows these steps.
 */
final class Level {
    static final int GREEN = 0;
    static final int YELLOW = 1;
    static final int RED = 2;

    /** SKIN temperature at which the HAL reports SEVERE (status 3); headroom 1.0 maps here. */
    static final float SKIN_SEVERE_C = 45f;
    /** AOSP ThermalManagerService: one unit of headroom spans 30 degrees below SEVERE. */
    static final float DEGREES_PER_HEADROOM = 30f;

    static final float SKIN_WARM_C = 42f;     // MODERATE: throttling, fps drops, still safe
    // Battery limits are a judgment call for battery wear, not phone limits: the HAL's only
    // BAT thresholds are EMERGENCY 55 and SHUTDOWN 85 C. Samsung showed "Battery Overheating
    // During Charge" at 41.5 C on 2026-12-02.
    static final float BATTERY_WARM_C = 40f;
    static final float BATTERY_HOT_C = 45f;

    // PowerManager.THERMAL_STATUS_* values, repeated so this class needs no Android jar.
    static final int STATUS_MODERATE = 2;
    static final int STATUS_SEVERE = 3;

    private Level() {}

    /** Inverts PowerManager.getThermalHeadroom(): headroom = (skin - (severe - 30)) / 30. */
    static float skinFromHeadroom(float headroom) {
        if (Float.isNaN(headroom) || headroom <= 0f) {
            return Float.NaN;
        }
        return SKIN_SEVERE_C - DEGREES_PER_HEADROOM + DEGREES_PER_HEADROOM * headroom;
    }

    /**
     * Worst of skin and battery. NaN readings never raise the level (comparisons are false),
     * and the reported thermal status still decides when a temperature is missing.
     */
    static int of(int thermalStatus, float skinC, float batteryC) {
        if (thermalStatus >= STATUS_SEVERE || skinC >= SKIN_SEVERE_C || batteryC >= BATTERY_HOT_C) {
            return RED;
        }
        if (thermalStatus >= STATUS_MODERATE || skinC >= SKIN_WARM_C || batteryC >= BATTERY_WARM_C) {
            return YELLOW;
        }
        return GREEN;
    }

    static String label(int level) {
        switch (level) {
            case RED: return "HOT - STOP";
            case YELLOW: return "WARM";
            default: return "OK";
        }
    }

    static int color(int level) {
        switch (level) {
            case RED: return 0xFFFF4D4D;
            case YELLOW: return 0xFFFFD23F;
            default: return 0xFF4CD964;
        }
    }

    static String format(float skinC, float batteryC, int level) {
        return format(-1, skinC, batteryC, level);
    }

    /** With the game's frame rate first; fps below 0 (unknown) leaves it out. */
    static String format(int fps, float skinC, float batteryC, int level) {
        String temps = "SKIN " + deg(skinC) + "  BAT " + deg(batteryC) + "  " + label(level);
        return fps < 0 ? temps : fps + " FPS  " + temps;
    }

    private static String deg(float c) {
        if (Float.isNaN(c)) {
            return "--";
        }
        return String.format(java.util.Locale.ROOT, "%.1f°", c);
    }
}

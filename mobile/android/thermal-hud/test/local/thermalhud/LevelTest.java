package local.thermalhud;

/** Plain-JDK test (no JUnit): `./build.sh test`. Exits 1 on the first failure. */
public final class LevelTest {
    private static int failures = 0;

    public static void main(String[] args) {
        float nan = Float.NaN;

        // Headroom inversion matches the HAL's headroom thresholds for 40/42/45/47 C.
        near("headroom 0.8333 -> 40C", Level.skinFromHeadroom(0.8333333f), 40f);
        near("headroom 0.9 -> 42C", Level.skinFromHeadroom(0.9f), 42f);
        near("headroom 1.0 -> 45C", Level.skinFromHeadroom(1.0f), 45f);
        near("headroom 1.0667 -> 47C", Level.skinFromHeadroom(1.0666667f), 47f);
        check("headroom NaN -> NaN", Float.isNaN(Level.skinFromHeadroom(nan)));
        check("headroom 0 -> NaN", Float.isNaN(Level.skinFromHeadroom(0f)));

        // Green: cool phone.
        eq("cool", Level.of(0, 36f, 33f), Level.GREEN);
        eq("light status is still green", Level.of(1, 41f, 38f), Level.GREEN);
        eq("all unknown", Level.of(0, nan, nan), Level.GREEN);

        // Yellow: throttling but safe (typical 12-02 sessions: skin ~42.5, battery ~42).
        eq("skin at 42", Level.of(0, 42f, 35f), Level.YELLOW);
        eq("moderate status", Level.of(2, nan, nan), Level.YELLOW);
        eq("battery at 40", Level.of(0, 38f, 40f), Level.YELLOW);
        eq("just below red", Level.of(2, 44.9f, 44.9f), Level.YELLOW);

        // Red: stop (12-02 21:41 and 12-03 10:05: skin 45, battery 44, status 3).
        eq("skin at 45", Level.of(2, 45f, 38f), Level.RED);
        eq("severe status with cooler reading (hysteresis)", Level.of(3, 44.4f, 39.9f), Level.RED);
        eq("battery at 45", Level.of(0, 38f, 45f), Level.RED);
        eq("severe status, temps unknown", Level.of(3, nan, nan), Level.RED);

        // Text.
        eqs("format", Level.format(44.44f, nan, Level.YELLOW), "SKIN 44.4°  BAT --  WARM");
        eqs("format with fps", Level.format(59, 37.94f, 32.3f, Level.GREEN), "59 FPS  SKIN 37.9°  BAT 32.3°  OK");
        eqs("format fps unknown", Level.format(-1, 37.94f, 32.3f, Level.GREEN), "SKIN 37.9°  BAT 32.3°  OK");
        check("colors differ", Level.color(Level.GREEN) != Level.color(Level.YELLOW)
                && Level.color(Level.YELLOW) != Level.color(Level.RED));

        if (failures > 0) {
            System.out.println(failures + " FAILED");
            System.exit(1);
        }
        System.out.println("all LevelTest checks passed");
    }

    private static void check(String name, boolean ok) {
        if (!ok) {
            failures++;
            System.out.println("FAIL " + name);
        }
    }

    private static void near(String name, float got, float want) {
        check(name + " (got " + got + ")", Math.abs(got - want) < 0.01f);
    }

    private static void eq(String name, int got, int want) {
        check(name + " (got " + got + ", want " + want + ")", got == want);
    }

    private static void eqs(String name, String got, String want) {
        check(name + " (got '" + got + "')", want.equals(got));
    }
}

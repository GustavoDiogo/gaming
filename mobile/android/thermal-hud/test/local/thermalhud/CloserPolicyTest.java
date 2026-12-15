package local.thermalhud;

/** Plain-JDK test (no JUnit): `./build.sh test`. Exits 1 on any failure. */
public final class CloserPolicyTest {
    private static int failures = 0;

    public static void main(String[] args) {
        final long r = CloserPolicy.RETRY_MS;
        final long b = CloserPolicy.BACKOFF_MS;

        // No overlay, nothing to do.
        CloserPolicy p = new CloserPolicy();
        check("idle scan does nothing", p.onScan(false, 0) == 0);

        // First sighting taps at once; scans inside RETRY_MS wait for the reload.
        check("first sighting taps", p.onScan(true, 1_000) == CloserPolicy.TAP);
        check("5 s later: wait", p.onScan(true, 6_000) == 0);
        check("just before retry: wait", p.onScan(true, 1_000 + r - 1) == 0);
        check("at retry: tap again", p.onScan(true, 1_000 + r) == CloserPolicy.TAP);

        // Overlay gone after a tap: CLOSED, and the next episode starts fresh.
        check("gone after taps reports CLOSED", p.onScan(false, 40_000) == CloserPolicy.CLOSED);
        check("counters reset", p.taps() == 0 && !p.notified());
        check("gone again is quiet", p.onScan(false, 45_000) == 0);
        check("new episode taps at once", p.onScan(true, 50_000) == CloserPolicy.TAP);

        // Reload keeps failing: GIVE_UP_AFTER taps, then one NOTIFY, then a tap every BACKOFF_MS.
        p = new CloserPolicy();
        long t = 0;
        for (int i = 1; i <= CloserPolicy.GIVE_UP_AFTER; i++) {
            check("tap " + i, p.onScan(true, t) == CloserPolicy.TAP);
            t += r;
        }
        check("after " + CloserPolicy.GIVE_UP_AFTER + " failed taps: notify, no tap",
                p.onScan(true, t) == CloserPolicy.NOTIFY);
        long lastTap = t - r;
        check("notify only once", p.onScan(true, t + 5_000) == 0);
        check("no tap before backoff", p.onScan(true, lastTap + b - 1) == 0);
        check("tap at backoff", p.onScan(true, lastTap + b) == CloserPolicy.TAP);
        check("still no second notify", (p.onScan(true, lastTap + 2 * b) & CloserPolicy.NOTIFY) == 0);
        check("finally closes", p.onScan(false, lastTap + 2 * b + 5_000) == CloserPolicy.CLOSED);
        check("notification state cleared", !p.notified());

        // reset() (self-test start) forgets an episode in progress.
        p = new CloserPolicy();
        p.onScan(true, 0);
        p.reset();
        check("after reset the next sighting taps at once", p.onScan(true, 1_000) == CloserPolicy.TAP);

        if (failures > 0) {
            System.out.println(failures + " FAILED");
            System.exit(1);
        }
        System.out.println("all CloserPolicyTest checks passed");
    }

    private static void check(String name, boolean ok) {
        if (!ok) {
            failures++;
            System.out.println("FAIL " + name);
        }
    }
}

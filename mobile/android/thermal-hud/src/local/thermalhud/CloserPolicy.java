package local.thermalhud;

/**
 * When {@link OverlayCloser} taps Reload, backs off and tells the user (pure Java, plain JDK test).
 *
 * Reload does not always close the overlay: on 2026-12-15 it failed for 10+ minutes, then worked,
 * and the overlay came back. Tapping forever also keeps DroiDeck's on-screen gamepad up. So: tap
 * every RETRY_MS while it may still close; after GIVE_UP_AFTER taps that left it up, ask for a
 * notification once and slow down to one tap per BACKOFF_MS (it sometimes recovers later). An
 * episode ends at the first scan without the overlay; the next one starts fresh.
 */
final class CloserPolicy {
    static final long RETRY_MS = 15_000;
    static final long BACKOFF_MS = 120_000;
    static final int GIVE_UP_AFTER = 4;

    /** Bit flags returned by {@link #onScan}. */
    static final int TAP = 1;
    static final int NOTIFY = 2;    // show "Reload keeps failing" (once per episode)
    static final int CLOSED = 4;    // the overlay went away after at least one tap

    private int taps;
    private long lastTap;
    private boolean notified;

    /** Feed every scan of the 16:9 display; returns the actions to take now. */
    int onScan(boolean overlaySeen, long nowMs) {
        if (!overlaySeen) {
            boolean closed = taps > 0;
            reset();
            return closed ? CLOSED : 0;
        }
        if (taps == 0) {
            return tap(nowMs, 0);
        }
        long since = nowMs - lastTap;
        if (since < RETRY_MS) {
            return 0;                       // the reload may still be in progress
        }
        int flags = 0;
        if (taps >= GIVE_UP_AFTER) {
            if (!notified) {
                notified = true;
                flags |= NOTIFY;
            }
            if (since < BACKOFF_MS) {
                return flags;
            }
        }
        return tap(nowMs, flags);
    }

    /** Taps that left the overlay up so far in this episode (the latest may still be pending). */
    int taps() {
        return taps;
    }

    boolean notified() {
        return notified;
    }

    void reset() {
        taps = 0;
        lastTap = 0;
        notified = false;
    }

    private int tap(long nowMs, int flags) {
        taps++;
        lastTap = nowMs;
        return flags | TAP;
    }
}

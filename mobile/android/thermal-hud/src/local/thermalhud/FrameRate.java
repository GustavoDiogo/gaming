package local.thermalhud;

/**
 * Pure frame-rate logic (no Android imports, so it runs under a plain JDK test).
 *
 * Source: the frame counter SurfaceFlinger keeps for DroiDeck's game surface, the layer named
 * "droiddeck_wayland_game#<id>". `dumpsys SurfaceFlinger --frontend` prints it as
 *   Layer [18463] droiddeck_wayland_game#18463
 *     visible reason= buffer=... frame=49991 contentDirty
 * FPS = frames gained / seconds elapsed between two samples. Checked 2026-12-17 against
 * DroiDeck's own "[pacing] N game frames" log (~60 vs ~59). The per-layer `--latency` history
 * is not usable: for this layer it stopped updating mid-session while the game kept drawing.
 */
final class FrameRate {
    static final String GAME_LAYER = "droiddeck_wayland_game#";

    private FrameRate() {}

    /** Game layer counter from `--frontend` output: {layer id, frame}, or null when absent. */
    static long[] counter(String frontend) {
        int at = 0;
        while (true) {
            int i = frontend.indexOf("Layer [", at);
            if (i < 0) {
                return null;
            }
            int close = frontend.indexOf(']', i);
            int eol = frontend.indexOf('\n', i);
            if (close < 0 || eol < 0) {
                return null;
            }
            at = eol;
            String header = frontend.substring(close + 1, eol).trim();
            if (!header.startsWith(GAME_LAYER)) {
                continue;
            }
            long id;
            try {
                id = Long.parseLong(frontend.substring(i + "Layer [".length(), close).trim());
            } catch (NumberFormatException e) {
                continue;
            }
            int next = frontend.indexOf('\n', eol + 1);
            String detail = frontend.substring(eol + 1, next < 0 ? frontend.length() : next);
            int f = detail.indexOf("frame=");
            if (f < 0) {
                continue;
            }
            int end = f + "frame=".length();
            int start = end;
            while (end < detail.length() && Character.isDigit(detail.charAt(end))) {
                end++;
            }
            if (end == start) {
                continue;
            }
            return new long[] {id, Long.parseLong(detail.substring(start, end))};
        }
    }

    /**
     * Rounded frames per second between two counter samples; -1 when they are not comparable
     * (no previous sample, different layer = new session, counter went back, no time passed).
     */
    static int fps(long[] previous, long previousNs, long[] current, long currentNs) {
        if (previous == null || current == null || previous[0] != current[0]) {
            return -1;
        }
        long frames = current[1] - previous[1];
        long dt = currentNs - previousNs;
        if (frames < 0 || dt <= 0) {
            return -1;
        }
        return (int) Math.round(frames * 1_000_000_000.0 / dt);
    }
}

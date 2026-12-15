package local.thermalhud;

/**
 * Recognizes GTA IV's Rockstar "Unexpected Error" overlay in a screenshot (pure Java, no Android
 * imports, so it runs under a plain JDK test).
 *
 * The overlay is a black page with a white "Reload" pill. Clicking Reload closes it; the keyboard
 * Home key does not. Calibrated on 1920x1080 DeX screenshots with DroiDeck fullscreen
 * (2026-12-09, and 2026-12-15 with DroiDeck's on-screen gamepad shown); other 16:9 sizes are
 * scaled, other aspect ratios are never matched. A match needs every WHITE point near white and
 * every BLACK point near black, which a game frame does not give.
 *
 * DroiDeck shows its on-screen gamepad after touch input (including our own taps). Its left stick
 * (hit box x 162-323, y 780-941 at 1920x1080) covers most of the pill, so the sample points and the
 * tap sit on the pill's right end, the only part the stick leaves uncovered.
 */
final class OverlayMatch {
    /** Reads one pixel as 0xRRGGBB (alpha ignored). */
    interface Pixels {
        int rgb(int x, int y);
    }

    static final int BASE_W = 1920;
    static final int BASE_H = 1080;
    static final int[] TAP = {326, 843};                                   // right end of Reload
    static final int[][] WHITE = {{322, 830}, {322, 843}, {322, 852}};     // inside the pill
    static final int[][] BLACK = {{150, 843}, {360, 843}, {400, 843}, {322, 800}, {322, 880},
            {500, 400}};
    static final int WHITE_MIN = 235;   // every channel at least this
    static final int BLACK_MAX = 12;    // every channel at most this

    private OverlayMatch() {}

    /** Only 16:9 frames (the layout scales with the game area, which fills them). */
    static boolean applies(int w, int h) {
        return w > 0 && h > 0 && (long) w * 9 == (long) h * 16;
    }

    static int x(int baseX, int w) {
        return Math.round(baseX * (float) w / BASE_W);
    }

    static int y(int baseY, int h) {
        return Math.round(baseY * (float) h / BASE_H);
    }

    static boolean visible(Pixels p, int w, int h) {
        if (!applies(w, h)) {
            return false;
        }
        for (int[] pt : WHITE) {
            if (minChannel(p.rgb(x(pt[0], w), y(pt[1], h))) < WHITE_MIN) {
                return false;
            }
        }
        for (int[] pt : BLACK) {
            if (maxChannel(p.rgb(x(pt[0], w), y(pt[1], h))) > BLACK_MAX) {
                return false;
            }
        }
        return true;
    }

    /** Where to tap Reload on a w x h frame. */
    static int[] tap(int w, int h) {
        return new int[] {x(TAP[0], w), y(TAP[1], h)};
    }

    private static int minChannel(int rgb) {
        return Math.min((rgb >> 16) & 0xFF, Math.min((rgb >> 8) & 0xFF, rgb & 0xFF));
    }

    private static int maxChannel(int rgb) {
        return Math.max((rgb >> 16) & 0xFF, Math.max((rgb >> 8) & 0xFF, rgb & 0xFF));
    }
}

package local.thermalhud;

import java.awt.image.BufferedImage;
import java.io.File;
import javax.imageio.ImageIO;

/**
 * Plain-JDK test (no JUnit): `./build.sh test`. Exits 1 on the first failure.
 * Fixtures are real DeX screenshots: the overlay and the game's pause menu a few seconds after
 * Reload closed it (2026-12-09), and the overlay with DroiDeck's on-screen gamepad shown over the
 * Reload button (2026-12-15).
 */
public final class OverlayMatchTest {
    private static int failures = 0;

    public static void main(String[] args) throws Exception {
        File dir = new File(args.length > 0 ? args[0] : "test/fixtures");
        BufferedImage overlay = ImageIO.read(new File(dir, "overlay-dex-1920x1080.png"));
        BufferedImage gamepad = ImageIO.read(new File(dir, "overlay-gamepad-dex-1920x1080.png"));
        BufferedImage game = ImageIO.read(new File(dir, "game-dex-1920x1080.png"));

        check("real overlay matches", visible(overlay));
        check("real overlay under DroiDeck's on-screen gamepad matches", visible(gamepad));
        check("real game frame does not match", !visible(game));

        int[] t = OverlayMatch.tap(1920, 1080);
        // The tap lands on white pill (with and without the gamepad), with white above and below,
        // and outside the gamepad's left stick hit box (x 162-323).
        for (BufferedImage img : new BufferedImage[] {overlay, gamepad}) {
            check("tap is inside the white Reload pill",
                    minChannel(img.getRGB(t[0], t[1])) >= 235
                            && minChannel(img.getRGB(t[0], t[1] - 8)) >= 235
                            && minChannel(img.getRGB(t[0], t[1] + 8)) >= 235);
        }
        check("tap is right of the left stick hit box", t[0] > 323);

        // A single disturbed point (each WHITE and each BLACK one in turn) breaks the match.
        for (int[] pt : OverlayMatch.WHITE) {
            check("white point " + pt[0] + "," + pt[1] + " is required",
                    !visible(withPixel(overlay, pt[0], pt[1], 0x808080)));
        }
        for (int[] pt : OverlayMatch.BLACK) {
            check("black point " + pt[0] + "," + pt[1] + " is required",
                    !visible(withPixel(overlay, pt[0], pt[1], 0x303030)));
        }

        // Uniform frames never match (loading screens, black transitions, white flashes).
        check("all black", !visible(solid(1920, 1080, 0x000000)));
        check("all white", !visible(solid(1920, 1080, 0xFFFFFF)));

        // Scaling: the overlay drawn at 1280x720 matches, and taps the scaled pill.
        BufferedImage small = scaled(overlay, 1280, 720);
        check("1280x720 overlay matches", visible(small));
        int[] ts = OverlayMatch.tap(1280, 720);
        check("1280x720 tap at 217,562 (got " + ts[0] + "," + ts[1] + ")", ts[0] == 217 && ts[1] == 562);

        // Non-16:9 frames (phone panel) are never matched.
        check("phone panel 2340x1080 not applicable", !OverlayMatch.applies(2340, 1080));
        check("portrait not applicable", !OverlayMatch.applies(1080, 1920));
        check("zero size not applicable", !OverlayMatch.applies(0, 0));

        if (failures > 0) {
            System.out.println(failures + " FAILED");
            System.exit(1);
        }
        System.out.println("all OverlayMatchTest checks passed");
    }

    private static boolean visible(final BufferedImage img) {
        return OverlayMatch.visible(new OverlayMatch.Pixels() {
            @Override
            public int rgb(int x, int y) {
                return img.getRGB(x, y) & 0xFFFFFF;
            }
        }, img.getWidth(), img.getHeight());
    }

    private static BufferedImage withPixel(BufferedImage src, int x, int y, int rgb) {
        BufferedImage c = new BufferedImage(src.getWidth(), src.getHeight(), BufferedImage.TYPE_INT_RGB);
        c.getGraphics().drawImage(src, 0, 0, null);
        c.setRGB(x, y, rgb);
        return c;
    }

    private static BufferedImage solid(int w, int h, int rgb) {
        BufferedImage c = new BufferedImage(w, h, BufferedImage.TYPE_INT_RGB);
        for (int y = 0; y < h; y++) {
            for (int x = 0; x < w; x++) {
                c.setRGB(x, y, rgb);
            }
        }
        return c;
    }

    private static BufferedImage scaled(BufferedImage src, int w, int h) {
        BufferedImage c = new BufferedImage(w, h, BufferedImage.TYPE_INT_RGB);
        java.awt.Graphics2D g = c.createGraphics();
        g.setRenderingHint(java.awt.RenderingHints.KEY_INTERPOLATION,
                java.awt.RenderingHints.VALUE_INTERPOLATION_BILINEAR);
        g.drawImage(src, 0, 0, w, h, null);
        g.dispose();
        return c;
    }

    private static int minChannel(int rgb) {
        return Math.min((rgb >> 16) & 0xFF, Math.min((rgb >> 8) & 0xFF, rgb & 0xFF));
    }

    private static void check(String name, boolean ok) {
        if (!ok) {
            failures++;
            System.out.println("FAIL " + name);
        }
    }
}

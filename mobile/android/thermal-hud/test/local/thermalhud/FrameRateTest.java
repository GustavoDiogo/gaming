package local.thermalhud;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;

/** Plain-JDK test (no JUnit): `./build.sh test`. Arg: the fixtures directory. Exits 1 on failure. */
public final class FrameRateTest {
    private static int failures = 0;

    public static void main(String[] args) throws Exception {
        String dir = args[0];
        // `dumpsys SurfaceFlinger --frontend`, trimmed to DroiDeck's and the HUD's layers.
        // Captured 2026-12-17 in Morrowind (OpenMW), 2.04 s apart (/proc/uptime around each dump).
        String first = read(dir + "/sf-frontend-droiddeck-1.txt");
        String second = read(dir + "/sf-frontend-droiddeck-2.txt");

        long[] a = FrameRate.counter(first);
        long[] b = FrameRate.counter(second);
        check("counter found", a != null && b != null);
        eql("layer id", a[0], 18463);
        eql("frame 1", a[1], 51536);
        eql("frame 2", b[1], 51658);
        int real = FrameRate.fps(a, 0L, b, 2_040_000_000L);
        check("real capture ~60 fps (got " + real + ")", real >= 58 && real <= 61);

        check("no game layer", FrameRate.counter("  Layer [12] fc77ef ThermalHUD#12\n    invisible\n") == null);
        check("game layer without frame=", FrameRate.counter(
                "  Layer [7] droiddeck_wayland_game#7\n    invisible reason=hidden\n") == null);
        check("empty", FrameRate.counter("") == null);
        long[] later = FrameRate.counter("  Layer [7] other#7\n    frame=1\n"
                + "  Layer [9] droiddeck_wayland_game#9\n    visible reason= buffer=1 frame=300 contentDirty\n");
        check("skips other layers", later != null && later[0] == 9 && later[1] == 300);

        long sec = 1_000_000_000L;
        eq("paused game: counter unchanged -> 0", FrameRate.fps(new long[] {9, 300}, 0, new long[] {9, 300}, 2 * sec), 0);
        eq("30 fps", FrameRate.fps(new long[] {9, 300}, 0, new long[] {9, 360}, 2 * sec), 30);
        eq("first sample -> unknown", FrameRate.fps(null, 0, new long[] {9, 300}, sec), -1);
        eq("game layer gone -> unknown", FrameRate.fps(new long[] {9, 300}, 0, null, sec), -1);
        eq("new session (new layer id) -> unknown", FrameRate.fps(new long[] {9, 300}, 0, new long[] {11, 5}, sec), -1);
        eq("new session with a higher counter -> unknown", FrameRate.fps(new long[] {9, 300}, 0, new long[] {11, 400}, sec), -1);
        eq("counter went back -> unknown", FrameRate.fps(new long[] {9, 300}, 0, new long[] {9, 200}, sec), -1);
        eq("no time passed -> unknown", FrameRate.fps(new long[] {9, 300}, sec, new long[] {9, 310}, sec), -1);

        if (failures > 0) {
            System.out.println(failures + " FAILED");
            System.exit(1);
        }
        System.out.println("FrameRateTest OK");
    }

    private static String read(String path) throws Exception {
        return new String(Files.readAllBytes(Paths.get(path)), StandardCharsets.UTF_8);
    }

    private static void check(String name, boolean ok) {
        if (!ok) {
            failures++;
            System.out.println("FAIL " + name);
        }
    }

    private static void eq(String name, int got, int want) {
        check(name + " (got " + got + ", want " + want + ")", got == want);
    }

    private static void eql(String name, long got, long want) {
        check(name + " (got " + got + ", want " + want + ")", got == want);
    }
}

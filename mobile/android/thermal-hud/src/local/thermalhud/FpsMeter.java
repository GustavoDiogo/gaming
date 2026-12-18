package local.thermalhud;

import android.util.Log;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

/**
 * Game frame rate from SurfaceFlinger's frame counter (see {@link FrameRate}), sampled off the
 * main thread, one `dumpsys SurfaceFlinger --frontend` (~25 ms, 150 KB) per badge refresh; no
 * effect on DroiDeck's frame pacing measured 2026-12-17 at one dump per 2 s.
 * Needs android.permission.DUMP (`adb shell pm grant local.thermalhud android.permission.DUMP`);
 * without it dumpsys answers "Permission Denial" and {@link #fps} stays -1, so the badge simply
 * shows no FPS. The first sample of a session has nothing to compare with, so FPS appears on the
 * second refresh.
 */
final class FpsMeter {
    private static final String TAG = "ThermalHud.Fps";
    private static final long TIMEOUT_MS = 1500;

    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private volatile boolean busy;
    private volatile boolean warned;
    private volatile boolean loggedSample;
    /** Last counter sample {layer id, frame} and when it was taken; touched only by the worker. */
    private long[] previous;
    private long previousNs;
    /** Last measured frames per second, -1 when unknown. */
    volatile int fps = -1;

    /** Starts one sample unless the previous one is still running. */
    void sample() {
        if (busy) {
            return;
        }
        busy = true;
        worker.execute(new Runnable() {
            @Override
            public void run() {
                try {
                    fps = measure();
                } finally {
                    busy = false;
                }
            }
        });
    }

    void reset() {
        fps = -1;
    }

    void shutdown() {
        worker.shutdownNow();
    }

    private int measure() {
        long[] current = FrameRate.counter(run("dumpsys", "SurfaceFlinger", "--frontend"));
        long now = System.nanoTime();
        int value = FrameRate.fps(previous, previousNs, current, now);
        if (!loggedSample && current != null) {
            loggedSample = true;
            Log.i(TAG, "game layer " + current[0] + " frame " + current[1]);
        }
        previous = current;
        previousNs = now;
        return value;
    }

    private String run(String... cmd) {
        Process p = null;
        try {
            p = new ProcessBuilder(cmd).redirectErrorStream(true).start();
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            try (InputStream in = p.getInputStream()) {
                byte[] buf = new byte[8192];
                int n;
                while ((n = in.read(buf)) > 0) {
                    out.write(buf, 0, n);
                }
            }
            p.waitFor(TIMEOUT_MS, TimeUnit.MILLISECONDS);
            String text = out.toString("UTF-8");
            if (!warned && text.contains("Permission Denial")) {
                warned = true;
                Log.w(TAG, "dumpsys denied: grant android.permission.DUMP to show FPS");
            }
            return text;
        } catch (Exception e) {
            if (!warned) {
                warned = true;
                Log.w(TAG, "cannot run dumpsys; FPS not shown", e);
            }
            return "";
        } finally {
            if (p != null) {
                p.destroy();
            }
        }
    }
}

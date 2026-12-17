package local.thermalhud;

/** Plain-JDK test (no JUnit): `./build.sh test`. Exits 1 on any failure. */
public final class A11yListTest {
    private static int failures = 0;
    private static final String LONG = "local.thermalhud/local.thermalhud.OverlayCloser";
    private static final String SHORT = "local.thermalhud/.OverlayCloser";
    private static final String OTHER = "com.example/.Other";

    public static void main(String[] args) {
        eq("add to null", A11yList.with(null, LONG, SHORT), LONG);
        eq("add to empty", A11yList.with("", LONG, SHORT), LONG);
        eq("add after other", A11yList.with(OTHER, LONG, SHORT), OTHER + ":" + LONG);
        eq("already there (long)", A11yList.with(OTHER + ":" + LONG, LONG, SHORT), OTHER + ":" + LONG);
        eq("already there (short)", A11yList.with(SHORT, LONG, SHORT), SHORT);
        eq("empty entries dropped on add", A11yList.with(":" + OTHER + ":", LONG, SHORT), OTHER + ":" + LONG);

        eq("remove from null", A11yList.without(null, LONG, SHORT), "");
        eq("remove only entry", A11yList.without(LONG, LONG, SHORT), "");
        eq("remove keeps other", A11yList.without(OTHER + ":" + LONG, LONG, SHORT), OTHER);
        eq("remove short spelling", A11yList.without(SHORT + ":" + OTHER, LONG, SHORT), OTHER);
        eq("remove both spellings", A11yList.without(LONG + ":" + OTHER + ":" + SHORT, LONG, SHORT), OTHER);
        eq("absent: unchanged", A11yList.without(OTHER, LONG, SHORT), OTHER);
        eq("prefix is not a match", A11yList.without(LONG + "Extra", LONG, SHORT), LONG + "Extra");

        check("contains long", A11yList.contains(OTHER + ":" + LONG, LONG, SHORT));
        check("contains short", A11yList.contains(SHORT, LONG, SHORT));
        check("not contains", !A11yList.contains(OTHER, LONG, SHORT));
        check("null contains nothing", !A11yList.contains(null, LONG, SHORT));

        if (failures > 0) {
            System.out.println(failures + " FAILED");
            System.exit(1);
        }
        System.out.println("all A11yListTest checks passed");
    }

    private static void eq(String name, String got, String want) {
        check(name + " (got '" + got + "')", want.equals(got));
    }

    private static void check(String name, boolean ok) {
        if (!ok) {
            failures++;
            System.out.println("FAIL " + name);
        }
    }
}

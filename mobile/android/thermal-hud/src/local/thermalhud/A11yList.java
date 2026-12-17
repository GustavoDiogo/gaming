package local.thermalhud;

/**
 * Edits Settings.Secure ENABLED_ACCESSIBILITY_SERVICES, a colon-separated list of component names
 * (pure Java, plain JDK test). A component may be stored long ("pkg/pkg.Cls") or short
 * ("pkg/.Cls"), so callers pass every spelling of the same component.
 */
final class A11yList {
    private A11yList() {
    }

    /** The list with the component present (appended once, other entries kept in order). */
    static String with(String list, String... names) {
        if (contains(list, names)) {
            return list == null ? "" : list;
        }
        String base = clean(list);
        return base.isEmpty() ? names[0] : base + ":" + names[0];
    }

    /** The list without any spelling of the component; other entries kept in order. */
    static String without(String list, String... names) {
        StringBuilder out = new StringBuilder();
        for (String e : split(list)) {
            if (!matches(e, names)) {
                if (out.length() > 0) {
                    out.append(':');
                }
                out.append(e);
            }
        }
        return out.toString();
    }

    static boolean contains(String list, String... names) {
        for (String e : split(list)) {
            if (matches(e, names)) {
                return true;
            }
        }
        return false;
    }

    private static String clean(String list) {
        return without(list);   // no names: drops only empty entries
    }

    private static String[] split(String list) {
        if (list == null) {
            return new String[0];
        }
        java.util.List<String> out = new java.util.ArrayList<>();
        for (String e : list.split(":")) {
            String t = e.trim();
            if (!t.isEmpty()) {
                out.add(t);
            }
        }
        return out.toArray(new String[0]);
    }

    private static boolean matches(String entry, String[] names) {
        for (String n : names) {
            if (entry.equals(n)) {
                return true;
            }
        }
        return false;
    }
}

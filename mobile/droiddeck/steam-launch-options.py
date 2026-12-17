"""Put a wrapper in front of a game's Steam launch options, in one localconfig.vdf.

  python3 steam-launch-options.py <localconfig.vdf> <appid> <wrapper>
  e.g. 12210 /root/gta-trim.sh (GTA IV), 22320 /root/openmw/openmw-launch.sh (Morrowind -> OpenMW)

Result: "<wrapper> %command% <old options>". Edit only with Steam closed; the callers back the
file up first. Idempotent: does nothing if the wrapper is already there.
"""
import re, sys
if len(sys.argv) != 4:
    sys.exit(__doc__)
path, APP, WRAP = sys.argv[1:4]
s = open(path, encoding="utf-8").read()
TOK = re.compile(r'"((?:[^"\\]|\\.)*)"')

def close_of(s, o):
    d, i = 0, o
    while i < len(s):
        c = s[i]
        if c == '"':
            i = TOK.match(s, i).end(); continue
        if c == "{": d += 1
        elif c == "}":
            d -= 1
            if d == 0: return i
        i += 1
    sys.exit("unbalanced braces")

def child(s, o, key):
    """Index of '{' for direct child block `key` of the block opened at o."""
    end, d, i = close_of(s, o), 0, o + 1
    while i < end:
        c = s[i]
        if c == '"':
            m = TOK.match(s, i); j = m.end(); k = j
            while s[k] in " \t\r\n": k += 1
            if d == 0 and s[k] == "{" and m.group(1).lower() == key.lower(): return k
            i = j; continue
        if c == "{": d += 1
        elif c == "}": d -= 1
        i += 1
    return None

o = s.index("{")
for key in ("Software", "Valve", "Steam", "apps"):
    o = child(s, o, key)
    if o is None: sys.exit(f"block {key!r} not found")
app = child(s, o, APP)
if app is None:
    end = close_of(s, o); ls = s.rfind("\n", 0, end) + 1; ind = s[ls:end] + "\t"
    s = s[:ls] + f'{ind}"{APP}"\n{ind}{{\n{ind}}}\n' + s[ls:]
    app = child(s, o, APP)
end = close_of(s, app)
body = s[app:end]
m = re.search(r'"LaunchOptions"\s*"((?:[^"\\]|\\.)*)"', body, re.I)
old = m.group(1) if m else ""
print("old LaunchOptions:", repr(old))
if WRAP in old:
    print("already set"); sys.exit(0)
new = f"{WRAP} {old}" if "%command%" in old else f"{WRAP} %command% {old}".rstrip()
if m:
    s = s[:app + m.start(1)] + new + s[app + m.end(1):]
else:
    ls = s.rfind("\n", 0, end) + 1; ind = s[ls:end] + "\t"
    s = s[:ls] + f'{ind}"LaunchOptions"\t\t"{new}"\n' + s[ls:]
open(path + ".tmp", "w", encoding="utf-8").write(s)
import os; os.replace(path + ".tmp", path)
print("new LaunchOptions:", repr(new))

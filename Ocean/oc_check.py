"""oc_check.py - stops the build when something does not fit, so that no run is needed to see it

    python -I oc_check.py BUILD_FOLDER TOOLS_FOLDER

It reads ocean.n64 itself. THE TEXTS: every LpmTextPrint and LpmTextLayout, laid out by tools/pmfont.py's reference layout with the
fonts just made, its changing parts at their widest, against the picture less a margin of 16, and a page of the title card above its
last line. THE FILES: each against the room the program gives it. THE MEMORY MAP: no place runs into the next.
"""
import os
import re
import sys

sys.dont_write_bytecode = True
OUT, TOOLS = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import pmfont                                               # noqa: E402

SOURCE = open(os.path.join(HERE, "ocean.n64"), encoding="utf8").read()
CODE = "\n".join(re.sub(r'^((?:[^";]|"[^"]*")*);.*$', r"\1", l) for l in SOURCE.split("\n"))
FONTS = {"small": "oc_small.pmft", "title": "oc_title.pmft"}
LEFT, RIGHT = 16, 304
bad = []


def say(ok, text):
    print(("  ok   " if ok else "  DOES NOT FIT  ") + text)
    if not ok:
        bad.append(text)


def pieces(text, mark, end=None):
    """text cut at every mark outside brackets and quotes; with end, up to the bracket that closes."""
    out, depth, quoted, now = [], 0, False, ""
    for c in text:
        if c == '"':
            quoted = not quoted
        if not quoted:
            if c == ")" and depth == 0 and end:
                break
            depth += (c == "(") - (c == ")")
            if c == mark and depth == 0:
                out.append(now.strip())
                now = ""
                continue
        now += c
    return out + [now.strip()]


def widest(expression, names):
    """Every text the expression can be, its numbers at their widest."""
    texts = [""]
    for p in pieces(expression, "+"):
        if p.startswith('"'):
            v = [p[1:-1]]
        elif p in ("nl", "q"):
            v = ["\n" if p == "nl" else '"']
        elif p.startswith("Tenth("):
            v = ["88.8"]
        elif p.startswith("Str("):
            v = ["888"]
        elif p in names:
            v = names[p]
        else:
            raise SystemExit("oc_check.py does not know the term " + p)
        texts = [t + x for t in texts for x in v]
    return texts


def arguments(line, call):
    return pieces(line[line.index(call + "(") + len(call) + 1:], ",", True)


def box(font, text, width, spacing):
    """left, right, bottom of what the layout draws."""
    f = {0: (pmfont.PmFont(open(os.path.join(OUT, FONTS[font]), "rb").read()), 0)}
    e = pmfont.layout(f, text.encode(), width=width, wrap=2 if width else 0, spacing=spacing)
    e = e[0] if isinstance(e, tuple) else e
    return min(g[0] for g in e), max(g[0] + g[3] for g in e), max(g[1] + g[4] for g in e)


names = {"a": re.findall(r'\ba(?:\.s)? = "([^"]*)"', CODE)}
centred, checked = False, 0
for line in CODE.split("\n"):
    if "LpmTextParams(" in line:
        centred = "#LPM_TEXT_CENTER" in line
    if "LpmTextPrint(" in line:
        font, x, y, text = arguments(line, "LpmTextPrint")
        for t in widest(text, names):
            l, r, b = box(font, t, 0, 0)
            l, r = (int(x) - (r - l) // 2, int(x) + (r - l) // 2) if centred else (int(x) + l, int(x) + r)
            say(l >= LEFT and r <= RIGHT and int(y) + b <= 232, "%3d to %3d, to line %3d: %s" % (l, r, int(y) + b, t))
            checked += 1
    if "LpmTextLayout(" in line:
        _, _, font, text = arguments(line, "LpmTextLayout")
        for t in widest(text, {}):
            l, r, b = box(font, t, 288, 1)
            say(r <= 288 and 40 + b <= 212, "a page of the card: to %d, to line %d of 212" % (16 + r, 40 + b))
            checked += 1
if checked < 8:
    raise SystemExit("oc_check.py found only %d texts" % checked)

value = {n: int(v, 16) for n, v in re.findall(r"#(\w+) = \$([0-9A-F]+)", CODE)}
for name, room in (("oc_sea.bin", "SEA_ROOM"), ("oc_mesh.bin", "MESHES_ROOM"), ("oc_art.bin", "ART_ROOM")):
    size = os.path.getsize(os.path.join(OUT, name))
    say(size <= value[room], "%s: %d bytes of %d" % (name, size, value[room]))
for name, words in zip(("oc_small.pmft", "oc_title.pmft"), re.search(r"fontA\.q\[(\d+)\], Dim fontB\.q\[(\d+)\]", CODE).groups()):
    size = os.path.getsize(os.path.join(OUT, name))
    say(size <= int(words) * 8, "%s: %d bytes of %d" % (name, size, int(words) * 8))
half = value["LISTS_ROOM"] // 2
say(half <= 255 * 1024 and half % 1024 == 0, "a 3D buffer: %d bytes, 255 KB at most" % half)
places = [("PICTURES", 460800), ("ZBUFFER", 153600), ("WORK", value["WORK_ROOM"]), ("LISTS", value["LISTS_ROOM"]), ("SPECTRUM", 0x4000), ("HALFWAY", 0x4000),
          ("FIELDS", 0xC000), ("WATER", 0x1000), ("NUMBERS", 0x380), ("STAMPS", 40), ("SOFT", 0x88), ("SEA", value["SEA_ROOM"]), ("MESHES", value["MESHES_ROOM"]),
          ("ART", value["ART_ROOM"]), ("SHOWN", 0x4000), ("FRAMES", 0x600), ("OBJECTS", 7 * 0x80), ("OUT", 256), ("KEPT", 0x4000), ("PROG", 0xB000)]
for (n, size), (m, _) in zip(places, places[1:] + [("", 0)]):
    end = value[n] + size
    if end > value.get(m, 0xA03C0000):
        say(False, "%s ends at %X, over %s" % (n, end, m or "the library's own memory"))
if bad:
    raise SystemExit("%d do not fit" % len(bad))
print("oc_check.py: %d texts, the files and the memory map fit" % checked)

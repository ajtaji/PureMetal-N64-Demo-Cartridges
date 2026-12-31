"""sm_check.py - stops the build when a text does not fit its room, so that no run is needed to see it

    python -I sm_check.py BUILD_FOLDER TOOLS_FOLDER

It reads the texts, their places, the wrapping width, the spacing and the rooms from sm_card.n64 and shadow_maps.n64 themselves, and
lays them out with tools/pmfont.py's layout: the reference that LpmTextLayoutAt (lpm_font.n64) is a port of. Advances, kerning and
the line's height come from the .pmft files just made. A page of the card must leave one line free above the last line.
"""
import os
import re
import sys

sys.dont_write_bytecode = True
OUT, TOOLS = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import pmfont                                               # noqa: E402

CARD, MAIN = (open(os.path.join(HERE, n), encoding="utf-8").read() for n in ("sm_card.n64", "shadow_maps.n64"))
FONT = {n: pmfont.PmFont(open(os.path.join(OUT, "sm_%s.pmft" % n), "rb").read()) for n in ("small", "title")}
LEFT, RIGHT = 16, 304
bad, checked = [], 0


def say(ok, text):
    global checked
    checked += 1
    print(("  ok            " if ok else "  DOES NOT FIT  ") + text)
    if not ok:
        bad.append(text)


def number(name, code):
    return int(re.search(r"^#%s = (\d+)" % name, code, re.M).group(1))


def pieces(text, mark, end=False):
    """text cut at every mark outside brackets and quotes; with end, only as far as the bracket that closes."""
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


def calls(name, code):
    for m in re.finditer(r"^[^;\n]*", code, re.M):
        for c in re.finditer(name + r"\(", m.group()):
            yield pieces(code[m.start() + c.end():m.end() + code[m.end():].index("\n")], ",", True)


def lay(font, text, width=0, spacing=0):
    """left, top, right, bottom of the glyphs; the lines; the rows; the glyphs"""
    e, lines, rows = pmfont.layout({0: (FONT[font], 0)}, text.encode(), width=width, wrap=2 if width else 0, spacing=spacing)
    return min(g[0] for g in e), min(g[1] for g in e), max(g[0] + g[3] for g in e), max(g[1] + g[4] for g in e), lines, rows, len(e)


def join(expression, names):
    """The text of an expression, its numbers at their widest."""
    t = ""
    for p in pieces(expression, "+"):
        if p.startswith('"'):
            t += p[1:-1]
        elif p in names:
            t += names[p]
        elif p == "Chr(10)":
            t += "\n"
        elif p.startswith("Tenth("):
            t += WIDE * 2 + "." + WIDE
        elif p.startswith("Hundredth("):
            t += "0." + WIDE * 2
        elif p == "Str(#SM_SIZE)":
            t += "160"
        elif p == "Str(late)":
            t += WIDE * 4
        else:
            raise SystemExit("sm_check.py does not know the term " + p)
    return t


small = FONT["small"]
WIDE = max("0123456789", key=lambda c: small.glyphs[small.glyph(ord(c))][4])

# the title card
top, foot = number("TEXT", CARD), number("FOOT", CARD)
width, _, _, _, _, spacing = next(calls("LpmTextParams", CARD))
width, spacing = int(width), int(spacing)
room, line = foot - top, small.line + spacing
glyphs = int(re.search(r"Dim cardA\.q\[(\d+)\]", MAIN).group(1)) * 8
for n, (_, _, _, text) in enumerate(calls("LpmTextLayout", CARD)):
    l, _, r, _, lines, rows, count = lay("small", join(text, {"q": '"', "nl": "\n\n"}), width, spacing)
    left = room - rows
    say(rows <= room - line, "title page %d: %d lines, %d rows of %d, %s" %
        (n + 1, lines, rows, room, "%d too many" % -left if left < 0 else "%d left (a line is %d)" % (left, line)))
    # (the wrapping holds the advances to the width; a last letter's image may stand a pixel out of its advance)
    say(16 + l >= LEFT and 16 + r <= RIGHT + 1, "title page %d: columns %d to %d" % (n + 1, 16 + l, 16 + r))
    say(32 + 16 * count <= glyphs, "title page %d: %d bytes laid out, of %d" % (n + 1, 32 + 16 * count, glyphs))
for font, x, y, text in calls("LpmTextPrint", CARD):
    l, t, r, b = lay(font, text[1:-1])[:4]
    y = foot if y == "#FOOT" else int(y)
    l, r = int(x) - (r - l + 1) // 2, int(x) + (r - l + 1) // 2
    say(l >= LEFT and r <= RIGHT and y + b <= (34 if y < top else 240), "title card, columns %d to %d, rows %d to %d: %s" % (l, r, y + t, y + b, text))

# the picture's labels and the lines under it
picture = 216
heads = re.findall(r'\ba = "(\^1[^"]*)"', MAIN)
for font, x, y, text in calls("LpmTextPrint", MAIN):
    x = int(x)
    if text == "a":                                         # one of the two lines in the bar
        long = re.findall(r'^  a = ((?:a \+ )?"(?!\^).*)$', MAIN, re.M)
        for t in [join(long[0], {"a": h}) for h in heads] if y == "215" else [join(long[1], {})]:
            l, tp, r, b = lay(font, t)[:4]
            say(x + r <= RIGHT and int(y) + tp >= picture and int(y) + b <= 240, "in the bar, columns %d to %d, rows %d to %d: %s" % (x + l, x + r, int(y) + tp, int(y) + b, t))
        continue
    for v in (0, 1) if "v" in y else (0,):
        at = 184 + v * 14 if y == "184 + v * 14" else int(y)
        l, tp, r, b = lay(font, join(text, {}))[:4]
        l, tp, r, b = x + l, at + tp, x + r, at + b
        if "v" in y:                                        # on the plate
            room4 = (16, 183 + v * 14, 152, 198 + v * 14)
        elif at == 198:                                     # beside the line in the middle
            room4 = (LEFT, 198, 159, picture) if x < 160 else (161, 198, RIGHT, picture)
        else:                                               # beside the map
            room4 = (LEFT, 0, 112, picture)
        say(l >= room4[0] and tp >= room4[1] and r <= room4[2] and b <= room4[3], "columns %d to %d, rows %d to %d, in %d %d %d %d: %s" % ((l, r, tp, b) + room4 + (text,)))
if "LpmRdpFillRect(16, 183 + v * 14, 152, 198 + v * 14)" not in MAIN or len(heads) != 7 or checked < 28:
    raise SystemExit("sm_check.py no longer knows the program's texts")
for name, words in zip(("small", "title"), re.search(r"fontA\.q\[(\d+)\], Dim fontB\.q\[(\d+)\]", MAIN).groups()):
    size = os.path.getsize(os.path.join(OUT, "sm_%s.pmft" % name))
    say(size <= int(words) * 8, "sm_%s.pmft: %d bytes of %d" % (name, size, int(words) * 8))
if bad:
    raise SystemExit("%d texts do not fit" % len(bad))

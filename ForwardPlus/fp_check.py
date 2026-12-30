#!/usr/bin/env python3
"""fp_check.py - the tour worked out on the PC, before a cartridge is made: it stops the build when a tile's list could be full, a buffer
is too small, a picture too long, the eye too near to a pane or a text too large, so that no run is needed to see it

    python -I fp_check.py BUILD_FOLDER [EVERY]         (EVERY: the meshes of a field in so many are worked out, 8 without it)

It reads what the cartridge carries (fp_scene.bin, fp_ways.bin, fp_numbers.bin) and, from forward_plus.n64 itself, the tour's stops, the
limits of the three cuts of the mesh and the sizes of the buffers. The tile lists are made for EVERY FIELD of the tour, whichever of them
become pictures, by the steps of fp_lists.n64rsp in floating point; the rectangles are the same but for a rounding now and then, and
for that one place in the fullest list must stay free. The lights and the tour repeat together: one tour is all of them.
"""
import math
import os
import re
import struct
import sys

import numpy as np

sys.path.insert(0, os.environ.get("PMFONT_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools")))   # the folder of pmfont.py: build.ps1 names it
import pmfont                                               # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1]
EVERY = int(sys.argv[2]) if len(sys.argv) > 2 else 8
MAIN = open(os.path.join(HERE, "forward_plus.n64"), encoding="utf-8").read()
load = lambda n: open(os.path.join(OUT, n), "rb").read()
number = lambda n: float(re.search(r"#%s = ([\d.]+)" % n, MAIN).group(1))
F = 120 / math.tan(math.radians(30))
NEAR, TOUR, STOPS = number("NEAR"), int(number("TOUR")), int(number("STOPS"))
N = struct.unpack(">88h", load("fp_numbers.bin"))
MARGIN, FARTHEST = N[44] / 256, N[45] / 256


def block(name):
    """The numbers of a DataSection table of forward_plus.n64."""
    body = MAIN[MAIN.index("\n" + name + ":") + 1:]
    out = []
    for line in body.splitlines()[1:]:
        line = line.split(";")[0].strip()
        if not line.startswith("Data.l"):
            if line:
                break
            continue
        out += [int(q.replace("$", "0x"), 0) for q in line[6:].split(",")]
    return out


def scene():
    """Each place: its kind, its middle, its three pieces (vertices, triangles, stored here), its block or -1, is it a block."""
    b = load("fp_scene.bin")
    n = struct.unpack_from(">i", b)[0]
    out = []
    for k in range(n):
        three = []
        for j in range(3):
            nv, nt, av, at, what, *mid = struct.unpack_from(">8i", b, 16 + 32 * (3 * k + j))
            kind, block, whole = (what, 0, 0) if j == 0 else (kind, what, 0) if j == 1 else (kind, block, what)
            if nv:
                v = np.frombuffer(b, ">i2", 10 * nv, av).reshape(nv, 10)[:, :3] / 256
                three.append((v, np.frombuffer(b, ">u2", 3 * nt, at).reshape(-1, 3).astype(int), True))
            else:
                three.append(three[-1][:2] + (False,))
        out.append((kind, np.array(mid) / 256, three, block - 1, whole))
    return out


WAYS = np.concatenate([np.array(struct.unpack_from(">160h", load("fp_ways.bin"), 320 * k)).reshape(20, 8) for k in range(16)], 1).astype(float)


def lights(ticks, n):
    w = WAYS[:, :n]
    x = ((w[6:9] + w[9:12] * ticks + 32768) % 65536 - 32768) / 32768
    s = 4 * x * (1 - abs(x))
    p = w[0:3] + w[3:6] * s
    p[1] += w[12] * x[1]
    return p.T / 256, w[15] / 256


def camera(eye, at):
    f = np.array(at, float) - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, (0, 1, 0))
    r /= np.linalg.norm(r)
    return np.array(eye, float), r, np.cross(r, f), f


def tiles(pos, reach, cam):
    e, r, u, f = cam
    d = pos - e
    x, y, z = d @ r, d @ u, d @ f
    a, b = math.atan(160 / F), math.radians(30)
    R = reach + MARGIN
    keep = (z * math.sin(a) - abs(x) * math.cos(a) + R >= 0) & (z * math.sin(b) - abs(y) * math.cos(b) + R >= 0) & (z + R >= NEAR) & (z < FARTHEST)
    n0, n1 = np.maximum(z - reach, NEAR), np.maximum(z + reach, NEAR)
    side = lambda v, near: v / np.where((v < 0) == near, n0, n1)
    cut = lambda v, most: np.clip(np.floor(v), 0, most).astype(int)
    c0, c1 = cut(10 + F / 16 * side(x - reach, True), 19), cut(10 + F / 16 * side(x + reach, False), 19)
    r0, r1 = cut(7.5 - F / 16 * side(y + reach, False), 14), cut(7.5 - F / 16 * side(y - reach, True), 14)
    count = np.zeros((15, 20), int)
    for i in np.nonzero(keep)[0]:
        count[r0[i]:r1[i] + 1, c0[i]:c1[i] + 1] += 1
    return count, int(keep.sum())


def planes(cam, p):
    """How far inside each side of the picture's pyramid the points are, 5 rows."""
    e, r, u, f = cam
    a, b = math.atan(160 / F), math.radians(30)
    q = p - e
    x, y, z = q @ r, q @ u, q @ f
    return np.stack([z * math.sin(a) - x * math.cos(a), z * math.sin(a) + x * math.cos(a), z * math.sin(b) - y * math.cos(b), z * math.sin(b) + y * math.cos(b), z - NEAR])


def choose(places, cam):
    """The meshes the program shows: a place's cut by the distance, a block instead of its patches when all of them are far; a mesh when
    its box is not wholly outside a side of the pyramid."""
    near, far, out = number("CUT_NEAR"), number("CUT_FAR"), []
    away = [np.linalg.norm(q[1] - cam[0]) for q in places]
    apart = {q[3] for q, d in zip(places, away) if d < far}
    for k, (_, _, three, block, whole) in enumerate(places):
        if (whole and k in apart) or (block >= 0 and block not in apart):
            continue
        c = 0 if away[k] < near else 1 if away[k] < far else 2
        lo, hi = BOX.setdefault((k, c), (three[c][0].min(0), three[c][0].max(0)))
        box = np.array([(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        if (planes(cam, box).max(1) >= 0).all():
            out.append((k, c, away[k]))
    return out


BOX = {}


def seen(places, cam):
    """vertices lit, triangles in the picture, meshes"""
    nv = nt = 0
    shown = choose(places, cam)
    for k, c, _ in shown:
        v, t = places[k][2][c][:2]
        nv += (len(v) + 15) & ~15
        s, p = planes(cam, v), v[t]
        front = np.einsum("ij,ij->i", np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), cam[0] - p[:, 0]) > 0
        nt += int((front & ~(s[:, t].max(2) < 0).any(0)).sum())
    return nv, nt, len(shown)


def tour(ticks):
    """The eye and the point looked at: Catmull and Rom's curve through the stops."""
    s = np.array(block("stops"), float).reshape(-1, 6) / 100
    leg, u = divmod(ticks, TOUR / STOPS)
    u /= TOUR / STOPS
    w = (u * (u * (2 - u) - 1), u * u * (3 * u - 5) + 2, u * (u * (4 - 3 * u) + 1), u * u * (u - 1))
    p = sum(q / 2 * s[(int(leg) + j - 1) % STOPS] for j, q in enumerate(w))
    return p[:3], p[3:]


LINES = ["^1Every light, every vertex^0   held at 15 pictures/s", "^1Lights off^0   30.0 pictures/s   late 10000", "128 of 128 lit   a tile is full: 10000 left out",
         "88 of 128 lit   a tile 14.8, most 16   sums 288888 of 408888", "3888 vertices   lists 0.8  light 28.8  every 28.8  all 38.8 ms"]


def widest():
    """The right end of the widest head-up line, all with their widest numbers."""
    font = pmfont.PmFont(load("fp_small.pmft"))
    return 20 + max(g[0] + g[3] for t in LINES for g in pmfont.layout({0: (font, 0)}, t.encode())[0])


def card():
    """The title card's two pages: do they fit?"""
    font, bad = pmfont.PmFont(load("fp_small.pmft")), []
    room = number("FOOT") - number("TEXT")
    for page, text in re.findall(r"LpmTextLayout\(@(card[AB])\[0\], 2048 \* 8, small, (.*)\)", MAIN):
        words = {"nl": "\n\n", "q": '"', "Chr(10)": "\n"}
        t = "".join(a if b == "" else words[b] for a, b in re.findall(r'"([^"]*)"|(nl|q|Chr\(10\))', text))
        g, lines, rows = pmfont.layout({0: (font, 0)}, t.encode(), width=288, wrap=2, spacing=1)
        low, right = max(rows, max(q[1] + q[4] for q in g)), max(q[0] + q[3] for q in g)
        print("  the title card, %s: %d of %d rows, %d of 288 columns, %d of 2048 glyphs" % (page, low, room, right, len(g)))
        if low > room or right > 290:
            bad.append("a page of the title card is too long")
    title = pmfont.PmFont(load("fp_title.pmft"))
    for t in re.findall(r'LpmTextPrint\(title, 160, 13, "([^"]*)"', MAIN):
        if max(q[0] + q[3] for q in pmfont.layout({0: (title, 0)}, t.encode())[0]) > 300:
            bad.append("a title is too wide")
    return bad


def off(p, cam):
    """How far the eye is from the box of the vertices p."""
    lo, hi = p.min(0), p.max(0)
    return np.linalg.norm(np.maximum(np.maximum(lo - cam[0], cam[0] - hi), 0))


def main():
    places = scene()
    n = int(number("LIGHTS"))
    if len(block("stops")) != 6 * STOPS:
        raise SystemExit("fp_check.py: the tour has not %d stops" % STOPS)
    if any(abs(v) % (65536 // math.gcd(65536, TOUR)) for v in WAYS[9:12].ravel()):
        raise SystemExit("fp_check.py: a light's way does not repeat with the tour")
    rows = []
    for t in range(TOUR):
        cam = camera(*tour(t))
        count, listed = tiles(*lights(t, n), cam)
        rows.append((t, int(count.max()), count.mean(), listed) + (seen(places, cam) if t % EVERY == 0 else (0, 0, 0)))
    print("the tour's %d fields worked out, %d lights, %d places" % (TOUR, n, len(places)))
    for i, what in enumerate(("", "the longest list", "lights a tile", "lights in the lists", "vertices lit", "triangles in the picture", "meshes")):
        if i:
            v = [r[i] for r in rows if i < 4 or r[0] % EVERY == 0]
            print("  %-26s average %7.1f   most %7.1f at field %d" % (what, sum(v) / len(v), max(v), max(rows, key=lambda r: r[i])[0]))
    top = [max(r[i] for r in rows) for i in range(7)]
    room = 0
    for _, _, three, _, _ in places:                      # a mesh: its head, its vertices, 3 bytes a triangle, and a batch of at most 40 bytes for each 16
        room += sum(112 + (len(v) + 15 & ~15) * 24 + len(t) * 3 + (len(t) // 16 + 1) * 40 for v, t, own in three if own)
    at = lambda k: int(re.search(r"#%s = \$([0-9A-F]+)" % k, MAIN).group(1), 16)
    there = at("MESHES_FIRST_END") - at("MESHES_FIRST") - 8192 + at("MESHES_END") - at("MESHES")
    print("  the meshes need at most %d of %d bytes" % (room, there))
    print("  the widest line ends at %d of 320" % widest())
    bad = card()
    eyes = [camera(*tour(t)) for t in range(TOUR)]
    panes = min((off(q[2][0][0], cam), t) for q in places if q[0] > 4 for t, cam in enumerate(eyes))
    pillars = min((math.hypot(cam[0][0] - q[1][0], cam[0][2] - q[1][2]), t) for q in places if q[0] == 4 and q[1][1] < 2 for t, cam in enumerate(eyes))
    print("  the eye is %.1f m from a pane at field %d, %.1f m from a pillar's middle at field %d" % (panes + pillars))
    if panes[0] < number("CLEAR") or pillars[0] < 1.0:
        bad.append("the tour goes too close to a pane or a pillar")
    # Measured on 2026-12-29, one tour in the emulator: the most list bytes were 176 a triangle seen here and 21,700 more (the changes of
    # mode, the lines of text, triangles cut at the picture's edge), and a whole picture took at most 12.9 ms and 4.1 ms for every 1,000 vertices.
    size, long_ = 176 * top[5] + 24000, 13.2 + 0.0041 * top[4]
    print("  the fullest list is about %d of %d bytes, the longest picture about %.1f ms" % (size, number("LISTS_ROOM_EACH"), long_))
    if long_ > 26:
        bad.append("a picture would take more than 26 ms")
    if widest() > 310:
        bad.append("a line is too wide")
    if top[1] > 15:
        bad.append("a tile's list has no free place")
    if size > number("LISTS_ROOM_EACH") * 0.9:
        bad.append("the triangles need more than nine tenths of their buffer")
    if room > there:
        bad.append("the meshes do not fit")
    if len(places) > number("PLACES"):
        bad.append("there are more places than the program has room for")
    if bad:
        raise SystemExit("fp_check.py: " + "; ".join(bad))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""dt_assets.py - what the demo DistanceText puts on its cartridge, made at build time.

    python -I dt_assets.py <output folder> [<pmfont.py>]

Needs Pillow and numpy; the font is Lato-Regular.ttf beside this file, and its kerning is read by the font tool,
tools/pmfont.py (the second argument says where it is; without it, where it lies in the compiler's sources). It writes
three files:

  dt_glyphs.bin  the printable characters "!" to "~", 94 of them, in two sets of pictures of 32 x 32 texels, one byte a
                 texel, 1,024 bytes a glyph: first all the DISTANCE pictures, then all the ORDINARY ones.
                 Both sets have the same letters at the same places of the same cells: 24 texels to the em.
                   distance   128 on the outline, 32 more for every texel inside it, 32 less for every texel outside it,
                              so a texel says how far the outline is, up to 4 texels either way
                   ordinary   how much of the texel the letter covers, 0 to 255: what a font's picture usually holds
  dt_text.bin    the texts, laid out: where every glyph stands (the format is at write_text)
  dt_back.bin    four backgrounds, 320 x 240, RGBA 5-5-5-1, 153,600 bytes each
"""
import math
import os
import runpy
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "Lato-Regular.ttf")
PMFONT = os.path.join(HERE, "..", "..", "..", "..", "tools", "pmfont.py")

CELL = 32               # a glyph's picture is CELL x CELL texels
EM = 24                 # texels to the em
EDGE = 128              # the value on the outline
STEP = 32               # the value's change over one texel of distance
BASE = 23.5             # the baseline, texels from the cell's top
CAP = 0.717 * EM        # a capital's height
FINE = 16               # the outline is found on a grid this many times finer
FIRST, LAST = 0x21, 0x7E


# ---------------------------------------------------------------- the glyphs
def fine_mask(font, ch):
    """The letter on the fine grid (True inside), and how far its pen stands from the cell's left edge, in texels."""
    x0, y0, x1, y1 = font.getbbox(ch, anchor="ls")
    left = (CELL - (x1 - x0) / FINE) / 2.0                   # the ink in the cell's middle
    pen = round(left * FINE - x0)
    im = Image.new("L", (CELL * FINE, CELL * FINE), 0)
    ImageDraw.Draw(im).text((pen, round(BASE * FINE)), ch, font=font, fill=255, anchor="ls")
    return np.asarray(im) >= 128, pen / FINE


def distance_picture(mask):
    """At every texel's middle the distance to the outline, inside positive, as a byte."""
    pts = []
    ys, xs = np.nonzero(mask[:, 1:] != mask[:, :-1])         # the outline lies between two fine pixels that differ
    pts.append(np.stack([xs + 1.0, ys + 0.5], 1))
    ys, xs = np.nonzero(mask[1:, :] != mask[:-1, :])
    pts.append(np.stack([xs + 0.5, ys + 1.0], 1))
    pts = np.concatenate(pts) / FINE
    c = np.arange(CELL) + 0.5
    out = np.zeros((CELL, CELL))
    for j in range(CELL):
        d2 = (pts[None, :, 0] - c[:, None]) ** 2 + (pts[None, :, 1] - c[j]) ** 2
        out[j] = np.sqrt(d2.min(1))
    mid = (np.arange(CELL) * FINE) + FINE // 2
    inside = mask[mid][:, mid]
    v = np.where(inside, out, -out) * STEP + EDGE
    return np.clip(np.rint(v), 0, 255).astype(np.uint8)


def ordinary_picture(mask):
    m = mask.reshape(CELL, FINE, CELL, FINE).mean((1, 3))
    return np.rint(m * 255).astype(np.uint8)


def crop(d, least):
    """The part of a distance picture that holds the value least or more, and one texel round it, which the filter blends
    towards: x0, x1, y0, y1. Only this part of the cell is drawn: the rest would cost the drawing chip time and show nothing."""
    ys, xs = np.nonzero(d >= least)
    return max(xs.min() - 1, 0), min(xs.max() + 2, CELL), max(ys.min() - 1, 0), min(ys.max() + 2, CELL)


def make_glyphs():
    font = ImageFont.truetype(FONT, EM * FINE)
    dist, plain, pens = [], [], []
    for cp in range(FIRST, LAST + 1):
        mask, pen = fine_mask(font, chr(cp))
        dist.append(distance_picture(mask))
        plain.append(ordinary_picture(mask))
        pens.append(pen)
    return np.stack(dist), np.stack(plain), pens


# ---------------------------------------------------------------- the texts
class Layout:
    """Places the glyphs of a line: advances and kerning from the font itself."""

    def __init__(self, pens, crops):
        self.crops = crops
        self.pens = pens
        self.px = 480                                        # the font tool's units: quarter pixels at this size
        self.src = runpy.run_path(PMFONT)["open_source"](FONT, self.px)
        self.gid = {c: self.src.glyph_id(c) for c in range(0x20, LAST + 1)}
        self.kern = self.src.kerning(list(self.gid.values()))
        self.unit = EM / (self.px * 4.0)

    def line(self, text):
        """[(glyph number, x of its cell's left edge)], width; texels, the pen from 0."""
        x, prev, out = 0.0, None, []
        for ch in text:
            g = self.gid[ord(ch)]
            if prev is not None:
                x += self.kern.get((prev, g), 0) * self.unit
            if ch != " ":
                out.append((ord(ch) - FIRST, x - self.pens[ord(ch) - FIRST]))
            x += self.src.advance4(g) * self.unit
            prev = g
        return out, x


# The texts with a place of their own in the program; their order is the program's #R_ constants.
FIXED = ["Sharp at every size", "Outline", "Glow", "Shadow", "Weight", "64", "S", "Distance-field text"]
RINGS = [
    "SHARP AT EVERY ANGLE AND AT EVERY SIZE",
    "DISTANCE FIELD TEXT ON THE NINTENDO 64",
    "ONE SMALL PICTURE FOR EVERY LETTER",
]
CRAWL = """Every letter here
is a picture of only
32 by 32 texels.

But it does not hold
what the letter covers.
It holds a distance:
how far each texel is
from the outline.

The drawing chip
blends between texels,
the distance stays
right between them,
and a threshold cuts
a sharp edge from it
at every size.

Far away or close up,
it is the same
thousand bytes.

The idea is from
Chris Green of Valve,
2007.

One picture, many uses:
an outline, a glow,
a drop shadow,
thin and bold.""".split("\n")


def write_text(lay):
    """dt_text.bin, big-endian:
      +0 "DTXT"  +4 runs  +8 the rings' first run  +12, +16, +20 the words of ring 0, 1, 2  +24, +28, +32 their radii, float
      +36 the crawl's first run  +40 the crawl's lines that have text  +44 the crawl's lines in all  +48 0, 0, 0, 0
      then a run's head of 48 bytes for every run:
        +0 its glyphs' offset in the file  +4 how many  +8 its groups' offset  +12 how many  +16 its width, float
        +20, +24 its middle (px, pz), float  +28, +32 the way the text runs there, float  +36 the crawl's line number
        +40 a ring word's middle and +44 half its width, both as angles round the ring, float
      a glyph, 40 bytes, floats, in texels, of the part of its cell that is drawn (crop): +0 px, +4 pz of the left edge,
        +8 px, +12 pz of the right edge, +16 y of the top, +20 of the bottom; and where these are in the picture, in 32nds of
        a texel: +24 the left edge, +28 the right one, +32 the top, +36 the bottom.  px goes along the text, y down, pz to
        the viewer: 0 for flat text; round a ring px = R sin(x / R), pz = R cos(x / R).  The RDP takes texel k's own value
        at coordinate k, half a texel right of the texel's left side: hence the 16 less.
        A run has its glyphs twice, one list after the other: first all that the distance picture shows, for the outline and
        the glow, then only what lies up to two texels outside the letter, for the letter itself
      a group, 8 bytes: +0 the glyph's number, +4 how many of the run's glyphs in a row are that one
    A run's glyphs are sorted by their number, so that the texture memory is loaded once for each different letter.
    A flat run's middle is at (0, 0); y = 0 is half a capital above the baseline."""
    runs = []
    top = CAP / 2.0 - BASE

    def add(glyphs, width, bend, line=0, angles=(0.0, 0.0)):
        recs, near, groups = [], [], []
        for g, x in sorted(glyphs):
            for out, part in zip((recs, near), lay.crops[g]):
                x0, x1, y0, y1 = (float(v) for v in part)
                out.append(struct.pack(">10f", *bend(x + x0), *bend(x + x1), top + y0, top + y1,
                                       x0 * 32 - 16, x1 * 32 - 16, y0 * 32 - 16, y1 * 32 - 16))
            if groups and groups[-1][0] == g:
                groups[-1][1] += 1
            else:
                groups.append([g, 1])
        runs.append((recs, near, groups, width, line, angles))

    mids = []
    for t in FIXED:
        gl, w = lay.line(t)
        add(gl, w, lambda x, w=w: (x - w / 2.0, 0.0))
        mids.append((0.0, 0.0, 1.0, 0.0))
    ring0, counts, radii = len(runs), [], []
    for t in RINGS:
        space = lay.src.advance4(lay.gid[0x20]) * lay.unit * 1.6
        words = [lay.line(w) for w in t.split()]
        total = sum(w for _, w in words) + space * len(words)
        r, x = total / (2.0 * math.pi), 0.0
        for gl, w in words:
            a = (x + w / 2.0) / r
            add(gl, w, lambda q, x=x, r=r: (r * math.sin((q + x) / r), r * math.cos((q + x) / r)), 0, (a, w / 2.0 / r))
            mids.append((r * math.sin(a), r * math.cos(a), math.cos(a), -math.sin(a)))
            x += w + space
        counts.append(len(words))
        radii.append(r)
    crawl0, lines = len(runs), 0
    for k, t in enumerate(CRAWL):
        if t:
            gl, w = lay.line(t)
            add(gl, w, lambda x, w=w: (x - w / 2.0, 0.0), k)
            mids.append((0.0, 0.0, 1.0, 0.0))
            lines += 1

    at = 64 + 48 * len(runs)
    heads, body = b"", b""
    for (recs, near, groups, width, line, angles), mid in zip(runs, mids):
        g_at = at + len(body)
        body += b"".join(recs + near)
        r_at = at + len(body)
        body += b"".join(struct.pack(">2I", *g) for g in groups)
        heads += struct.pack(">4I5fI2f", g_at, len(recs), r_at, len(groups), width, *mid, line, *angles)
    head = struct.pack(">4s5I3f7I", b"DTXT", len(runs), ring0, *counts, *radii, crawl0, lines, len(CRAWL), 0, 0, 0, 0)
    most = max(len(r[0]) for r in runs)
    print("texts: %d runs, %d glyphs, %d in the longest; rings' radii %s" % (
        len(runs), sum(len(r[0]) for r in runs), most, ", ".join("%.1f" % r for r in radii)))
    return head + heads + body


# ---------------------------------------------------------------- the backgrounds
W, H = 320, 240
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0


def noise(rng, cells, octaves=5):
    """Soft noise, 0 to 1: random grids of growing fineness, stretched and added."""
    out, amp, tot = np.zeros((H, W)), 1.0, 0.0
    for o in range(octaves):
        n = cells << o
        g = rng.random((n * 3 // 4 + 2, n + 2))
        im = Image.fromarray((g * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
        out += np.asarray(im) / 255.0 * amp
        tot += amp
        amp *= 0.5
    return out / tot


def mix(a, b, t):
    t = np.clip(t, 0, 1)[..., None]
    return np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t


def to_5551(rgb):
    """0 to 255 a channel, dithered down to five bits."""
    d = np.tile(BAYER, (H // 4, W // 4))[..., None]
    v = np.clip(np.floor(np.clip(rgb, 0, 255) / 255.0 * 31.0 + d), 0, 31).astype(np.uint16)
    return ((v[..., 0] << 11) | (v[..., 1] << 6) | (v[..., 2] << 1) | 1).astype(">u2")


def backgrounds():
    rng = np.random.default_rng(64)
    y, x = np.mgrid[0:H, 0:W].astype(float)
    r = np.hypot((x - 160) / 200, (y - 120) / 150)
    # 0: a drawing board, blue, with a fine grid
    a = mix((30, 62, 118), (6, 14, 40), r)
    grid = np.where((x % 16 == 0) | (y % 16 == 0), 9.0, 0.0) + np.where((x % 80 == 0) | (y % 80 == 40), 12.0, 0.0)
    a += grid[..., None] * np.array([0.8, 1.0, 1.3])
    # 1: a sky with stars and a cloud of gas
    n1, n2 = noise(rng, 4), noise(rng, 6)
    b = mix((3, 4, 14), (10, 12, 34), y / H)
    b += np.clip(n1 - 0.48, 0, 1)[..., None] * 5.0 * np.array([70, 26, 92]) * np.clip(1.25 - y / 190, 0, 1)[..., None]
    b += np.clip(n2 - 0.52, 0, 1)[..., None] * 5.0 * np.array([16, 62, 96]) * np.clip(1.25 - y / 190, 0, 1)[..., None]
    for k in range(420):
        sx, sy, s = rng.integers(0, W), rng.integers(0, H), rng.random() ** 4
        c = np.array([200, 215, 255]) if rng.random() < 0.6 else np.array([255, 226, 190])
        b[sy, sx] += c * (0.18 + 0.82 * s)
        if s > 0.72:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                b[(sy + dy) % H, (sx + dx) % W] += c * 0.3
    # 2: dusk over still water
    t = y / 150.0
    c = mix((16, 14, 52), (120, 52, 96), t)
    c = np.where((y > 100)[..., None], mix((99, 45, 89), (244, 140, 84), (y - 100) / 50), c)
    glow = np.exp(-(((x - 160) / 120) ** 2 + ((y - 150) / 34) ** 2))
    c += glow[..., None] * np.array([70, 48, 10])
    wave = np.sin(y * 1.9 + 3 * np.sin(x / 23.0)) * 0.5 + 0.5
    sea = mix((150, 82, 82), (10, 14, 44), (y - 150) / 70) + (wave * np.exp(-((x - 160) / 70) ** 2) * 40)[..., None] * np.array([1, .6, .3])
    c = np.where((y >= 150)[..., None], sea, c)
    # 3: a dark wall with a soft light on it
    n3 = noise(rng, 24, 3)
    d = mix((74, 62, 96), (16, 14, 30), np.hypot((x - 110) / 240, (y - 70) / 170)) * (0.86 + 0.28 * n3)[..., None]
    lines = np.where(y % 60 < 1, -10.0, 0.0) + np.where(y % 60 == 1, 8.0, 0.0)
    d += lines[..., None]
    return [a, b, c, d]


def main():
    global PMFONT
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    out = sys.argv[1]
    if len(sys.argv) == 3:
        PMFONT = sys.argv[2]
    dist, plain, pens = make_glyphs()
    with open(os.path.join(out, "dt_glyphs.bin"), "wb") as f:
        f.write(dist.tobytes() + plain.tobytes())
    rim = max(int(max(d[0].max(), d[-1].max(), d[:, 0].max(), d[:, -1].max())) for d in dist)
    print("glyphs: %d, the brightest texel on a cell's rim %d of %d" % (len(dist), rim, EDGE))
    if rim >= EDGE - STEP:
        raise SystemExit("a letter comes too near its cell's rim")
    with open(os.path.join(out, "dt_text.bin"), "wb") as f:
        f.write(write_text(Layout(pens, [(crop(d, 1), crop(d, EDGE - 2 * STEP)) for d in dist])))
    with open(os.path.join(out, "dt_back.bin"), "wb") as f:
        for b in backgrounds():
            f.write(to_5551(b).tobytes())


if __name__ == "__main__":
    main()

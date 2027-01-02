# ======================================================================
#  mt_gen.py - the picture pack of a Nintendo 64 program
#  PureMetal tech demo: LoD and mega textures
# ======================================================================
#  WHAT IT IS. A PC tool (Python 3, Pillow, numpy). It draws the six inside
#  surfaces of one hall - floor, ceiling and four walls - from rules, makes
#  their mipmap levels, cuts every level into tiles that fit the Nintendo
#  64's texture memory, and writes them all into one file, mega.mtx, which
#  the cartridge carries. The program that shows it is built on
#  LibPureMetal64 with PureMetal Forge.
#
#  THE CREDIT.
#  The idea shown here - mega textures on the Nintendo 64: a picture far
#  larger than the 4 KB texture memory, kept as mipmap levels cut into
#  pieces that fit it and loaded as the view needs them - was demonstrated
#  on real hardware by James Lambert in "megatextures", his entry for the
#  2023 N64brew game jam (video: "How I implemented MegaTextures on real
#  Nintendo 64 hardware"). This program is an independent implementation in
#  PureMetal, made from the public description of the idea. It contains none
#  of his code, tools or art.
#
#  HOW TO RUN IT
#    python -I mt_gen.py --out <dir>       draw everything, write <dir>/mega.mtx
#    python -I mt_gen.py --verify <pack>   read a pack back and check it; the
#                                          exit code is 0 only on PASS
#    python -I mt_gen.py --sheets <dir>    review pictures (PNG), decoded from
#                                          <dir>/mega.mtx (or from --pack <pack>)
#    python -I mt_gen.py --draw <n> --out <dir>
#                                          draw surface n alone, no pack: for
#                                          work on one picture
#  Lato-Regular.ttf (SIL Open Font License, OFL.txt) must lie beside this file.
#
#  THE PACK, big-endian throughout
#    +0   "PMMT"
#    +4   version, 1
#    +8   bytes a tile, 2048
#    +12  a tile's side in texels, 32
#    +16  surfaces, S
#    +20  tiles in the file
#    +24  the file's bytes
#    +28  the checksum: the sum of all tile bytes as 32-bit words, modulo 2^32
#    +32  S records of 64 bytes, one a surface:
#           +0   W0, tiles across at level 0      +4   H0, tiles down
#           +8   levels                           +12  room units a level-0 tile
#           +16  eight offsets, from the file's start to the first tile of
#                levels 0 to 7 (0: there is no such level)
#           +48  zero, to +63
#    Tiles start at the next multiple of 2,048 and follow without a gap:
#    surface by surface, level by level, row by row. A tile is 32 rows of 32
#    texels of 16 bits: red in bits 15-11, green 10-6, blue 5-1, bit 0 = 1.
#    Neighbours share their edge: a tile's column 31 is the next one's column
#    0, rows likewise, so a level of n tiles is 31 n + 1 texels across. Texel
#    k of level L + 1 lies on texel 2 k of level L.
#
#  WHY THE OUTPUT IS THE SAME EVERY TIME. The tool reads no clock, no
#  environment and no system random numbers; it never walks a set or anything
#  else without a fixed order; all scatter comes from the small integer
#  generator below (class Rng, and hash2 for the land), seeded with constants;
#  the levels are made in 64-bit floating point where every step is exact; and
#  the dither depends on nothing but a texel's place in its own level. Letters
#  are drawn by the FreeType inside Pillow, so "the same" holds for the same
#  versions of Pillow and numpy; another version may shape an edge differently.
#
#  COLOURS are written as the console has them, 0 to 31 a channel, and the
#  drawing holds 8 times that (0 to 248). A flat area is therefore exact and
#  never dithered; only what lies between two steps is.
# ======================================================================
import argparse
import math
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_FILE = os.path.join(HERE, "Lato-Regular.ttf")
TITLE = "PureMetal tech demo: LoD and mega textures"
FONT_LINE = "Font: Lato, SIL Open Font License 1.1"
CREDIT = ('The idea shown here - mega textures on the Nintendo 64: a picture far '
          'larger than the 4 KB texture memory, kept as mipmap levels cut into '
          'pieces that fit it and loaded as the view needs them - was demonstrated '
          'on real hardware by James Lambert in "megatextures", his entry for the '
          '2023 N64brew game jam (video: "How I implemented MegaTextures on real '
          'Nintendo 64 hardware"). This program is an independent implementation in '
          'PureMetal, made from the public description of the idea. It contains '
          'none of his code, tools or art.')

TILE = 32                    # texels along a tile's side
STEP = TILE - 1              # texels from one tile to the next
TILE_BYTES = TILE * TILE * 2
TMEM_BYTES = 4096
# name, tiles across, tiles down, room units a level-0 tile
SURFACES = [("floor", 64, 64, 1), ("ceiling", 32, 32, 2), ("north wall", 64, 16, 1),
            ("east wall", 64, 16, 1), ("south wall", 64, 16, 1), ("west wall", 64, 16, 1)]


# ----------------------------------------------------------------------
#  The plan of the pack: every number in it, worked out from SURFACES. The
#  writer, the checker and the texts on the walls all use this one plan.
# ----------------------------------------------------------------------
class Plan:
    def __init__(self):
        first = (32 + 64 * len(SURFACES) + TILE_BYTES - 1) // TILE_BYTES * TILE_BYTES
        self.first = first
        self.surf = []
        at = first
        for name, w, h, units in SURFACES:
            levels, offs = [], []
            while w >= 1 and h >= 1:
                levels.append((w, h))
                offs.append(at)
                at += w * h * TILE_BYTES
                w, h = w // 2, h // 2
            self.surf.append(dict(name=name, levels=levels, offs=offs, units=units,
                                  tiles=sum(a * b for a, b in levels)))
        self.bytes = at
        self.tiles = (at - first) // TILE_BYTES
        self.tile_bytes = self.tiles * TILE_BYTES
        self.mb = "%.1f" % (self.tile_bytes / 1e6)
        self.finest = sum(s["levels"][0][0] * s["levels"][0][1] for s in self.surf)
        self.max_levels = max(len(s["levels"]) for s in self.surf)


PLAN = Plan()


def size_of(n):
    return SURFACES[n][1] * STEP + 1, SURFACES[n][2] * STEP + 1


# ----------------------------------------------------------------------
#  Numbers that look random and are not
# ----------------------------------------------------------------------
class Rng:
    """A 32-bit xorshift generator: whole-number arithmetic only."""
    def __init__(self, seed):
        self.s = (seed * 2654435761 + 1) & 0xFFFFFFFF or 1

    def next(self):
        s = self.s
        s ^= (s << 13) & 0xFFFFFFFF
        s ^= s >> 17
        s ^= (s << 5) & 0xFFFFFFFF
        self.s = s
        return s

    def int(self, lo, hi):               # lo to hi, both included
        return lo + (self.next() >> 4) % (hi - lo + 1)

    def unit(self):                      # 0 up to, not including, 1
        return (self.next() >> 4) / 268435456.0


def hash2(ix, iy, seed):
    """One number, 0 to 1, for every whole-number point of a grid."""
    m = 0xFFFFFFFF
    h = (ix.astype(np.uint64) * 374761393 + iy.astype(np.uint64) * 668265263
         + np.uint64(seed * 1442695041 & m)) & m
    h = ((h ^ (h >> np.uint64(13))) * 1274126177) & m
    h = ((h ^ (h >> np.uint64(16))) * 2246822519) & m
    return (h ^ (h >> np.uint64(15))).astype(np.float64) / 4294967296.0


def noise(x, y, seed):
    """Smooth noise, -1 to 1, one bump a unit."""
    fx, fy = np.floor(x), np.floor(y)
    ix, iy = fx.astype(np.int64) + 4096, fy.astype(np.int64) + 4096
    u, v = x - fx, y - fy
    u, v = u * u * u * (u * (u * 6 - 15) + 10), v * v * v * (v * (v * 6 - 15) + 10)
    a, b = hash2(ix, iy, seed), hash2(ix + 1, iy, seed)
    c, d = hash2(ix, iy + 1, seed), hash2(ix + 1, iy + 1, seed)
    return ((a + (b - a) * u) * (1 - v) + (c + (d - c) * u) * v) * 2 - 1


def fbm(x, y, seed, octaves):
    total, amp = 0.0, 1.0
    for o in range(octaves):
        total = total + amp * noise(x, y, seed + o)
        x, y, amp = x * 2, y * 2, amp * 0.5
    return total


# ----------------------------------------------------------------------
#  Drawing
# ----------------------------------------------------------------------
def rgb(r, g, b):
    """A colour in the console's own steps, 0 to 31 a channel."""
    return (r * 8, g * 8, b * 8)


WHITE, BLACK = rgb(31, 31, 31), rgb(0, 0, 0)
_fonts = {}


def font(size):
    if size not in _fonts:
        _fonts[size] = ImageFont.truetype(FONT_FILE, size, layout_engine=ImageFont.Layout.BASIC)
    return _fonts[size]


# Small letters are set at their own size on the texel grid (the font's own
# hints pull the stems onto texels) and then darkened: tried beside letters
# drawn 8 times larger and filtered, these were the crisper of the two.
BOOST = [min(255, int((i / 255.0) ** 0.6 * 255 + 0.5)) for i in range(256)]
SS = 4                       # shapes are drawn 4 times larger and filtered


class Sheet:
    """One surface at its finest level. Texel centres are whole numbers."""
    def __init__(self, w, h, colour):
        self.w, self.h = w, h
        self.im = Image.new("RGB", (w, h), colour)
        self.d = ImageDraw.Draw(self.im)     # for work on the texel grid itself

    def picture(self, arr, x=0, y=0):
        """Put a height x width x 3 array of 0 ... 248 numbers on the sheet."""
        self.im.paste(Image.fromarray(np.clip(np.floor(arr + 0.5), 0, 248).astype(np.uint8)), (x, y))

    # --- crisp, on the grid
    def rect(self, x0, y0, x1, y1, fill=None, line=None, width=1):
        self.d.rectangle((x0, y0, x1, y1), fill=fill, outline=line, width=width)

    def hline(self, x0, x1, y, c):
        self.d.line((x0, y, x1, y), fill=c)

    def vline(self, x, y0, y1, c):
        self.d.line((x, y0, x, y1), fill=c)

    def dot(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.im.putpixel((x, y), c)

    # --- smooth, drawn larger and filtered down
    def smooth(self, box, colour, fn):
        x0, y0 = max(0, int(math.floor(box[0])) - 1), max(0, int(math.floor(box[1])) - 1)
        x1, y1 = min(self.w, int(math.ceil(box[2])) + 2), min(self.h, int(math.ceil(box[3])) + 2)
        if x1 <= x0 or y1 <= y0:
            return
        m = Image.new("L", ((x1 - x0) * SS, (y1 - y0) * SS), 0)
        def p(pts):
            return [((x - x0 + 0.5) * SS - 0.5, (y - y0 + 0.5) * SS - 0.5) for x, y in pts]
        fn(ImageDraw.Draw(m), p)
        self.im.paste(colour, (x0, y0), m.reduce(SS))

    def poly(self, pts, colour):
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        self.smooth((min(xs), min(ys), max(xs), max(ys)), colour,
                    lambda d, p: d.polygon(p(pts), fill=255))

    def line(self, pts, colour, width=1.0):
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        w = max(1, int(round(width * SS)))
        self.smooth((min(xs) - width, min(ys) - width, max(xs) + width, max(ys) + width), colour,
                    lambda d, p: d.line(p(pts), fill=255, width=w, joint="curve"))

    def disc(self, x, y, r, colour):
        self.smooth((x - r, y - r, x + r, y + r), colour,
                    lambda d, p: d.ellipse(p([(x - r, y - r), (x + r, y + r)]), fill=255))

    def ring(self, x, y, r, colour, width=1.0):
        o, w = r + width / 2.0, max(1, int(round(width * SS)))
        self.smooth((x - o, y - o, x + o, y + o), colour,
                    lambda d, p: d.ellipse(p([(x - o, y - o), (x + o, y + o)]), outline=255, width=w))

    def arrow(self, x0, y0, x1, y1, colour, width=1.5, head=7):
        a = math.atan2(y1 - y0, x1 - x0)
        self.line([(x0, y0), (x1 - math.cos(a) * head * .7, y1 - math.sin(a) * head * .7)], colour, width)
        self.poly([(x1, y1)] + [(x1 - head * math.cos(a + s), y1 - head * math.sin(a + s))
                                for s in (0.42, -0.42)], colour)

    # --- letters; y is the line they stand on
    @staticmethod
    def width(s, size, track=0):
        if not track:
            return int(round(font(size).getlength(s)))
        return sum(int(round(font(size).getlength(c))) + track for c in s) - track

    def mask(self, s, size, track=0, bold=0):
        w, pad = self.width(s, size, track), size // 3 + 2 + bold
        m = Image.new("L", (w + 2 * pad, size + size // 2 + 2 * pad), 0)
        d, base = ImageDraw.Draw(m), pad + size
        if track:
            x = pad
            for c in s:
                d.text((x, base), c, fill=255, font=font(size), anchor="ls", stroke_width=bold)
                x += int(round(font(size).getlength(c))) + track
        else:
            d.text((pad, base), s, fill=255, font=font(size), anchor="ls", stroke_width=bold)
        return (m.point(BOOST) if size <= 16 else m), pad, base, w

    def text(self, x, y, s, size, colour, anchor="l", track=0, bold=0, halo=None):
        m, pad, base, w = self.mask(s, size, track, bold)
        x = int(round(x - {"l": 0, "m": w / 2.0, "r": w}[anchor]))
        at = (x - pad, int(round(y)) - base)
        if halo:
            self.im.paste(halo, at, m.filter(ImageFilter.MaxFilter(3)))
        self.im.paste(colour, at, m)
        return w

    def turned(self, cx, cy, s, size, colour, degrees, track=0, bold=0):
        """Text turned about its middle, counter-clockwise."""
        m, pad, base, w = self.mask(s, size * SS, track * SS, bold)
        half = int(math.hypot(m.width, m.height) / 2 / SS) + 2
        big = Image.new("L", (2 * half * SS, 2 * half * SS), 0)
        big.paste(m, (half * SS - pad - w // 2, half * SS - base + int(size * SS * 0.36)))
        big = big.rotate(degrees, Image.Resampling.BICUBIC).reduce(SS)
        if size <= 16:
            big = big.point(BOOST)
        self.im.paste(colour, (int(round(cx)) - half, int(round(cy)) - half), big)

    def wrap(self, s, size, width, track=0):
        lines, cur = [], ""
        for word in s.split(" "):
            t = cur + " " + word if cur else word
            if cur and self.width(t, size, track) > width:
                lines.append(cur)
                cur = word
            else:
                cur = t
        return lines + [cur]

    def para(self, x, y, width, s, size, colour, lead, track=0, bold=0):
        """A paragraph; y is its first line's base line. Gives the next free one."""
        for t in self.wrap(s, size, width, track):
            self.text(x, y, t, size, colour, track=track, bold=bold)
            y += lead
        return y


def commas(n):
    return "{:,}".format(n)


# ----------------------------------------------------------------------
#  Surface 0, the floor: a chart of an invented archipelago
# ----------------------------------------------------------------------
# x, y, reach across, reach down, height in metres, name, name size, name's place
ISLES = [(690, 760, 330, 250, 940, "QUENDERLO", 64, (690, 800)),
         (1350, 520, 270, 230, 760, "OMBRISK", 54, (1355, 560)),
         (1420, 1210, 300, 260, 860, "VANTORRAY", 56, (1425, 1240)),
         (560, 1420, 230, 200, 620, "DULVESSOR", 40, (560, 1440)),
         (300, 330, 140, 150, 420, "HASKAVEL", 28, (300, 345)),
         (1010, 1150, 110, 100, 330, "PELLAMOTH", 20, (1010, 1160)),
         (940, 300, 130, 90, 360, "NUTHRIN", 24, (940, 310)),
         (1730, 800, 110, 170, 410, "ZIMMOREE", 22, (1730, 810)),
         (1000, 1640, 180, 110, 450, "OSTRIMOND", 30, (1000, 1650)),
         (230, 1080, 90, 120, 300, "TRISSOCK", 18, (230, 1090)),
         (1700, 1640, 90, 80, 280, "ESKWOLT", 18, (1700, 1650)),
         (1080, 830, 60, 50, 190, "LITTLE OM", 11, (1080, 836)),
         (820, 1210, 46, 40, 150, "GROVANNA", 9, (820, 1214)),
         (1240, 1560, 50, 42, 170, "CORRIBLOT", 9, (1240, 1564)),
         (470, 1100, 48, 60, 180, "UMBELTIN", 9, (470, 1104)),
         (1660, 1080, 40, 36, 140, "YARROOP", 9, (1660, 1084)),
         (1590, 260, 60, 44, 200, "FFOLLET", 10, (1590, 264))]
STEMS = ["Quar", "Vell", "Ombr", "Tusk", "Drenn", "Fipp", "Yorr", "Lask", "Murr", "Pell", "Grosk",
         "Ninn", "Sarv", "Bex", "Hurl", "Kettr", "Wimm", "Zorr", "Ull", "Jask", "Thrip", "Oskel",
         "Vorn", "Plin", "Skerr", "Dazz", "Eff", "Quib", "Runk", "Ivv"]
ENDS = ["ock", "away", "ettle", "umble", "olm", "arrin", "oot", "isk", "avel", "undle", "imony", "ogue"]
FLOOR_EDGE = 62                          # the chart's frame: two tile steps wide


def land_height(w, h):
    """The land in metres for every texel; below 0 is sea."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    wx = x + 78 * fbm(x / 170, y / 170, 11, 5)          # bend the outlines
    wy = y + 78 * fbm(x / 170, y / 170, 21, 5)
    land = np.full((h, w), -1.0)
    for cx, cy, rx, ry, top, *_ in ISLES:
        q = ((wx - cx) / rx) ** 2 + ((wy - cy) / ry) ** 2
        s = np.maximum(0, 1 - q / 1.55)
        land = np.maximum(land, s * s * (top / 760.0 + 0.55) * 1.25 - 0.30)
    rough = fbm(x / 120, y / 120, 31, 6)
    land = land + rough * 0.20 * np.clip(land + 0.45, 0, 1)
    ridges = 1 - np.abs(fbm(x / 90, y / 90, 41, 4))
    high = np.where(land > 0, land * 520 + np.minimum(land, .5) * ridges * 330,
                    land * 420 + 45 * np.clip(-land * 5, 0, 1) * fbm(x / 210, y / 210, 51, 5))
    return high


def blocked(busy, box, pad=2):
    x0, y0, x1, y1 = (int(v) for v in box)
    if x0 < FLOOR_EDGE + 3 or y0 < FLOOR_EDGE + 3 or x1 > busy.shape[1] - FLOOR_EDGE - 4 \
            or y1 > busy.shape[0] - FLOOR_EDGE - 4:
        return True
    return bool(busy[y0 - pad:y1 + pad + 1, x0 - pad:x1 + pad + 1].any())


def take(busy, box):
    x0, y0, x1, y1 = (int(v) for v in box)
    busy[max(0, y0):y1 + 1, max(0, x0):x1 + 1] = True


def try_label(s, busy, x, y, t, size, colour, halo, track=0, pad=2):
    """Letters centred on x, standing on y - only if the place is free."""
    w = s.width(t, size, track)
    box = (x - w // 2 - 1, y - size, x + w // 2 + 1, y + size // 4)
    if blocked(busy, box, pad):
        return False
    s.text(x, y, t, size, colour, "m", track, halo=halo)
    take(busy, box)
    return True


def draw_floor():
    w, h = size_of(0)
    high = land_height(w, h)
    dy, dx = np.gradient(high)
    light = np.clip(1 + (-dx - dy) * 0.030, 0.62, 1.16)[..., None]
    pic = np.zeros((h, w, 3))
    # flat tints by height and by depth
    tints = [(-9999, (13, 20, 27)), (-95, (15, 22, 28)), (-62, (18, 25, 29)), (-34, (21, 27, 30)),
             (-14, (25, 30, 31)), (0, (30, 29, 22)), (12, (23, 28, 17)), (90, (26, 29, 18)),
             (190, (29, 29, 19)), (310, (30, 26, 16)), (450, (28, 22, 13)), (610, (25, 18, 12)),
             (800, (30, 30, 30))]
    for lo, c in tints:
        pic[high >= lo] = rgb(*c)
    pic = np.where((high >= 0)[..., None], pic * light, pic)

    def edges(level):                    # texels where a height line runs
        a = high >= level
        e = np.zeros_like(a)
        e[:-1] |= a[:-1] != a[1:]
        e[:, :-1] |= a[:, :-1] != a[:, 1:]
        return e
    ink, brown = rgb(3, 5, 11), rgb(17, 10, 4)
    for lv in range(25, 1200, 25):
        e = edges(lv)
        if not e.any():
            break
        pic[e] = brown if lv % 100 == 0 else pic[e] * 0.74 + np.array(brown) * 0.14
        if lv % 100 == 0:                # every fourth line is two texels wide
            e2 = np.roll(e, 1, 1)
            pic[e2] = pic[e2] * 0.45 + np.array(brown) * 0.55
    for lv in (-14, -34, -62, -95):
        pic[edges(lv)] = rgb(9, 17, 26)
    coast = edges(0)
    for sh in ((0, 0), (1, 0), (0, 1)):
        pic[np.roll(coast, sh, (0, 1))] = ink
    s = Sheet(w, h, WHITE)
    s.picture(pic)
    busy = np.zeros((h, w), bool)
    rng = Rng(64)

    # the grid: a line every four tile steps, a small cross every step
    grid = rgb(8, 13, 22)
    for k in range(FLOOR_EDGE, w - FLOOR_EDGE + 1, STEP * 4):
        s.vline(k, FLOOR_EDGE, h - FLOOR_EDGE, grid)
        s.hline(FLOOR_EDGE, w - FLOOR_EDGE, k, grid)
    for j in range(FLOOR_EDGE, h - FLOOR_EDGE, STEP):
        for i in range(FLOOR_EDGE, w - FLOOR_EDGE, STEP):
            s.hline(i - 2, i + 2, j, grid)
            s.vline(i, j - 2, j + 2, grid)

    # rivers run down the steepest way until they reach the sea
    river = rgb(6, 14, 27)
    for _ in range(900):
        x, y = rng.int(100, w - 100), rng.int(100, h - 100)
        if not 260 < high[y, x] < 600:
            continue
        path, seen = [(x, y)], {(x, y)}
        while high[y, x] > 0 and len(path) < 900:
            best = None
            for r in (1, 2, 4, 7):       # look further when the near ground is a hollow
                for ddx, ddy in ((r, 0), (-r, 0), (0, r), (0, -r), (r, r), (-r, r), (r, -r), (-r, -r)):
                    v = high[y + ddy, x + ddx]
                    if v < high[y, x] and (x + ddx, y + ddy) not in seen and (best is None or v < best[0]):
                        best = (v, x + ddx, y + ddy)
                if best:
                    break
            if not best:
                break
            x, y = best[1], best[2]
            seen.add((x, y))
            path.append((x, y))
        if high[y, x] <= 0 and len(path) > 40:
            s.d.line(path, fill=river)
            s.d.line([(a + 1, b) for a, b in path[len(path) // 2:]], fill=river)

    draw_cartouche(s, busy)
    draw_compass(s, busy, 1430, 1742, 128)

    # the big names first, then everything smaller finds a place around them
    sea = rgb(5, 12, 22)
    for x, y, t, size, a, tr in ((692, 246, "ORRIVANE SOUND", 30, 0, 6), (1040, 1000, "THE QUIBBLE", 24, 0, 8),
                                 (250, 760, "THE LONG FATHOMS", 32, 80, 6), (985, 1372, "SEA OF", 30, 0, 8), (985, 1410, "UNDERLAY", 30, 0, 8),
                                 (1032, 1850, "BIGHT OF ELSEWHERE", 30, 0, 8),
                                 (1680, 420, "NORRIK DEEP", 30, -48, 6)):
        s.turned(x, y, t, size, sea, a, tr)
        half = s.width(t, size, tr) / 2.0
        for k in range(-40, 41):
            bx = x + math.cos(math.radians(a)) * half * k / 40
            by = y - math.sin(math.radians(a)) * half * k / 40
            take(busy, (bx - size * .6, by - size * .6, bx + size * .6, by + size * .6))
    for cx, cy, rx, ry, top, name, size, (nx, ny) in ISLES:
        tr = size // 4 if size > 11 else 1
        s.text(nx, ny, name, size, rgb(4, 3, 3), "m", tr, bold=1 if size > 30 else 0, halo=rgb(31, 31, 25))
        t = s.width(name, size, tr)
        take(busy, (nx - t // 2 - 3, ny - size, nx + t // 2 + 3, ny + 5))

    names = [a + b for b in ENDS for a in STEMS]         # shuffled by the fixed generator
    for k in range(len(names) - 1, 0, -1):
        j = rng.int(0, k)
        names[k], names[j] = names[j], names[k]
    pale, red = rgb(31, 31, 26), rgb(25, 3, 3)

    # summits: the highest point within 34 texels
    for _ in range(9000):
        x, y = rng.int(110, w - 110), rng.int(110, h - 110)
        if high[y, x] < 190:
            continue
        patch = high[y - 34:y + 35, x - 34:x + 35]
        j, i = divmod(int(patch.argmax()), 69)
        if j in (0, 68) or i in (0, 68):
            continue
        x, y = x + i - 34, y + j - 34
        if blocked(busy, (x - 5, y - 5, x + 5, y + 4)):
            continue
        s.poly([(x - 4, y + 3), (x + 4, y + 3), (x, y - 5)], rgb(3, 2, 2))
        take(busy, (x - 5, y - 5, x + 5, y + 4))
        try_label(s, busy, x, y - 8, "%d" % high[y, x], 9, rgb(3, 2, 2), pale, pad=0)
        if names and try_label(s, busy, x, y + 14, "Mt " + names[-1], 10, rgb(3, 2, 2), pale, pad=0):
            names.pop()

    # harbours on the coast, ferries between them
    ports = []
    cy_, cx_ = np.nonzero(coast)
    for n in range(2600):
        k = rng.int(0, len(cx_) - 1)
        x, y = int(cx_[k]), int(cy_[k])
        big = len(ports) < 26
        far = 105 if big else 46
        if any((x - a) ** 2 + (y - b) ** 2 < far * far for a, b, _ in ports) or not names:
            continue
        if blocked(busy, (x - 5, y - 5, x + 5, y + 5)):
            continue
        size = 13 if big else (9 if n % 2 else 8)
        t = names[-1] + (" Quay" if n % 5 == 0 else "")
        tr = 1 if size < 10 else 0
        half = s.width(t, size, tr) // 2
        for ox, oy in ((half + 9, 4), (-half - 9, 4), (0, -9), (0, 9 + size)):
            if try_label(s, busy, x + ox, y + oy, t, size, BLACK, pale, tr):
                r = 3.6 if big else 2.2
                s.disc(x, y, r + 1.2, BLACK)
                s.disc(x, y, r, red if big else WHITE)
                take(busy, (x - 5, y - 5, x + 5, y + 5))
                ports.append((x, y, big))
                names.pop()
                break
        for q in range(26 if big else 9):       # its houses, on dry ground only
            a, b = x + rng.int(-17, 17), y + rng.int(-14, 14)
            if high[b, a] > 4 and not busy[b - 2:b + 5, a - 2:a + 6].any():
                s.rect(a, b, a + rng.int(1, 3), b + rng.int(1, 2), fill=rgb(8, 5, 5))
    mains = [p for p in ports if p[2]]
    for i, (x, y, _) in enumerate(mains):
        near = sorted(((x - a) ** 2 + (y - b) ** 2, a, b) for a, b, _ in mains[i + 1:])
        for d2, a, b in near:
            n = max(1, int(math.sqrt(d2)))
            pts = [(x + (a - x) * k / n, y + (b - y) * k / n) for k in range(8, n - 7)]
            if len(pts) < 40 or any(high[int(q), int(p)] > -1 for p, q in pts):
                continue
            for k in range(0, len(pts) - 5, 9):
                p, q = pts[k], pts[k + 5]
                if not busy[int(p[1]), int(p[0])]:
                    s.line([p, q], red, 1.0)
            p, q = pts[len(pts) // 2]
            try_label(s, busy, int(p), int(q) + 3, "ferry %d min" % (n // 6), 8, red, rgb(24, 29, 31))
            break

    # woods and marsh on land, soundings in the sea
    for y in range(80, h - 80, 11):
        for x in range(80, w - 80, 11):
            a, b = x + rng.int(-3, 3), y + rng.int(-3, 3)
            v, pick = high[b, a], rng.unit()
            if not 14 < v < 330 or busy[b - 4:b + 5, a - 4:a + 5].any() or coast[b - 4:b + 5, a - 4:a + 5].any():
                continue
            wood = noise(np.array([a / 70.0]), np.array([b / 70.0]), 77)[0]
            if wood > 0.12 and pick < 0.85:
                g = rgb(6, 15, 6)
                s.vline(a, b, b + 2, rgb(9, 6, 3))
                s.rect(a - 1, b - 3, a + 1, b, fill=g)
                s.dot(a, b - 4, g)
                s.dot(a - 2, b - 1, g)
                s.dot(a + 2, b - 1, g)
            elif v < 60 and wood < -0.25 and pick < 0.6:
                s.hline(a - 3, a + 3, b, river)
                for k in (-2, 0, 2):
                    s.vline(a + k, b - 2, b - 1, rgb(6, 14, 8))
    for k in range(FLOOR_EDGE, w - FLOOR_EDGE + 1, STEP * 4):     # numbers keep off the grid
        busy[k], busy[:, k] = True, True
    for j in range(FLOOR_EDGE, h - FLOOR_EDGE, STEP):
        for i in range(FLOOR_EDGE, w - FLOOR_EDGE, STEP):
            busy[j - 2:j + 3, i], busy[j, i - 2:i + 3] = True, True
    for y in range(84, h - 80, 27):
        for x in range(84, w - 80, 34):
            a, b = x + rng.int(-7, 7), y + rng.int(-6, 6)
            v = -high[b, a]
            if v > 3:
                try_label(s, busy, a, b, "%d" % v, 8, rgb(3, 7, 16), None, 0, 1)
    for y in range(120, h - 120, 97):    # names of the lesser waters, in the free places
        for x in range(150, w - 150, 131):
            a, b = x + rng.int(-40, 40), y + rng.int(-30, 30)
            if -high[b, a] > 8 and names:
                if try_label(s, busy, a, b, names[-1] + (" Bank", " Shoal", " Deep", " Gut")[rng.int(0, 3)],
                             10, rgb(4, 10, 20), None, 1, 2):
                    names.pop()

    # the frame: one black or white bar a tile step, a tick every four texels
    e = FLOOR_EDGE
    for box in ((0, 0, w - 1, e - 1), (0, h - e, w - 1, h - 1), (0, 0, e - 1, h - 1), (w - e, 0, w - 1, h - 1)):
        s.rect(*box, fill=rgb(30, 29, 25))
    s.rect(3, 3, w - 4, h - 4, line=ink, width=2)
    s.rect(e - 1, e - 1, w - e, h - e, line=ink, width=1)
    s.rect(e - 14, e - 14, w - e + 13, h - e + 13, line=ink, width=1)
    for k in range(0, (w - 2 * e) // STEP + 1):
        a = e + k * STEP
        if k % 2 == 0 and a + STEP <= w - e:
            for x0, y0, x1, y1 in ((a, e - 8, a + STEP, e - 2), (a, h - e + 1, a + STEP, h - e + 7),
                                   (e - 8, a, e - 2, a + STEP), (w - e + 1, a, w - e + 7, a + STEP)):
                s.rect(x0, y0, x1, y1, fill=ink)
        if a <= w - e:
            t = "%d" % (k + 2)
            for q in (25, h - 25 + 7):
                s.text(a, q + 8, t, 9, ink, "m")
            for q in (26, w - 27):
                s.text(q, a + 3, t, 9, ink, "m")
        if k % 4 == 0:
            for q in (22, h - 14):
                s.text(a, q, chr(65 + k // 4), 16, red, "m")
            for q in (12, w - 14):
                s.text(q, a + 6, "%d" % (k // 4 + 1), 16, red, "m")
    for a in range(e, w - e + 1, 4):
        for q in (e - 13, h - e + 9):
            s.vline(a, q, q + 3, ink)
        for q in (e - 13, w - e + 9):
            s.hline(q, q + 3, a, ink)
    return s


def draw_cartouche(s, busy):
    """Title, key, scale and notes, in the chart's south-west corner."""
    x0, y0, x1, y1 = 82, 1590, 780, 1902
    ink, red = rgb(3, 5, 11), rgb(25, 3, 3)
    s.rect(x0, y0, x1, y1, fill=rgb(31, 30, 25))
    s.rect(x0 + 3, y0 + 3, x1 - 3, y1 - 3, line=ink, width=2)
    s.rect(x0 + 7, y0 + 7, x1 - 7, y1 - 7, line=ink)
    take(busy, (x0 - 4, y0 - 4, x1 + 4, y1 + 4))
    mid = (x0 + x1) // 2
    s.text(mid, y0 + 60, "THE ORRIVANE ISLES", 58, ink, "m", 2, bold=1)
    s.text(mid, y0 + 84, "an invented archipelago, drawn by rules: every height, name and sounding is made up",
           15, ink, "m")
    s.hline(x0 + 20, x1 - 20, y0 + 94, ink)
    x, y = x0 + 24, y0 + 116
    s.text(x, y, "KEY", 16, red, track=2)
    rows = ["harbour with a ferry", "village and houses", "summit, height in metres", "wood",
            "marsh", "ferry, minutes at sea", "height lines, 25 m; dark, 100 m"]
    for k, t in enumerate(rows):
        b = y + 20 + k * 21
        s.text(x + 44, b + 4, t, 13, ink)
        if k == 0:
            s.disc(x + 16, b, 4.8, BLACK)
            s.disc(x + 16, b, 3.6, red)
        elif k == 1:
            s.disc(x + 10, b, 3.4, BLACK)
            s.disc(x + 10, b, 2.2, WHITE)
            for a in (18, 23, 29):
                s.rect(x + a, b - 2, x + a + 3, b, fill=rgb(8, 5, 5))
        elif k == 2:
            s.poly([(x + 12, b + 3), (x + 20, b + 3), (x + 16, b - 5)], ink)
        elif k == 3:
            for a in (8, 16, 24):
                s.rect(x + a - 1, b - 3, x + a + 1, b, fill=rgb(6, 15, 6))
                s.vline(x + a, b - 4, b + 2, rgb(6, 12, 5))
        elif k == 4:
            s.hline(x + 8, x + 24, b, rgb(6, 14, 27))
            for a in range(10, 24, 3):
                s.vline(x + a, b - 3, b - 1, rgb(6, 14, 8))
        elif k == 5:
            for a in (4, 13, 22):
                s.line([(x + a, b), (x + a + 5, b)], red)
        else:
            for a in range(4):
                s.hline(x + 4, x + 30, b - 6 + a * 4, rgb(17, 10, 4) if a == 1 else rgb(23, 19, 12))
    # the depth and height tints
    x = x0 + 268
    s.text(x, y, "TINTS, metres", 16, red, track=1)
    for k, (c, t) in enumerate((((30, 30, 30), "over 800"), ((25, 18, 12), "610"), ((28, 22, 13), "450"),
                                ((30, 26, 16), "310"), ((29, 29, 19), "190"), ((26, 29, 18), "90"),
                                ((23, 28, 17), "12"), ((30, 29, 22), "shore"), ((25, 30, 31), "- 14"),
                                ((21, 27, 30), "- 34"), ((18, 25, 29), "- 62"), ((15, 22, 28), "- 95"),
                                ((13, 20, 27), "deeper"))):
        b = y + 8 + k * 13
        s.rect(x, b, x + 40, b + 13, fill=rgb(*c), line=ink)
        s.text(x + 47, b + 11, t, 11, ink)
    # notes in small print
    x, wide = x0 + 400, 276
    s.text(x, y, "NOTES", 16, red, track=2)
    q = s.para(x, y + 17, wide, "This floor is %s x %s texels at its finest level and is kept as %d levels, %s tiles "
               "in all. Your eye is given only the tiles it can use: walk, and the small print comes to you."
               % (commas(s.w), commas(s.h), len(PLAN.surf[0]["levels"]), commas(PLAN.surf[0]["tiles"])), 12, ink, 15)
    q = s.para(x, q + 4, wide, "The grid line is every four tiles, the small cross every tile, the frame's black and "
               "white bars one tile each and its ticks four texels apart. Depths are in metres below the lowest tide "
               "nobody ever measured.", 10, ink, 12)
    s.para(x, q + 3, wide, "Not for navigation. The ferries are punctual because they do not exist. The smallest "
           "letters on this chart are the depths, the notes here and the village names.", 8, ink, 11, 1)
    # the scale: one texel is about 8 mm of hall, and 10 m of chart
    x, y = x0 + 24, y1 - 22
    for k in range(10):
        s.rect(x + k * 20, y - 7, x + k * 20 + 20, y - 2, fill=ink if k % 2 == 0 else WHITE, line=ink)
        if k % 2 == 0:
            s.text(x + k * 20, y - 10, "%d" % (k * 200), 8, ink, "m")
    s.text(x + 200, y - 10, "2000 m", 8, ink, "m")
    for k in range(0, 201, 5):
        s.vline(x + k, y - 1, y + (3 if k % 20 == 0 else 1), ink)
    s.text(x, y + 13, "1 texel = 10 m", 9, ink)
    s.text(x1 - 24, y1 - 13, TITLE, 11, ink, "r")


def draw_compass(s, busy, cx, cy, r):
    ink, red = rgb(3, 5, 11), rgb(25, 3, 3)
    take(busy, (cx - r - 6, cy - r - 6, cx + r + 6, cy + r + 6))
    s.disc(cx, cy, r, rgb(29, 30, 28))
    for q, wd in ((r, 2), (r - 5, 1), (r - 34, 1), (r - 38, 1), (r - 74, 1)):
        s.ring(cx, cy, q, ink, wd)
    for a in range(0, 360):
        t = math.radians(a)
        q = r - 5 - (12 if a % 10 == 0 else 8 if a % 5 == 0 else 4)
        s.line([(cx + math.sin(t) * (r - 5), cy - math.cos(t) * (r - 5)),
                (cx + math.sin(t) * q, cy - math.cos(t) * q)], ink, 1 if a % 5 == 0 else .5)
        if a % 15 == 0:
            s.turned(cx + math.sin(t) * (r - 25), cy - math.cos(t) * (r - 25), "%d" % a, 9, ink, -a)
    for ring, (long, fat) in ((2, (r - 62, 9)), (1, (r - 48, 13)), (0, (r - 38, 18))):
        for k in range(16 if ring == 2 else 4):
            a = k * 22.5 if ring == 2 else k * 90 + 45 * ring
            t = math.radians(a)
            tip = (cx + math.sin(t) * long, cy - math.cos(t) * long)
            for side, c in ((-1, ink), (1, rgb(31, 31, 28) if ring else red if k == 0 else rgb(27, 24, 14))):
                b = t + side * math.pi / 4
                s.poly([(cx, cy), tip, (cx + math.sin(b) * fat, cy - math.cos(b) * fat)], c)
            s.line([(cx, cy), tip], ink, .6)
    for t, a in (("N", 0), ("E", 90), ("S", 180), ("W", 270)):
        q = math.radians(a)
        s.text(cx + math.sin(q) * (r + 14), cy - math.cos(q) * (r + 14) + 8, t, 22, red if t == "N" else ink, "m", bold=1)


# ----------------------------------------------------------------------
#  Surface 1, the ceiling: coffers under an invented night sky
# ----------------------------------------------------------------------
FIGURES = [  # name and its place, the stars (degrees round, part of the radius), the lines
    ("THE KETTLE", (28, .60), [(8, .82), (20, .70), (34, .74), (40, .88), (24, .93), (52, .80), (58, .69)], "01 12 23 34 40 35 56"),
    ("THE LOOM", (99, .80), [(72, .62), (70, .86), (88, .88), (92, .60), (81, .74)], "01 12 23 30 04 24"),
    ("THE LONG SPOON", (135, .80), [(108, .90), (116, .78), (124, .66), (133, .55), (142, .48), (150, .56), (146, .66)],
     "01 12 23 34 45 56 63"),
    ("THE SNAIL", (181, .62), [(160, .86), (170, .76), (182, .74), (190, .84), (183, .93), (174, .87), (202, .90)], "01 12 23 34 45 36"),
    ("THE STAIR", (237, .56), [(212, .60), (218, .72), (228, .66), (232, .78), (242, .72), (246, .86), (255, .80)], "01 12 23 34 45 56"),
    ("THE TWO KEYS", (262, .70), [(268, .88), (276, .74), (284, .60), (292, .86), (288, .72), (300, .66)], "01 12 34 42 25"),
    ("THE LANTERN", (318, .37), [(316, .90), (314, .72), (326, .62), (337, .74), (333, .91), (326, .50)], "01 12 23 34 40 25"),
    ("THE THIMBLE", (128, .44), [(20, .36), (70, .30), (120, .36), (75, .47)], "01 12 23 30"),
    ("THE FERRY", (297, .20), [(200, .30), (235, .40), (270, .34), (236, .20), (300, .44)], "01 12 23 30 24")]


def star(s, x, y, size, c=WHITE):
    """A star on the texel grid: 0 is one dim texel, 4 a bright one with rays."""
    x, y = int(round(x)), int(round(y))
    if size == 0:
        s.dot(x, y, tuple(int(v * 0.6) // 8 * 8 for v in c))
        return
    s.dot(x, y, c)
    if size >= 2:
        for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            s.dot(x + a, y + b, c if size > 2 else tuple(v // 16 * 8 for v in c))
    if size >= 3:
        s.disc(x, y, size - 1.3, c)
        for a in range(size, size * 2 + 1):
            for p, q in ((a, 0), (-a, 0), (0, a), (0, -a)):
                s.dot(x + p, y + q, tuple(int(v * .55) // 8 * 8 for v in c))


def draw_ceiling():
    w, h = size_of(1)
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    # the sky: dark blue, with a milky band across it, dithered into the console's steps
    band = np.exp(-(((x - y * 0.62 - 190) + 50 * fbm(x / 160, y / 160, 5, 3)) / 120) ** 2)
    cloud = np.clip(band * (0.75 + 0.55 * fbm(x / 60, y / 60, 9, 5)), 0, 1)[..., None]
    deep = np.array(rgb(1, 2, 8)) + (y / h)[..., None] * np.array(rgb(1, 2, 3))
    s = Sheet(w, h, BLACK)
    s.picture(deep * (1 - cloud) + np.array(rgb(11, 11, 19)) * cloud)
    rng = Rng(1985)
    tones = [WHITE, WHITE, rgb(31, 28, 20), rgb(22, 27, 31), rgb(31, 23, 17)]
    for _ in range(15000):
        a, b = rng.int(0, w - 1), rng.int(0, h - 1)
        if rng.unit() > 0.35 + 0.65 * cloud[b, a, 0]:
            continue
        k = rng.int(0, 999)
        star(s, a, b, 0 if k < 640 else 1 if k < 930 else 2 if k < 985 else 3, tones[rng.int(0, 4)])

    # the ribs: 8 x 8 coffers, each four tiles (124 texels) across, in stepped stone
    p, c, edge = 124, 496, 262
    stone, lit, shade = rgb(23, 20, 15), rgb(30, 28, 22), rgb(12, 9, 6)
    dark, gold, ink = rgb(7, 5, 4), rgb(28, 21, 6), rgb(6, 4, 3)
    sky = s.im.copy()
    s.rect(0, 0, w - 1, h - 1, fill=stone)
    for j in range(8):
        for i in range(8):
            x0, y0 = i * p, j * p
            for inset, face in ((9, rgb(20, 17, 12)), (14, rgb(17, 14, 10)), (19, rgb(13, 10, 8))):
                a, b, e, f = x0 + inset, y0 + inset, x0 + p - inset, y0 + p - inset
                s.rect(a, b, e, f, fill=face)
                s.d.line((a, f, a, b, e, b), fill=dark)          # the light falls from the lower right
                s.d.line((a, f, e, f, e, b), fill=lit)
                s.d.line((a + 1, f - 1, a + 1, b + 1, e - 1, b + 1), fill=shade)
            box = (x0 + 24, y0 + 24, x0 + p - 23, y0 + p - 23)
            s.im.paste(sky.crop(box), box[:2])
            s.rect(box[0] - 1, box[1] - 1, box[2], box[3], line=gold)
            for k in range(x0 + 28, x0 + p - 26, 4):             # a bead row on the middle step
                for q in (y0 + 16, y0 + p - 16):
                    s.dot(k, q, gold)
                    s.dot(k + 1, q, lit)
            for k in range(y0 + 28, y0 + p - 26, 4):
                for q in (x0 + 16, x0 + p - 16):
                    s.dot(q, k, gold)
                    s.dot(q, k + 1, lit)
            # the panel's own print: its place, four numbered stars, a line between them
            cx, cy = x0 + 62, y0 + 62
            if math.hypot(cx - c, cy - c) > edge + 40:
                pts = [(x0 + 34 + k * 19 + rng.int(-1, 1), y0 + 42 + rng.int(0, 38)) for k in range(4)]
                s.line(pts, rgb(12, 17, 26), .75)
                for k, (a, b) in enumerate(pts):
                    star(s, a, b, 3 + (k + i + j) % 2, tones[(i + j + k) % 5])
                    s.text(a + 1, b + 14, "%d%s" % (j * 8 + i + 1, "abcd"[k]), 8, rgb(20, 25, 31), "m")
                s.text(cx, y0 + 35, "PANEL " + chr(65 + i) + "%d" % (j + 1), 9, rgb(31, 26, 12), "m", 1)
    for k in range(0, w, p):                                     # a hairline down each rib, a tick every tile
        s.vline(k, 0, h - 1, rgb(16, 13, 9))
        s.hline(0, w - 1, k, rgb(16, 13, 9))
    for j in range(9):
        for i in range(9):
            a, b = i * p, j * p
            s.disc(a, b, 11, dark)
            s.disc(a, b, 10, gold)
            for k in range(8):
                t = k * math.pi / 4
                s.disc(a + math.cos(t) * 6, b + math.sin(t) * 6, 2.3, lit)
            s.disc(a, b, 2.6, rgb(22, 5, 4))
            s.ring(a, b, 10, ink, .6)
            if i < 8 and 0 < j < 8 and math.hypot(a + 62 - c, b - c) > edge:
                s.text(a + 62, b + 3, "4 tiles - 8 units - 124 texels", 8, ink, "m", halo=stone)

    # the dome in the middle: a star chart with a ring of degrees
    s.disc(c, c, edge, dark)
    s.disc(c, c, edge - 2, gold)
    s.disc(c, c, edge - 7, stone)
    s.disc(c, c, edge - 40, gold)
    s.disc(c, c, edge - 43, ink)
    R = edge - 45
    m = Image.new("L", (w * 2, h * 2), 0)
    ImageDraw.Draw(m).ellipse(((c - R) * 2, (c - R) * 2, (c + R) * 2 + 1, (c + R) * 2 + 1), fill=255)
    s.im.paste(sky, (0, 0), m.reduce(2))
    for a in range(0, 360):
        t = math.radians(a)
        q = 13 if a % 10 == 0 else 9 if a % 5 == 0 else 5
        s.line([(c + math.sin(t) * (edge - 8), c - math.cos(t) * (edge - 8)),
                (c + math.sin(t) * (edge - 8 - q), c - math.cos(t) * (edge - 8 - q))], ink, 1 if a % 5 == 0 else .5)
        if a % 10 == 0:
            s.turned(c + math.sin(t) * (edge - 30), c - math.cos(t) * (edge - 30), "%d" % a, 12, ink, -a)
    faint = rgb(7, 11, 19)
    for q in (.25, .5, .75):
        s.ring(c, c, R * q, faint, .8)
        s.text(c + 4, c - R * q - 2, "%d" % (90 - q * 90), 8, rgb(14, 19, 27))
    for a in range(0, 180, 15):
        t = math.radians(a)
        s.line([(c + math.sin(t) * R, c - math.cos(t) * R), (c - math.sin(t) * R, c + math.cos(t) * R)], faint, .6)
    for n, (name, (na, nq), pts, links) in enumerate(FIGURES):
        xy = [(c + math.sin(math.radians(a)) * q * R, c - math.cos(math.radians(a)) * q * R) for a, q in pts]
        for l in links.split():
            s.line([xy[int(l[0])], xy[int(l[1])]], rgb(16, 22, 31), 1)
        for k, (a, b) in enumerate(xy):
            star(s, a, b, 4 if k % 3 else 5, tones[(n + k) % 5])
            s.text(a + 7, b - 4, "%d" % (k + 1), 8, rgb(20, 25, 31))
        mx, my = c + math.sin(math.radians(na)) * nq * R, c - math.cos(math.radians(na)) * nq * R
        s.text(mx, my + 5, name, 13 if n < 7 else 10, rgb(31, 27, 12), "m", 1, halo=rgb(2, 3, 9))
    s.disc(c, c, 5, gold)
    s.ring(c, c, 9, gold, 1)
    return s


# ----------------------------------------------------------------------
#  Surface 2, the north wall: circuit traces and the chips' names
# ----------------------------------------------------------------------
# Plain words only. The places on the wall: column, row, columns wide, rows deep
CHIPS = [("ATmega328P", "8-bit AVR", 0, 0), ("ATmega2560", "8-bit AVR", 1, 0), ("AVR64DD32", "8-bit AVR", 2, 0),
         ("RP2040", "Arm Cortex-M0+", 0, 1), ("RP2350", "Cortex-M33, RISC-V", 1, 1), ("RA4M1", "Arm Cortex-M4", 2, 1),
         ("STM32F411", "Arm Cortex-M4", 0, 2), ("STM32F401", "Arm Cortex-M4", 1, 2), ("ATSAM3X8E", "Arm Cortex-M3", 2, 2),
         ("BCM2711", "Arm Cortex-A72, 64-bit", 3, 2), ("ATmega32U4", "8-bit AVR", 5, 2), ("68HC11", "8-bit", 8, 2),
         ("MC68000", "16/32-bit", 6, 0), ("8086", "16-bit", 7, 0), ("PDP-11", "16-bit", 8, 0),
         ("6502", "8-bit", 6, 1), ("Z80", "8-bit", 7, 1), ("8080", "8-bit", 8, 1),
         ("MC6809", "8-bit", 6, 2), ("8051", "8-bit", 7, 2), ("ATtiny85", "8-bit AVR", 4, 2)]


def package(s, x0, y0, x1, y1, step, pins, first=1):
    """A chip's black body and its pins, each numbered, on all four sides."""
    metal, light = rgb(22, 23, 24), rgb(30, 30, 31)
    n = first
    for k in range(x0 + 8, x1 - 5, step):
        for a, b in ((y0 - 9, y0), (y1, y1 + 9)):
            s.rect(k - 1, a, k + 2, b, fill=metal)
            s.vline(k - 1, a, b, light)
            pins.append((k, a if a < y0 else b, 0, -1 if a < y0 else 1))
    for k in range(y0 + 8, y1 - 5, step):
        for a, b in ((x0 - 9, x0), (x1, x1 + 9)):
            s.rect(a, k - 1, b, k + 2, fill=metal)
            s.hline(a, b, k - 1, light)
            pins.append((a if a < x0 else b, k, -1 if a < x0 else 1, 0))
    s.rect(x0, y0, x1, y1, fill=rgb(3, 3, 4))
    s.d.line((x0, y1, x0, y0, x1, y0), fill=rgb(11, 11, 13))
    s.d.line((x0, y1, x1, y1, x1, y0), fill=BLACK)
    s.rect(x0 + 3, y0 + 3, x1 - 3, y1 - 3, line=rgb(6, 6, 8))
    for k in range(x0 + 8, x1 - 5, step * 2):
        s.text(k + 1, y0 + 12, "%d" % n, 8, rgb(18, 18, 19), "m")
        n += 1
    s.disc(x0 + 10, y1 - 10, 3, rgb(14, 14, 15))


def draw_north():
    w, h = size_of(2)
    board, copper, bright = rgb(1, 8, 6), rgb(4, 15, 9), rgb(8, 21, 12)
    silk, goldc = rgb(28, 30, 27), rgb(29, 23, 9)
    s = Sheet(w, h, board)
    for y in range(0, h, 8):                                     # the ground plane: a fine open mesh
        s.hline(0, w - 1, y, rgb(2, 10, 7))
    for x in range(0, w, 8):
        s.vline(x, 0, h - 1, rgb(2, 10, 7))
    rng = Rng(6502)
    top, cw, ch = 96, 220, 134

    def via(x, y, r=3):
        s.disc(x, y, r, goldc)
        s.disc(x, y, r - 1.7, BLACK)

    def cell(col, row):
        x = 2 + col * cw + cw // 2
        return x, top + row * ch + 62
    place = {}
    for name, kind, col, row in CHIPS:
        place[(col, row)] = (name, kind)
    # bundles of traces between neighbours: parallel, bent at 45 degrees, never crossing
    for (col, row) in sorted(place):
        cx, cy = cell(col, row)
        if (col + 1, row) in place:
            x0, x1 = cx + 78, cx + cw - 78
            shift = (-1) ** (col + row) * 14
            for k in range(7):
                y = cy - 24 + k * 8
                d = (6 - k) * 3 if shift > 0 else k * 3
                a, b = x0 + 4 + d, x1 - 4 - d
                q = abs(shift) // 2
                c = bright if k % 3 == 0 else copper
                s.line([(x0, y), (a, y), (a + q, y + shift / 2), (b - q, y + shift / 2), (b, y), (x1, y)], c,
                       2 if k % 3 == 0 else 1.2)
        if (col, row + 1) in place:
            y0, y1 = cy + 42, cy + ch - 42
            for k in range(14):
                x = cx - 62 + k * 9
                c = bright if k % 4 == 1 else copper
                if k % 5 == 3:                                   # some end on a via
                    s.line([(x, y0), (x, y0 + 12)], c, 1.2)
                    s.line([(x, y1), (x, y1 - 12)], c, 1.2)
                    via(x, y0 + 13)
                    via(x, y1 - 13)
                else:
                    s.line([(x, y0), (x, y0 + 14), (x + 8, y0 + 22), (x + 8, y1 - 22), (x, y1 - 14), (x, y1)], c,
                           2 if k % 4 == 1 else 1.2)
    # long buses above and below, to the two large chips in the middle
    for k in range(12):
        y = h - 6 - k * 3
        c = bright if k % 4 == 0 else copper
        a, b = 40 + k * 16, w - 40 - k * 16
        s.line([(a - 12, y - 12 - (12 - k) * 1.5), (a, y), (b, y), (b + 12, y - 12 - (12 - k) * 1.5)], c, 1)
        via(a - 12, y - 12 - (12 - k) * 1.5, 2.6)
        via(b + 12, y - 12 - (12 - k) * 1.5, 2.6)
    pins = []
    for name, kind, col, row in CHIPS:
        cx, cy = cell(col, row)
        package(s, cx - 72, cy - 34, cx + 72, cy + 34, 9, pins)
        size = 30
        while s.width(name, size) > 128:
            size -= 1
        s.text(cx, cy + 9, name, size, WHITE, "m", bold=0)
        s.text(cx, cy + 25, kind, 10, rgb(22, 27, 24), "m")
        # its small parts, in the corner beside it
        n = (row * 9 + col) * 3 + 1
        for k, (dx, t) in enumerate(((-102, "C%d" % n), (90, "R%d" % n))):
            a, b = cx + dx, cy + 46
            s.rect(a, b, a + 4, b + 6, fill=metal_pad(k))
            s.rect(a + 11, b, a + 15, b + 6, fill=metal_pad(k))
            s.rect(a + 4, b, a + 11, b + 6, fill=rgb(20, 14, 8) if k == 0 else rgb(2, 2, 2))
            s.text(a + 8, b + 17, t, 9, silk, "m")
    # the middle: the console's own two processors, large
    x0, x1, y0, y1 = 3 * cw + 38, 6 * cw - 30, top + 8, top + 2 * ch - 18
    mid = (x0 + x1) // 2
    for col in (3, 4, 5):                                        # down to the three chips below them
        cx, cy = cell(col, 2)
        for k in range(14):
            x = cx - 62 + k * 9
            if abs(x - mid) > 40 and x0 + 4 < x < x1 - 4:
                s.line([(x, y1 + 6), (x, y1 + 12), (x + 6, y1 + 18), (x + 6, cy - 54), (x, cy - 48), (x, cy - 40)],
                       bright if k % 4 == 1 else copper, 2 if k % 4 == 1 else 1.2)
    for row in (0, 1):                                           # and out to the chips beside them
        for a, b in ((cell(2, row)[0] + 78, x0 - 6), (x1 + 6, cell(6, row)[0] - 78)):
            for k in range(7):
                y = cell(0, row)[1] - 24 + k * 8
                s.line([(a, y), (b, y)], bright if k % 3 == 0 else copper, 2 if k % 3 == 0 else 1.2)
    package(s, x0, y0, mid - 34, y1, 9, pins)
    package(s, mid + 34, y0, x1, y1, 9, pins)
    for k in range(24):
        y = y0 + 16 + k * 9
        s.line([(mid - 24, y), (mid + 24, y)], goldc if k % 4 == 0 else bright, 2 if k % 4 == 0 else 1.2)
    for a, b, name, lines in ((x0, mid - 34, "VR4300", ("the main processor", "MIPS III, 64-bit", "chooses the tiles")),
                              (mid + 34, x1, "RSP", ("the signal processor", "eight lanes of 16 bits", "moves every corner"))):
        q = (a + b) // 2
        s.text(q, y0 + 92, name, 60 if name == "VR4300" else 78, WHITE, "m", bold=1)
        for k, t in enumerate(lines):
            s.text(q, y0 + 126 + k * 22, t, 18, rgb(25, 29, 26), "m")
        s.text(q, y1 - 36, "Nintendo 64: PureMetal Forge compiles both", 8, goldc, "m", 1)
        s.text(q, y1 - 22, "cartridge - memory - texture memory - screen", 8, rgb(20, 24, 22), "m", 1)
    # the headline
    s.rect(0, 0, w - 1, 76, fill=rgb(1, 4, 4))
    s.hline(0, w - 1, 77, goldc)
    s.hline(0, w - 1, 79, copper)
    s.text(24, 56, "ONE LANGUAGE, MANY CHIPS", 58, goldc, bold=1, track=1)
    s.text(w - 24, 38, "PureMetal Forge compiles for these", 30, WHITE, "r")
    s.text(w - 24, 60, "a program is written once, in one language, and becomes each chip's own machine code", 14, silk, "r")
    s.text(24, 71, "The traces, the pin numbers and the small parts are decoration drawn by rule: this is no real board, "
           "and no chip here has its real pins.", 9, rgb(20, 24, 22), track=1)
    for x in range(0, w, STEP):                                  # a silk tick every tile step
        s.vline(x, 80, 83, silk)
        s.vline(x, h - 4, h - 1, silk)
        if x % (STEP * 4) == 0:
            s.text(x + 3, 91, "%d" % (x // STEP), 9, silk)
    def clear(a, b):
        return all(s.im.getpixel((a + i, min(h - 1, b + j))) in (board, rgb(2, 10, 7))
                   for i in range(-4, 5) for j in range(-4, 5))
    for col in range(10):                                        # vias scattered on the open board
        for row in range(3):
            for _ in range(5):
                a, b = 2 + col * cw + rng.int(-14, 14), top + row * ch + rng.int(6, 34)
                if 6 < a < w - 6 and clear(a, b) and not x0 - 14 < a < x1 + 14:
                    via(a, b, 2.6)
    return s


def metal_pad(k):
    return rgb(24, 25, 26) if k == 0 else rgb(27, 26, 22)


# ----------------------------------------------------------------------
#  Surface 3, the east wall: how it works, in the pack's own numbers
# ----------------------------------------------------------------------
def draw_east():
    w, h = size_of(3)
    paper, ink, blue, red = rgb(30, 29, 26), rgb(3, 4, 8), rgb(3, 9, 20), rgb(27, 6, 3)
    grey, soft = rgb(19, 19, 18), rgb(26, 25, 22)
    hues = [rgb(4, 13, 25), rgb(12, 6, 21), rgb(3, 16, 9), rgb(28, 10, 2), rgb(24, 3, 7), rgb(22, 17, 2)]
    s = Sheet(w, h, paper)
    s.rect(0, 0, w - 1, 92, fill=blue)
    s.rect(0, 93, w - 1, 97, fill=red)
    s.text(26, 68, "LoD and mega textures", 74, WHITE, bold=1)
    s.text(w - 26, 48, "%s MB of picture through %d KB of texture memory" % (PLAN.mb, TMEM_BYTES // 1024), 40,
           rgb(31, 27, 10), "r")
    s.text(w - 26, 76, "%s tiles - %d surfaces - up to %d levels - the numbers on this wall are the pack's own"
           % (commas(PLAN.tiles), len(PLAN.surf), PLAN.max_levels), 17, WHITE, "r")
    left, wide = 22, 324

    def panel(n, big, title):
        x = left + n * wide
        if n:
            s.vline(x - 12, 112, h - 16, grey)
        s.text(x, 148, big, 46, red, bold=1)
        s.text(x + s.width(big, 46) + 12, 148, title, 20, ink)
        s.rect(x, 157, x + 296, 158, fill=ink)
        return x

    def story(x, y, first, small):
        y = s.para(x, y, 298, first, 14, ink, 17)
        y = s.para(x, y + 1, 298, small, 9, ink, 11, 1)
        if y - 11 > h - 12:
            raise SystemExit("a poster column is too long")

    # 1: the texture memory, a cell a byte
    x = panel(0, "%d KB" % (TMEM_BYTES // 1024), "texture memory")
    ox, oy, n = x + 2, 178, 64
    s.rect(ox, oy, ox + n * 3, oy + n * 3, fill=WHITE)
    s.rect(ox, oy, ox + n * 3, oy + n * 3 // 2, fill=rgb(20, 26, 31))
    for k in range(n + 1):
        s.hline(ox, ox + n * 3, oy + k * 3, hues[0] if k % 8 == 0 else rgb(17, 21, 26))
        s.vline(ox + k * 3, oy, oy + n * 3, hues[0] if k % 8 == 0 else rgb(17, 21, 26))
    for t, y in (("one tile", oy + 48), ("is half", oy + 72), ("the other", oy + 136), ("half", oy + 160)):
        s.text(ox + 96, y + 8, t, 24, ink, "m", halo=WHITE)
    for k in range(0, n + 1, 16):
        s.hline(ox + n * 3 + 1, ox + n * 3 + 6, oy + k * 3, ink)
        s.text(ox + n * 3 + 10, oy + k * 3 + 4, "byte %s" % commas(k * 64), 11, ink)
    s.text(ox + n * 3 + 12, oy + 28, "a cell is", 9, ink)
    s.text(ox + n * 3 + 12, oy + 39, "one byte", 9, ink)
    story(x, 396, "Every texel the screen shows must first be in this memory, inside the graphics chip.",
          "%s bytes, drawn here one by one. The whole of this wall would need %s of them at its finest level alone, "
          "so the chip is handed one piece at a time, just before that piece is drawn."
          % (commas(TMEM_BYTES), commas(PLAN.surf[3]["levels"][0][0] * PLAN.surf[3]["levels"][0][1] * TILE_BYTES)))

    # 2: a tile, six times its size
    x = panel(1, "%d KB" % (TILE_BYTES // 1024), "a tile")
    ox, oy = x + 14, 184
    m = np.asarray(s.mask("a", 34)[0], dtype=np.float64)
    ys, xs = np.nonzero(m > 100)
    m = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    m = np.pad(m, ((8, 32), (9, 32)))[:TILE, :TILE] / 255
    for j in range(TILE):
        for i in range(TILE):
            back = np.array([28 - j // 6, 25 - j // 8 + i // 12, 13 + i // 4])
            v = np.floor(back * (1 - m[j, i]) + np.array([3, 4, 9]) * m[j, i] + .5)
            s.rect(ox + i * 6, oy + j * 6, ox + i * 6 + 6, oy + j * 6 + 6, fill=rgb(*(int(c) for c in v)), line=grey)
    for k in range(0, TILE, 1):
        s.vline(ox + k * 6 + 3, oy - (5 if k % 5 == 0 else 3), oy - 1, ink)
        s.hline(ox - (5 if k % 5 == 0 else 3), ox - 1, oy + k * 6 + 3, ink)
    for k in (0, 5, 10, 15, 20, 25, 31):
        s.text(ox + k * 6 + 4, oy - 7, "%d" % k, 9, ink, "m")
    s.text(ox + 204, oy + 18, "%d x %d" % (TILE, TILE), 24, ink)
    s.text(ox + 204, oy + 34, "texels", 14, ink)
    s.text(ox + 204, oy + 58, "16 bits each", 13, ink)
    for k, (t, c, n) in enumerate((("red", rgb(28, 4, 3), 5), ("green", rgb(3, 20, 5), 5), ("blue", rgb(4, 9, 28), 5),
                                   ("alpha", grey, 1))):
        for q in range(n):
            s.rect(ox + 205 + q * 8, oy + 70 + k * 17, ox + 211 + q * 8, oy + 79 + k * 17, fill=c)
        s.text(ox + 249, oy + 79 + k * 17, t, 10, ink)
    s.text(ox + 204, oy + 158, "%s" % commas(TILE_BYTES), 24, red)
    s.text(ox + 204, oy + 173, "bytes a tile", 13, ink)
    story(x, 396, "A picture is cut into tiles. One tile is one load, one square and two triangles.",
          "This is the only thing the graphics chip ever sees: a small picture of %d rows, %d bytes a row. A quad runs "
          "from the middle of its first texel to the middle of its last, so filtering never reaches outside the tile."
          % (TILE, TILE * 2))

    # 3: the shared edge
    x = panel(2, "%d = 0" % (TILE - 1), "a shared edge")
    for part, ox in ((0, x + 6), (1, x + 164)):
        for j in range(12):
            for i in range(10):
                col = i + 22 if part == 0 else i
                v = (i if part == 0 else i + 9) + j
                shared = col == (TILE - 1 if part == 0 else 0)
                c = rgb(31, 22 - j // 2, 4) if shared else rgb(12 + v // 2, 19 + v // 4, 28 - v // 6)
                s.rect(ox + i * 13, 206 + j * 13, ox + i * 13 + 13, 206 + j * 13 + 13, fill=c, line=blue)
                s.text(ox + i * 13 + 7, 206 + j * 13 + 10, "%d" % col, 8, ink, "m")
        s.text(ox + 65, 198, ("tile 1, its last columns", "tile 2, its first columns")[part], 11, ink, "m")
    s.arrow(x + 130, 372, x + 130, 364, red, 2, 6)
    s.arrow(x + 171, 372, x + 171, 364, red, 2, 6)
    s.line([(x + 130, 372), (x + 171, 372)], red, 2)
    s.text(x + 151, 384, "the same texels", 11, red, "m")
    story(x, 402, "Column %d of one tile is column 0 of the next, and rows likewise: no seam." % (TILE - 1),
          "So a tile moves on by %d texels, not %d, and a level of n tiles is %d n + 1 texels wide: %d tiles make the %s "
          "texels of this wall. Two neighbours are filtered from equal numbers along their common edge."
          % (STEP, TILE, STEP, SURFACES[3][1], commas(w)))

    # 4: the levels
    x = panel(3, "%d levels" % len(PLAN.surf[0]["levels"]), "of the floor")
    side, ox = 128, x + 2
    for lv, (a, b) in enumerate(PLAN.surf[0]["levels"]):
        oy = 306 - side
        s.rect(ox, oy, ox + side, oy + side, fill=[rgb(20, 26, 31), rgb(24, 21, 30), rgb(20, 29, 22), rgb(31, 25, 18),
                                                    rgb(31, 21, 21), rgb(30, 28, 15), rgb(28, 6, 3)][lv])
        for k in range(0, side + 1, 2 if side > 2 else 1):
            if side >= 4:
                s.vline(ox + k, oy, oy + side, blue) if k % 8 == 0 or side <= 32 and k % 4 == 0 else None
                s.hline(ox, ox + side, oy + k, blue) if k % 8 == 0 or side <= 32 and k % 4 == 0 else None
                if k < side and k % 4 == 0:
                    for q in range(0, side, 4):
                        s.dot(ox + k + 2, oy + q + 2, blue)
        s.text(ox + max(side // 2, 3), 318, "%d" % lv, 11, red, "m")
        ox += side + 7
        side //= 2
    s.text(x, 333, "level", 9, ink)
    s.text(x + 118, 333, "tiles", 9, ink, "r")
    s.text(x + 218, 333, "texels across", 9, ink, "r")
    s.text(x + 296, 333, "bytes", 9, ink, "r")
    for lv, (a, b) in enumerate(PLAN.surf[0]["levels"]):
        y = 344 + lv * 10
        s.text(x + 8, y, "%d" % lv, 10, red)
        s.text(x + 118, y, "%d x %d" % (a, b), 10, ink, "r")
        s.text(x + 218, y, commas(a * STEP + 1), 10, ink, "r")
        s.text(x + 296, y, commas(a * b * TILE_BYTES), 10, ink, "r")
    s.hline(x, x + 296, 406, grey)
    story(x, 421, "Each level is half as fine as the one before. Far away, one coarse tile stands for many.",
          "Texel k of a level lies on texel 2 k of the finer one: a weighted mean, 1 2 1, each way. The levels above the "
          "finest add only a third to the size.")

    # 5: every tile of the pack, one dot a tile
    x = panel(4, "%s MB" % PLAN.mb, "a dot is a tile")
    across, ox, oy, k = 148, x + 1, 172, 0
    for n, sf in enumerate(PLAN.surf):
        for _ in range(sf["tiles"]):
            s.dot(ox + k % across * 2, oy + k // across * 2, hues[n])
            k += 1
    y = oy + (k + across - 1) // across * 2 + 14
    for n, sf in enumerate(PLAN.surf):
        a = x + n % 2 * 152
        b = y + n // 2 * 13
        s.rect(a, b - 8, a + 8, b, fill=hues[n])
        s.text(a + 13, b, "%s %s" % (sf["name"], commas(sf["tiles"])), 11, ink)
    story(x, 402, "%s tiles of %s bytes, on the cartridge. All that is held in memory is what you look at."
          % (commas(PLAN.tiles), commas(TILE_BYTES)),
          "%s tiles are at the finest level, %s in the levels above it. The pack is %s bytes with its header. "
          "A tile's place in it is worked out, not looked up."
          % (commas(PLAN.finest), commas(PLAN.tiles - PLAN.finest), commas(PLAN.bytes)))

    # 6: the choice of the level
    x = panel(5, "1 : 1", "texel to pixel")
    ex, ey = x + 20, 300
    tones = [rgb(28, 6, 3), rgb(30, 14, 3), rgb(30, 23, 5), rgb(12, 22, 8), rgb(5, 15, 25)]
    for lv in (4, 3, 2, 1, 0):
        r = 17 * 2 ** lv
        pts = [(ex, ey)] + [(ex + min(r, 272) * math.cos(math.radians(a)), ey - min(r, 272) * math.sin(math.radians(a)))
                            for a in range(-19, 27)]
        s.poly(pts, tones[lv])
    for a in (26, -19):
        s.line([(ex, ey), (ex + 272 * math.cos(math.radians(a)), ey - 272 * math.sin(math.radians(a)))], ink, 1)
    s.disc(ex, ey, 5, WHITE)
    s.ring(ex, ey, 5, ink, 1.5)
    s.disc(ex + 1.5, ey, 2, ink)
    s.text(ex - 6, ey + 20, "eye", 13, ink)
    for lv, q in ((1, 26), (2, 52), (3, 103), (4, 205)):
        s.text(ex + q, ey + 5, "%d" % lv, 11 + lv * 2, WHITE if lv != 2 else ink, "m")
    s.text(ex + 14, ey - 50, "level 0", 11, tones[0], "m")
    s.line([(ex + 14, ey - 46), (ex + 11, ey - 3)], tones[0], 1)
    s.text(x + 60, 188, "twice as far away,", 14, ink)
    s.text(x + 60, 204, "one level coarser", 14, ink)
    story(x, 402, "For every part of the hall the program takes the coarsest tile whose texels are still no larger than a pixel.",
          "If that tile is not in memory yet, its place is drawn from a coarser one that is, and it is fetched for "
          "a later picture. So a picture never waits, and never has a hole.")
    s.text(w - 14, h - 5, TITLE + " - built on LibPureMetal64", 9, ink, "r", 1)
    return s


# ----------------------------------------------------------------------
#  Surface 4, the south wall: the credit
# ----------------------------------------------------------------------
def draw_south():
    w, h = size_of(4)
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    vein = np.abs(fbm(x / 170 + .4 * fbm(x / 60, y / 60, 3, 3), y / 120, 8, 5))
    a = np.array(rgb(5, 7, 10)) + np.clip(1 - vein * 9, 0, 1)[..., None] * np.array(rgb(6, 6, 6)) \
        + (fbm(x / 40, y / 40, 14, 4)[..., None] + 1) * 6
    s = Sheet(w, h, BLACK)
    s.picture(a)
    cream, ink, brass, dark = rgb(31, 30, 26), rgb(3, 4, 9), rgb(26, 20, 8), rgb(12, 8, 3)
    pale = rgb(27, 28, 29)
    s.text(w // 2, 64, TITLE, 62, rgb(31, 27, 14), "m", bold=1)

    def plate(x0, y0, x1, y1):
        s.rect(x0 + 5, y0 + 5, x1 + 5, y1 + 5, fill=rgb(1, 2, 3))
        s.rect(x0, y0, x1, y1, fill=brass)
        s.d.line((x0, y1, x0, y0, x1, y0), fill=rgb(31, 28, 17))
        s.d.line((x0, y1, x1, y1, x1, y0), fill=dark)
        s.rect(x0 + 8, y0 + 8, x1 - 8, y1 - 8, fill=cream, line=dark)
        for a in (x0 + 4, x1 - 4):
            for b in (y0 + 4, y1 - 4):
                s.disc(a, b, 2.4, rgb(31, 28, 17))
                s.line([(a - 1.5, b - 1.5), (a + 1.5, b + 1.5)], dark, .7)
        for k in range(x0 + 14, x1 - 12, 4):
            s.dot(k, y0 + 4, dark)
            s.dot(k, y1 - 4, dark)
    # the plaque
    px0, px1, py0, py1 = 28, 1296, 88, 424
    plate(px0, py0, px1, py1)
    size = 48                                        # the largest letters that fit
    while True:
        lead = size + size // 6
        lines = s.wrap(CREDIT, size, px1 - px0 - 56)
        if len(lines) * lead <= py1 - py0 - 28:
            break
        size -= 1
    top = (py0 + py1) // 2 - (len(lines) * lead) // 2 + size * 9 // 10
    for k, t in enumerate(lines):
        s.text(px0 + 28, top + k * lead, t, size, ink)
    s.text(px0, 462, FONT_LINE, 30, WHITE)
    s.text(px0, 484, "All letters in this hall are set in it; its licence text travels with the program's source. "
           "Every picture here is drawn by rules in our own tool.", 13, pale)
    # the facts
    fx0, fx1 = 1322, w - 32
    plate(fx0, 88, fx1, 268)
    s.text(fx0 + 22, 122, "THE BUILD'S FACTS", 24, rgb(24, 4, 3), track=1)
    rows = [("a tile", "%d x %d texels, %s bytes" % (TILE, TILE, commas(TILE_BYTES))),
            ("tiles in the pack", commas(PLAN.tiles)),
            ("megabytes of tiles", "%s (%s bytes)" % (PLAN.mb, commas(PLAN.tile_bytes))),
            ("levels", ", ".join("%s %d" % (n, len(PLAN.surf[k]["levels"])) for n, k in
                                 (("floor", 0), ("ceiling", 1), ("walls", 2)))),
            ("finest level", "%s tiles" % commas(PLAN.finest)),
            ("texture memory", "%s bytes" % commas(TMEM_BYTES)),
            ("built with", "LibPureMetal64, PureMetal Forge")]
    for k, (a, b) in enumerate(rows):
        yy = 145 + k * 18
        s.text(fx0 + 22, yy, a, 15, ink)
        s.text(fx0 + 186, yy, b, 15, ink)
        for q in range(fx0 + 22 + s.width(a, 15) + 5, fx0 + 181, 4):
            s.dot(q, yy, ink)
    s.hline(fx0 + 22, fx1 - 22, 128, ink)
    # the credit again, small and smaller
    plate(fx0, 280, fx1, 484)
    s.text(fx0 + 22, 303, "THE SAME WORDS IN SMALL PRINT", 13, rgb(24, 4, 3), track=1)
    yy = s.para(fx0 + 22, 320, fx1 - fx0 - 44, CREDIT, 13, ink, 15)
    s.hline(fx0 + 22, fx1 - 22, yy - 8, brass)
    yy = s.para(fx0 + 22, yy + 4, fx1 - fx0 - 44, CREDIT, 8, ink, 11, 1)
    if yy - 11 > 472:
        raise SystemExit("the small print does not fit its plate: %d" % yy)
    return s


# ----------------------------------------------------------------------
#  Surface 5, the west wall: a test chart
# ----------------------------------------------------------------------
def draw_west():
    w, h = size_of(5)
    paper, ink, red = rgb(29, 29, 29), BLACK, rgb(28, 3, 3)
    s = Sheet(w, h, paper)
    d = s.d
    # colour bars, the full width; under them every step of every channel
    bars = [(31, 31, 31), (31, 31, 0), (0, 31, 31), (0, 31, 0), (31, 0, 31), (31, 0, 0), (0, 0, 31), (0, 0, 0)]
    names = ["WHITE", "YELLOW", "CYAN", "GREEN", "MAGENTA", "RED", "BLUE", "BLACK"]
    for k, c in enumerate(bars):
        x0, x1 = k * w // 8, (k + 1) * w // 8
        s.rect(x0, 0, x1, 78, fill=rgb(*c))
        f = WHITE if k in (4, 5, 6, 7) else BLACK
        s.text((x0 + x1) // 2, 48, names[k], 34, f, "m")
        s.text((x0 + x1) // 2, 66, "red %d  green %d  blue %d" % c, 12, f, "m")
    s.rect(0, 78, w - 1, 80, fill=ink)
    y = 81
    for ch, name in enumerate(("red", "green", "blue", "grey")):
        for k in range(32):
            x0, x1 = k * 62, (k + 1) * 62
            c = rgb(k, k, k) if ch == 3 else rgb(*(k if q == ch else 0 for q in range(3)))
            s.rect(x0, y, x1, y + 12, fill=c)
            dim = ch in (0, 2) or k < 18
            s.text(x0 + 31, y + 10, "%s %d" % (name, k), 9, WHITE if dim else BLACK, "m")
        y += 13
    s.rect(0, y, w - 1, y + 1, fill=ink)
    # a smooth ramp a channel: every step between the 32 is made by the dither
    ramp = np.arange(w) * 248.0 / (w - 1)
    for ch in range(4):
        a = np.zeros((9, w, 3))
        for q in range(3):
            if ch in (q, 3):
                a[..., q] = ramp
        s.picture(a, 0, y + 2 + ch * 9)
    y0 = y + 2 + 36
    s.rect(0, y0, w - 1, y0 + 1, fill=ink)
    top = y0 + 8                                     # the field of the figures: about 180 to 440
    foot = 428

    def label(x, t, size=13):
        s.text(x, top + 12, t, size, ink)

    # 1: line wedges - 17 lines that close up from 6 texels a line to under 1
    x0 = 20
    label(x0, "LINE WEDGES")
    for k in range(9):
        a = (k - 4) * 2
        yl, yr = top + 81 + a * 6, top + 81 + a * .9
        s.poly([(x0, yl - 3), (x0 + 270, yr - .45), (x0 + 270, yr + .45), (x0, yl + 3)], ink)
    for k, t in enumerate(("6", "5", "4", "3", "2", "1")):
        xx = x0 + int(270 * k / 5.1)
        s.vline(xx, top + 18, top + 22, ink)
        s.text(xx + 3, top + 24, t, 9, red)
    for k in range(9):
        a = (k - 4) * 2
        xt, xb = x0 + 330 + a * 6, x0 + 330 + a * .9
        s.poly([(xt - 3, top + 20), (xb - .45, foot - 4), (xb + .45, foot - 4), (xt + 3, top + 20)], ink)
    s.text(x0 + 342, foot - 4, "1", 9, red)
    s.text(x0 + 384, top + 27, "6", 9, red)
    # crisp groups of lines, on the grid: widths 1 to 6, both ways
    xx = x0
    for n in range(1, 7):
        for k in range(5):
            s.rect(xx + k * 2 * n, top + 148, xx + k * 2 * n + n - 1, top + 182, fill=ink)
            s.rect(xx, top + 190 + k * 2 * n, xx + 9 * n - 1, top + 190 + k * 2 * n + n - 1, fill=ink)
        s.text(xx, top + 144, "%d" % n, 9, red)
        xx += 10 * n + 12

    # 2: the star, 72 spokes
    cx, cy, r = 536, (top + foot) // 2 + 6, 106
    s.disc(cx, cy, r, WHITE)
    for k in range(36):
        t0, t1 = math.radians(k * 10), math.radians(k * 10 + 5)
        s.poly([(cx, cy), (cx + r * math.cos(t0), cy + r * math.sin(t0)), (cx + r * math.cos(t1), cy + r * math.sin(t1))], ink)
    s.ring(cx, cy, r, ink, 2)
    for q in (12, 24, 48):
        s.ring(cx, cy, q, red, 1)
        s.text(cx + 2, cy - q - 2, "%.1f" % (2 * math.pi * q / 72), 8, red, halo=WHITE)
    s.text(cx - r - 2, top + 12, "STAR", 13, ink)
    s.text(cx + r, top + 12, "ring: line width", 9, red, "r")

    # 3: checkers, from one texel up
    x0 = 654
    label(x0, "CHECKERS")
    xx = x0
    for n, side in ((1, 96), (2, 96), (3, 96)):
        yy = top + 32
        g = (np.add.outer(np.arange(side) // n, np.arange(side) // n) % 2)[..., None] * np.array(WHITE)
        s.picture(g, xx, yy)
        s.rect(xx - 1, yy - 1, xx + side, yy + side, line=ink)
        s.text(xx, yy - 4, "%d texel%s" % (n, "" if n == 1 else "s"), 11, red)
        xx += side + 10
    xx = x0
    for n, side in ((4, 96), (8, 96), (16, 96)):
        yy = top + 146
        g = (np.add.outer(np.arange(side) // n, np.arange(side) // n) % 2)[..., None] * np.array(WHITE)
        s.picture(g, xx, yy)
        s.rect(xx - 1, yy - 1, xx + side, yy + side, line=ink)
        s.text(xx, yy - 4, "%d texels" % n, 11, red)
        xx += side + 10

    # 4: rings that close up towards the edge
    x0, side = 990, 217
    label(x0, "RINGS, closing up to 2 texels")
    q = np.arange(side) - side // 2
    r2 = np.add.outer(q * q, q * q).astype(np.float64)
    g = 124 + 124 * np.cos(math.pi * r2 / (4.0 * (side // 2)) * 2)
    s.picture(np.repeat(g[..., None], 3, 2), x0, top + 24)
    s.rect(x0 - 1, top + 23, x0 + side, top + 24 + side, line=ink)

    # 5: the ladder of letters
    x0 = 1236
    label(x0, "LETTERS, height of a capital in texels")
    yy = top + 20
    for size, t in ((42, "Quartz 30"), (30, "Jackdaws 21"), (22, "sphinx of quartz 16"), (16, "judge my vow 1234 11"),
                    (13, "pack my box with five dozen jugs 9"), (11, "five boxing wizards jump quickly 8"),
                    (10, "how quickly daft jumping zebras vex 7"), (9, "a quart jar of oil mixed with zinc oxide 6"),
                    (8, "the small print of the small print, 0123456789 6"), (7, "AND STILL SMALLER: 0123456789 5")):
        yy += int(size * 0.95) + 3
        s.text(x0, yy, t, size, ink, track=1 if size < 10 else 0)

    # 6: hairlines, corners, single texels
    x0 = 1540
    label(x0, "HAIRLINES")
    for k in range(12):
        s.line([(x0, top + 24 + k * 5), (x0 + 118, top + 24 + k * 9)], ink, 1)
    for k in range(20):
        s.vline(x0 + k * (k + 1) // 2 * 118 // 190, top + 134, top + 170, ink)
    for j in range(6):
        for i in range(24):
            if (i * 7 + j * 3) % 5 == 0:
                s.dot(x0 + i * 5, top + 180 + j * 5, ink)
            else:
                s.dot(x0 + i * 5, top + 180 + j * 5, red)
    s.text(x0, top + 222, "single texels, 5 apart", 9, ink)
    for k in range(7):                               # crossing diagonals, one texel wide
        d.line((x0 + k * 17, top + 230, x0 + k * 17 + 16, top + 246), fill=ink)
        d.line((x0 + k * 17, top + 246, x0 + k * 17 + 16, top + 230), fill=ink)

    # 7: the convergence grid with a circle, to show a stretched picture
    x0, side = 1690, 248
    gx, gy = x0, top + 4
    s.rect(gx, gy, gx + side, gy + 240, fill=rgb(8, 8, 9))
    for k in range(0, side + 1, 8):
        s.vline(gx + k, gy, gy + 240, rgb(16, 16, 17) if k % 40 else WHITE)
    for k in range(0, 241, 8):
        s.hline(gx, gx + side, gy + k, rgb(16, 16, 17) if k % 40 else WHITE)
    s.ring(gx + 124, gy + 120, 112, rgb(31, 27, 6), 2)
    s.ring(gx + 124, gy + 120, 56, rgb(31, 27, 6), 1)
    s.rect(gx + 58, gy + 97, gx + 190, gy + 143, fill=BLACK, line=rgb(31, 27, 6))
    s.text(gx + 124, gy + 118, "%d x %d" % (w, h), 22, WHITE, "m")
    s.text(gx + 124, gy + 134, "a small square is 8 texels", 9, WHITE, "m")

    # the ruler: a tick every texel, a number every ten, a flag every tile step
    s.rect(0, foot + 6, w - 1, h - 1, fill=rgb(31, 30, 20))
    s.hline(0, w - 1, foot + 6, ink)
    for x in range(w):
        n = 14 if x % 100 == 0 else 11 if x % 10 == 0 else 8 if x % 5 == 0 else 4 if x % 2 == 0 else 0
        if n:
            s.vline(x, h - n, h - 1, ink)
        if x % 100 == 0 and x:
            s.text(x, h - 32, "%d" % x, 26, red, "m")
        elif x % 10 == 0 and x:
            s.text(x, h - 16, "%d" % (x % 100), 8, ink, "m") if x % 20 == 0 else None
        if x % STEP == 0:
            s.vline(x, foot + 7, foot + 12, rgb(3, 8, 24))
            if x % (STEP * 2) == 0 and min(x % 100, 100 - x % 100) > 30:
                s.text(x + 2, foot + 17, "tile %d" % (x // STEP), 8, rgb(3, 8, 24))
    s.text(6, foot + 32, "RULER, texels", 11, ink)
    return s


DRAW = [draw_floor, draw_ceiling, draw_north, draw_east, draw_south, draw_west]


# ----------------------------------------------------------------------
#  Levels, tiles, the pack
# ----------------------------------------------------------------------
# An ordered dither, 4 x 4. Every number is above 0 and below 1, so a colour
# that is already one of the console's steps comes through unchanged.
BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + 0.5) / 16


def next_level(a):
    """[1 2 1] / 4 each way about every second texel, the edge clamped."""
    for axis in (0, 1):
        a = np.moveaxis(a, axis, 0)
        p = np.concatenate([a[:1], a, a[-1:]])
        a = (p[:-2] + 2 * p[1:-1] + p[2:])[::2] / 4
        a = np.moveaxis(a, 0, axis)
    return a


def to_texels(a):
    """0 ... 248 numbers to 16-bit console texels, dithered by position."""
    h, w = a.shape[:2]
    t = np.tile(BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w, None]
    q = np.clip(np.floor(a / 8 + t), 0, 31).astype(np.uint16)
    return (q[..., 0] << 11) | (q[..., 1] << 6) | (q[..., 2] << 1) | 1


def cut(t, w, h):
    """A level's texels to its tiles, row by row, as big-endian bytes."""
    j = (np.arange(h) * STEP)[:, None] + np.arange(TILE)
    i = (np.arange(w) * STEP)[:, None] + np.arange(TILE)
    return t[j[:, None, :, None], i[None, :, None, :]].astype(">u2").tobytes()


def make_pack(path):
    body = []
    for n, sf in enumerate(PLAN.surf):
        a = np.asarray(DRAW[n]().im, dtype=np.float64)
        for w, h in sf["levels"]:
            if a.shape != (h * STEP + 1, w * STEP + 1, 3):
                raise SystemExit("surface %d: a level has the wrong size" % n)
            body.append(cut(to_texels(a), w, h))
            a = next_level(a)
        print("drawn: %s, %d levels, %s tiles" % (sf["name"], len(sf["levels"]), commas(sf["tiles"])))
    body = b"".join(body)
    head = b"PMMT" + struct.pack(">7I", 1, TILE_BYTES, TILE, len(PLAN.surf), PLAN.tiles, PLAN.bytes,
                                 int(np.frombuffer(body, ">u4").sum(dtype=np.uint64)) & 0xFFFFFFFF)
    for sf in PLAN.surf:
        w, h = sf["levels"][0]
        head += struct.pack(">12I", w, h, len(sf["levels"]), sf["units"],
                            *(sf["offs"] + [0] * (8 - len(sf["offs"])))) + bytes(16)
    head += bytes(PLAN.first - len(head))
    with open(path, "wb") as f:
        f.write(head + body)
    print("written: %s, %s bytes" % (path, commas(len(head) + len(body))))


def read_level(data, at, w, h):
    """All tiles of one level: h x w x 32 x 32 texels."""
    return np.frombuffer(data, ">u2", w * h * TILE * TILE, at).reshape(h, w, TILE, TILE)


def verify(path):
    """Checks a pack from its own header on, not from this tool's plan."""
    with open(path, "rb") as f:
        data = f.read()
    good = True

    def check(what, ok):
        nonlocal good
        good = good and bool(ok)
        print("%-4s %s" % ("ok" if ok else "BAD", what))
        return ok
    if check("magic is PMMT and the header is whole", data[:4] == b"PMMT" and len(data) >= 32):
        ver, tb, side, ns, tiles, size, total = struct.unpack(">7I", data[4:32])
        check("version 1, %d bytes a tile, side %d" % (tb, side), (ver, tb, side) == (1, 2048, 32))
        check("%d surfaces" % ns, ns == len(SURFACES))
        check("file size: header says %s, file has %s" % (commas(size), commas(len(data))), size == len(data))
        at = (32 + 64 * ns + 2047) // 2048 * 2048
        check("the tile bytes start at %d and are whole tiles" % at, (len(data) - at) % 2048 == 0)
        check("zero between the records and the first tile", not any(data[32 + 64 * ns:at]))
        count, whole = 0, len(data) > at
        for n in range(ns if whole and ns <= 31 else 0):
            r = struct.unpack(">16I", data[32 + 64 * n:96 + 64 * n])
            w, h, levels, units, offs = r[0], r[1], r[2], r[3], r[4:12]
            pow2 = w > 0 and h > 0 and w & (w - 1) == 0 and h & (h - 1) == 0
            want = min(w, h).bit_length()
            ok = check("surface %d: %d x %d tiles, %d levels, %d units a tile, padding zero" % (n, w, h, levels, units),
                       pow2 and levels == want <= 8 and not any(r[12:])
                       and (n >= len(SURFACES) or (w, h, units) == SURFACES[n][1:]))
            if not ok:
                break
            places, texels, seams, bad = [], 0, 0, 0
            for lv in range(levels):
                places.append(at)
                a, b = w >> lv, h >> lv
                if offs[lv] != at or at + a * b * 2048 > len(data):
                    break
                t = read_level(data, at, a, b)
                bad += int((t[:, :-1, :, 31] != t[:, 1:, :, 0]).sum()) + int((t[:-1, :, 31, :] != t[1:, :, 0, :]).sum())
                seams += b * (a - 1) + a * (b - 1)
                texels += int((t & 1 == 0).sum())
                at += a * b * 2048
                count += a * b
            check("surface %d: offsets %s" % (n, " ".join("%d" % o for o in offs[:levels])),
                  list(offs) == places + [0] * (8 - levels))
            check("surface %d: %s shared edges, %d texels differ" % (n, commas(seams), bad), bad == 0)
            check("surface %d: alpha is 1 everywhere" % n, texels == 0)
        check("tiles: header says %s, the levels hold %s" % (commas(tiles), commas(count)), tiles == count)
        check("the last tile ends the file", at == len(data))
        first = (32 + 64 * ns + 2047) // 2048 * 2048
        got = int(np.frombuffer(data[first:first + (len(data) - first) // 4 * 4], ">u4").sum(dtype=np.uint64)) & 0xFFFFFFFF
        check("checksum: header says %08X, the tiles give %08X" % (total, got), total == got)
    print("PASS" if good else "FAIL")
    return good


# ----------------------------------------------------------------------
#  Review pictures, decoded from the pack
# ----------------------------------------------------------------------
# where the finest print of each surface is: the top left of a 320 x 240 crop
CROPS = [[("notes", 470, 1665), ("coast", 830, 690), ("compass", 1290, 1620), ("frame", 0, 0)],
         [("dome", 340, 250), ("panel", 0, 0), ("ribs", 610, 700)],
         [("title", 0, 0), ("centre", 830, 130), ("chips", 1500, 250)],
         [("tile", 330, 120), ("levels", 970, 150), ("bytes", 1300, 200), ("choice", 1660, 200)],
         [("small_print", 1330, 240), ("plaque", 40, 100), ("facts", 1320, 80)],
         [("wedges", 0, 150), ("checker", 700, 150), ("ruler", 1660, 257), ("letters", 1230, 165)]]


def assemble(t):
    """A level's tiles back to one picture, as 8-bit colours."""
    h, w = t.shape[:2]
    out = np.zeros((h * STEP + 1, w * STEP + 1), np.uint16)
    for j in range(h):
        for i in range(w):
            out[j * STEP:j * STEP + TILE, i * STEP:i * STEP + TILE] = t[j, i]
    c = np.stack([out >> 11, out >> 6 & 31, out >> 1 & 31], -1)
    return Image.fromarray((c << 3 | c >> 2).astype(np.uint8))


def sheets(pack, out):
    with open(pack, "rb") as f:
        data = f.read()
    os.makedirs(out, exist_ok=True)

    def save(im, name):
        im.save(os.path.join(out, name))
        print("sheet: " + os.path.join(out, name))
    for n in range(struct.unpack(">I", data[16:20])[0]):
        w, h, levels = struct.unpack(">3I", data[32 + 64 * n:44 + 64 * n])
        offs = struct.unpack(">8I", data[48 + 64 * n:80 + 64 * n])
        pics = [assemble(read_level(data, offs[lv], w >> lv, h >> lv)) for lv in range(levels)]
        name = "s%d_%s" % (n, SURFACES[n][0].replace(" ", "_"))
        k = max(1, int(round(pics[0].width / 1000.0)))
        save(pics[0].reduce(k) if k > 1 else pics[0], name + "_whole.png")
        row = pics[1:] if pics[0].width > 1500 else pics      # level 0 has its own pictures
        strip = Image.new("RGB", (sum(p.width + 8 for p in row) - 8, row[0].height), (90, 0, 90))
        x = 0
        for p in row:
            strip.paste(p, (x, 0))
            x += p.width + 8
        save(strip, name + "_levels.png")
        for what, x, y in CROPS[n]:
            c = pics[0].crop((x, y, x + 320, y + 240))
            save(c, "%s_crop_%s.png" % (name, what))
            save(c.resize((1280, 960), Image.Resampling.NEAREST), "%s_crop_%s_x4.png" % (name, what))


def main():
    ap = argparse.ArgumentParser(description="The picture pack of " + TITLE)
    ap.add_argument("--out", metavar="DIR", help="draw everything and write DIR/mega.mtx")
    ap.add_argument("--draw", metavar="N", type=int, help="with --out: draw surface N alone, as a PNG, no pack")
    ap.add_argument("--verify", metavar="PACK", help="read a pack back and check it")
    ap.add_argument("--sheets", metavar="DIR", help="review pictures from DIR/mega.mtx, or from --pack")
    ap.add_argument("--pack", metavar="PACK", help="with --sheets: the pack to read")
    a = ap.parse_args()
    if not (a.out or a.verify or a.sheets):
        ap.error("nothing to do: give --out, --verify or --sheets")
    if a.draw is not None and (not a.out or not 0 <= a.draw < len(DRAW)):
        ap.error("--draw takes a surface, 0 to %d, and needs --out" % (len(DRAW) - 1))
    if a.out:
        os.makedirs(a.out, exist_ok=True)
        if a.draw is not None:
            DRAW[a.draw]().im.save(os.path.join(a.out, "draw%d.png" % a.draw))
        else:
            make_pack(os.path.join(a.out, "mega.mtx"))
    if a.verify and not verify(a.verify):
        sys.exit(1)
    if a.sheets:
        sheets(a.pack or os.path.join(a.sheets, "mega.mtx"), a.sheets)


if __name__ == "__main__":
    main()

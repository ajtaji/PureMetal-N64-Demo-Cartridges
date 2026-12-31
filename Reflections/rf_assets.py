#!/usr/bin/env python3
"""rf_assets.py - the plaza of the reflections demo: its meshes and pictures, all made here (Python with Pillow and numpy).

    python -I rf_assets.py <output folder>

  rf_scene.bin   how many meshes (32 bits), then for each where it starts in the file, its vertices, its triangles, its picture (-1:
                 none), its group and the shift s of its positions (six of 32 bits). A mesh is its vertices of 20 bytes (x y z in parts
                 of a metre, 2^s to one, the normal in 32767ths, all 16 bits; the colour 00 RR GG BB; S and T in 32nds of a texel)
                 and its triangles of three 16-bit numbers, filled up to 8 bytes.
                 The groups: 0 what stands still   1 the floor's water, for the small buffer   2 the moon   3 the turning sign
                 4 the swinging lantern   5 the walker's coat, head and umbrella   6 a leg
  rf_art.bin     the pictures, 2,048 bytes each and one of 4,096: 0 paving, 1 stone, both 64 x 64 I4; 2 the upper floors, 3 the ground
                 floors, 4 the shops' signs, 5 the turning sign's four faces, all 64 x 64 CI4; then the floor's water, 64 x 32
                 RGBA 5-5-5-1; then the glow, 32 x 32 IA 4-4 (1,024 bytes); then four palettes of 16 colours RGBA 5-5-5-1
All big-endian. The measure is a metre: x to the east, y up, z to the south; the plaza runs from z 12 to z -20 and from x -10 to 10.
"""
import math
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SHIFT = 10                                              # positions in 1024ths of a metre, but the floor's: see laid()
HERE = os.path.dirname(os.path.abspath(__file__))
PAVING, STONE, UPPER, GROUND, SIGNS, FACES = range(6)
WEST, EAST, NORTH, SOUTH = -10.0, 10.0, -20.0, 12.5

# what gives light: the place, the colour, how strong, how far
WARM = (1.0, 0.74, 0.42)
POSTS = [(-6.5, 4.0), (6.5, 4.0), (-6.5, -6.0), (6.5, -6.0), (-6.5, -15.0), (6.5, -15.0)]
LIGHTS = [((x, 3.3, z), WARM, 2.1, 2.3) for x, z in POSTS]
LIGHTS += [((-9.2, 2.8, -1.0), (0.2, 0.9, 1.0), 1.1, 1.8), ((9.2, 3.0, -1.0), (1.0, 0.25, 0.45), 1.3, 1.9),
           ((-9.2, 2.8, -11.0), (1.0, 0.45, 0.2), 1.0, 1.8), ((9.2, 2.8, -11.0), (0.45, 1.0, 0.45), 0.9, 1.8),
           ((0.0, 2.4, -18.6), (1.0, 0.7, 0.4), 1.6, 3.0)]
AMBIENT = (0.13, 0.15, 0.25)


def clip(v):
    return max(0.0, min(1.0, v))


def light(p, n, more=0.0):
    out = [a + more for a in AMBIENT]
    for q, c, much, far in LIGHTS:
        d = [a - b for a, b in zip(q, p)]
        r = math.sqrt(sum(v * v for v in d)) or 1e-6
        s = much * max(0.0, sum(a * b for a, b in zip(d, n)) / r * 0.85 + 0.15) / (1.0 + (r / far) ** 2)
        for k in range(3):
            out[k] += s * c[k]
    return out


class Mesh:
    """Vertices and counter-clockwise triangles whose three vertices lie within the 32 the RSP holds at once."""

    def __init__(self, tex=-1, group=0, shift=SHIFT):
        self.v, self.t, self.tex, self.group, self.shift = [], [], tex, group, shift

    def vertex(self, p, n=(0, 1, 0), c=(1, 1, 1), st=(0, 0)):
        self.v.append((p, n, c, st))
        return len(self.v) - 1

    def tri(self, a, b, c):
        assert max(a, b, c) - (min(a, b, c) & ~3) < 32, (a, b, c)
        self.t.append((a, b, c))

    def quad(self, a, b, c, d):
        self.tri(a, b, c)
        self.tri(a, c, d)

    def panel(self, p, u, v, nu, nv, st0, su, tv, colour):
        """A flat field: corner p, edges u and v (u x v is its front), nu x nv parts; S grows by su along u, T by tv along v."""
        n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
        q = math.sqrt(sum(x * x for x in n))
        n = tuple(x / q for x in n)
        for j in range(nv):                          # each row of parts with vertices of its own: they stay together
            base = len(self.v)
            for r in (j, j + 1):
                for i in range(nu + 1):
                    a, b = i / nu, r / nv
                    w = tuple(p[k] + u[k] * a + v[k] * b for k in range(3))
                    self.vertex(w, n, colour(w, n), (st0[0] + su * a, st0[1] + tv * b))
            for i in range(nu):
                self.quad(base + i, base + i + 1, base + nu + 2 + i, base + nu + 1 + i)

    def lathe(self, x, z, profile, sides, colour, st=(16.0, 24.0), turn=0.0):
        """A profile of (radius, height) turned round the upright line at x, z. A point given twice makes an edge."""
        pts = profile
        for i in range(len(pts) - 1):
            (r0, y0), (r1, y1) = pts[i], pts[i + 1]
            if (r0, y0) == (r1, y1):
                continue
            q = math.hypot(r1 - r0, y1 - y0)
            nr, ny = (y1 - y0) / q, -(r1 - r0) / q
            base = len(self.v)
            for r, y in ((r0, y0), (r1, y1)):
                for k in range(sides + 1):
                    a = 2 * math.pi * k / sides + turn
                    n = (nr * math.cos(a), ny, -nr * math.sin(a))
                    w = (x + r * math.cos(a), y, z - r * math.sin(a))
                    self.vertex(w, n, colour(w, n), (st[0] * k * 4 / sides, -y * st[1]))
            for k in range(sides):
                a, b = base + k, base + k + 1
                c, d = b + sides + 1, a + sides + 1
                if r0 > 1e-4:
                    self.tri(a, b, c)
                if r1 > 1e-4:
                    self.tri(a, c, d)

    def box(self, lo, hi, colour, scale=24.0, faces="NSEWTB"):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
        for f, p, u, v in (("S", (x0, y0, z1), (dx, 0, 0), (0, dy, 0)), ("N", (x1, y0, z0), (-dx, 0, 0), (0, dy, 0)),
                           ("E", (x1, y0, z1), (0, 0, -dz), (0, dy, 0)), ("W", (x0, y0, z0), (0, 0, dz), (0, dy, 0)),
                           ("T", (x0, y1, z1), (dx, 0, 0), (0, 0, -dz)), ("B", (x0, y0, z0), (dx, 0, 0), (0, 0, dz))):
            if f in faces:
                self.panel(p, u, v, 1, 1, (0, 0), scale * math.sqrt(sum(a * a for a in u)), -scale * math.sqrt(sum(a * a for a in v)), colour)

    def data(self):
        out, unit = bytearray(), 1 << self.shift
        for p, n, c, st in self.v:
            assert all(abs(x * unit) < 32767 for x in p), p
            assert all(abs(x * 32) < 32767 for x in st), st
            out += struct.pack(">6h", *(round(x * unit) for x in p), *(round(x * 32767) for x in n))
            out += struct.pack(">4B2h", 0, *(round(255 * clip(x)) for x in c), *(round(x * 32) for x in st))
        for t in self.t:
            out += struct.pack(">3H", *t)
        while len(out) & 7:
            out.append(0)
        return out


def lit(tint=(1, 1, 1), more=0.0):
    return lambda p, n: [a * b for a, b in zip(light(p, n, more), tint)]


def own(c):
    return lambda p, n: c


# ----------------------------------------------------------------------
#  THE FLOOR
# ----------------------------------------------------------------------
FLOOR_SHIFT = 4


def laid(m):
    """The floor in 16ths of a metre. The RSP multiplies the camera's matrix by the size of a mesh's unit and keeps 16 bits behind the
    point: with 1024ths of a metre a direction is left with 9 of them, and at 10 metres from the plaza's middle the floor's depth is
    wrong by as much as two rows of the small picture. The reflections know the floor by its depth. With 16ths it is wrong by less than
    a twentieth of a row over the tour. So its corners lie on 16ths, and S and T are those of where they lie."""
    m.shift, unit, out = FLOOR_SHIFT, 1 << FLOOR_SHIFT, []
    (p0, _, _, s0), (p1, _, _, s1) = m.v[0], m.v[-1]
    for p, n, c, st in m.v:
        q = tuple(round(x * unit) / unit for x in p)
        out.append((q, n, c, (s0[0] + (s1[0] - s0[0]) * (q[0] - p0[0]) / (p1[0] - p0[0]), s0[1] + (s1[1] - s0[1]) * (q[2] - p0[2]) / (p1[2] - p0[2]))))
    m.v = out
    return m


CELL = 1.25                                             # a slab; the paving's picture has two by two of them


def floor():
    """The paving, in four meshes across so that those out of sight are not drawn."""
    out = []
    for part in range(4):
        m = Mesh(PAVING)
        x0, w = WEST + 5.0 * part, 5.0
        m.panel((x0, 0, SOUTH), (w, 0, 0), (0, 0, NORTH - SOUTH), 2, 18, (0, 0), 128, 832, lit((0.62, 0.66, 0.78), -0.04))
        out.append(laid(m))
    return out


def hollow(x, z):
    """How high the ground lies, 0 to 1: water gathers where it is low. Sums of waves, never twice the same over the plaza."""
    a = math.sin(x * 0.83 + 1.7 * math.sin(z * 0.31)) + math.sin(z * 0.71 + 1.3 * math.sin(x * 0.47 + 0.6))
    b = math.sin(x * 1.9 - z * 1.3 + 0.9) * 0.6 + math.sin(z * 1.7 + x * 0.9) * 0.5
    return clip(0.52 + 0.24 * a + 0.13 * b)


def water():
    """The same floor for the small buffer: red is its height (the picture's x the vertex's), green and blue the stone's slopes."""
    out = []
    for part in range(2):
        m = Mesh(6, 1)
        m.panel((WEST + 10.0 * part, 0, SOUTH), (10.0, 0, 0), (0, 0, NORTH - SOUTH), 5, 11, (0, 0), 256, 416,
                lambda p, n: (0.20 + 0.80 * hollow(p[0], p[2]), 1.0, 1.0))
        out.append(laid(m))
    return out


# ----------------------------------------------------------------------
#  THE HOUSES
# ----------------------------------------------------------------------
def houses():
    up, low, stone, sign = Mesh(UPPER), Mesh(GROUND), Mesh(STONE), Mesh(SIGNS)
    side = lambda p, n: [clip(0.62 + v) for v in light(p, n)]
    L = SOUTH - NORTH
    for p, u, far, parts in (((WEST, 0, SOUTH), (0, 0, -L), 6.4, 8), ((EAST, 0, NORTH), (0, 0, L), 7.2, 8), ((WEST, 0, NORTH), (20.0, 0, 0), 6.4, 5)):
        long_ = math.sqrt(sum(v * v for v in u))
        low.panel(p, u, (0, 3.2, 0), parts, 1, (0, 64), 64 * long_ / 3.25, -64, side)
        up.panel((p[0], 3.2, p[2]), u, (0, far - 3.2, 0), parts, 1, (0, 64), 64 * long_ / 3.25, -64 * (far - 3.2) / 3.2, side)
    dark = lit((0.62, 0.62, 0.72))
    stone.box((WEST, 3.1, NORTH), (WEST + 0.25, 3.3, SOUTH), dark, 8, "ETB")          # the ledges
    stone.box((EAST - 0.25, 3.1, NORTH), (EAST, 3.3, SOUTH), dark, 8, "WTB")
    stone.box((WEST, 3.1, NORTH), (EAST, 3.3, NORTH + 0.25), dark, 8, "STB")
    stone.box((WEST, 6.4, NORTH), (WEST + 0.4, 6.8, SOUTH), dark, 8, "ESTB")          # the eaves
    stone.box((EAST - 0.4, 7.2, NORTH), (EAST, 7.6, SOUTH), dark, 8, "WSTB")
    stone.box((WEST, 6.4, NORTH), (EAST, 6.8, NORTH + 0.4), dark, 8, "STB")
    # the tower with its clock
    stone.box((-2.0, 6.4, NORTH - 3.0), (2.0, 13.0, NORTH + 0.3), lit((0.75, 0.75, 0.9), 0.12), 12, "SEW")
    stone.box((-2.3, 13.0, NORTH - 3.3), (2.3, 13.4, NORTH + 0.6), lit((0.8, 0.8, 1.0), 0.15), 12, "SEWB")
    top = (0, 17.0, NORTH - 1.35)
    for a, b in (((-2.3, 0.6), (2.3, 0.6)), ((2.3, 0.6), (2.3, -3.3)), ((-2.3, -3.3), (-2.3, 0.6))):
        ids = [stone.vertex((x, 13.4, NORTH + z), (0, 0.5, 0.8), (0.16, 0.2, 0.34), st) for (x, z), st in ((a, (0, 0)), (b, (48, 0)))]
        stone.tri(ids[0], ids[1], stone.vertex(top, (0, 1, 0), (0.24, 0.28, 0.44), (24, 48)))
    # the shops' signs, a little off the wall
    for z, west, k in ((-1.0, 1, 0), (-11.0, 1, 1), (-1.0, 0, 2), (-11.0, 0, 3)):
        x = WEST + 0.32 if west else EAST - 0.32
        a, b = (z + 1.7, -3.4) if west else (z - 1.7, 3.4)
        stone.box((min(x, x - 0.3 if west else x + 0.3), 2.25, z - 1.8), (max(x, x - 0.3 if west else x + 0.3), 3.35, z + 1.8), own((0.05, 0.05, 0.08)), 8, "EWTBNS")
        x += 0.02 if west else -0.02
        sign.panel((x, 2.35, a), (0, 0, b), (0, 0.9, 0), 2, 1, (0, 16 * k + 15.5), 64, -15, own((1, 1, 1)))
    # the clock's face, sixteen corners, in the signs' picture's last colour
    clock = Mesh(-1)
    z = NORTH + 0.36
    ring = [clock.vertex((1.35 * math.cos(math.pi * k / 8), 10.6 + 1.35 * math.sin(math.pi * k / 8), z), (0, 0, 1), (1.0, 0.93, 0.70)) for k in range(16)]
    mid = clock.vertex((0, 10.6, z), (0, 0, 1), (1.0, 0.98, 0.85))
    for k in range(16):
        clock.tri(mid, ring[k], ring[(k + 1) % 16])
    for a, far, wide in ((math.radians(60), 1.12, 0.07), (math.radians(140), 0.75, 0.10)):
        c, s = math.cos(a), math.sin(a)
        ids = [clock.vertex((c * f - s * w, 10.6 + s * f + c * w, z + 0.05), (0, 0, 1), (0.06, 0.05, 0.10)) for f, w in ((-0.15, -wide), (far, -wide), (far, wide), (-0.15, wide))]
        clock.quad(*ids)
    return [low, up, stone, sign, clock]


# ----------------------------------------------------------------------
#  WHAT STANDS ON THE PLAZA
# ----------------------------------------------------------------------
COLUMNS = [(-3.6, 0.0), (3.6, -3.4), (-3.6, -6.8), (3.6, -10.2), (-3.6, -13.6)]
SHAFT = [(0.46, 0.0), (0.46, 0.35), (0.46, 0.35), (0.30, 0.58), (0.30, 0.58), (0.26, 3.6), (0.26, 3.6), (0.42, 3.9), (0.42, 4.15)]


def columns():
    out = []
    for x, z in COLUMNS:
        m = Mesh(STONE)
        m.lathe(x, z, SHAFT, 8, lit((0.95, 0.92, 0.88), 0.02))
        m.lathe(x, z, [(0.24, 4.15), (0.30, 4.40), (0.0, 4.75)], 6, lit((0.9, 0.8, 0.5), 0.10))
        out.append(m)
    return out


def posts():
    """The street lamps: iron, and globes that glow by themselves."""
    out = []
    iron = lit((0.42, 0.46, 0.52), 0.05)
    for x, z in POSTS:
        m = Mesh(-1)
        m.lathe(x, z, [(0.20, 0.0), (0.18, 0.25), (0.06, 0.45), (0.05, 3.05)], 5, iron)
        m.lathe(x, z, [(0.0, 3.02), (0.24, 3.17), (0.24, 3.37), (0.0, 3.54)], 7, own((1.0, 0.90, 0.62)))
        out.append(m)
    return out


def basin():
    """The fountain in the middle: a ring of stone, a stem, a bowl and a gilt ball."""
    m = Mesh(STONE)
    c = lit((0.9, 0.9, 0.95), 0.03)
    x, z = 0.0, -8.0
    m.lathe(x, z, [(1.7, 0.0), (1.7, 0.45), (1.7, 0.45), (1.45, 0.45), (1.45, 0.45), (1.40, 0.2)], 12, c, (24, 24))
    m.lathe(x, z, [(1.42, 0.30), (0.0, 0.30)], 12, own((0.10, 0.16, 0.30)))
    m.lathe(x, z, [(0.34, 0.25), (0.20, 0.6), (0.16, 1.5), (0.80, 1.85), (0.85, 1.95), (0.85, 1.95), (0.15, 1.85), (0.10, 2.3)], 8, c)
    m.lathe(x, z, [(0.0, 2.25), (0.30, 2.50), (0.22, 2.75), (0.0, 2.85)], 6, lit((1.5, 1.05, 0.4), 0.2))
    return [m]


def benches():
    m = Mesh(-1)
    wood, iron = lit((0.75, 0.42, 0.25), 0.05), lit((0.3, 0.32, 0.38), 0.03)
    for x, z in ((-7.6, 1.2), (7.6, 1.2), (-7.6, -9.0), (7.6, -9.0)):
        s = 1 if x < 0 else -1
        m.box((x - 0.25, 0.42, z - 0.9), (x + 0.25, 0.50, z + 0.9), wood)
        b = x - 0.27 * s
        m.box((b - 0.03, 0.50, z - 0.9), (b + 0.03, 0.95, z + 0.9), wood)
        for q in (z - 0.75, z + 0.65):
            m.box((x - 0.22, 0.0, q), (x + 0.22, 0.42, q + 0.1), iron, 24, "NSEW")
    return [m]


def cable():
    """The two masts and the rope the swinging lantern hangs from."""
    m = Mesh(-1)
    iron = lit((0.36, 0.40, 0.46), 0.05)
    for x in (-5.2, 5.2):
        m.lathe(x, 1.8, [(0.14, 0.0), (0.12, 0.3), (0.05, 0.4), (0.04, 4.3), (0.0, 4.4)], 5, iron)
    pts = [(-5.2 + 10.4 * k / 8, 4.25 - 0.45 * (1 - ((k - 4) / 4.0) ** 2)) for k in range(9)]
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        m.quad(*(m.vertex(p, (0, 0, 1), (0.10, 0.11, 0.15)) for p in ((xa, ya - 0.025, 1.8), (xb, yb - 0.025, 1.8), (xb, yb + 0.025, 1.8), (xa, ya + 0.025, 1.8))))
        m.quad(*(m.vertex(p, (0, 0, -1), (0.10, 0.11, 0.15)) for p in ((xb, yb - 0.025, 1.8), (xa, ya - 0.025, 1.8), (xa, ya + 0.025, 1.8), (xb, yb + 0.025, 1.8))))
    return [m]


def moon():
    m = Mesh(-1, 2)
    d, x, y, r = -58.0, -17.0, 25.0, 2.6
    ring = [m.vertex((x + r * math.cos(math.pi * k / 8), y + r * math.sin(math.pi * k / 8), d), (0, 0, 1), (0.80, 0.85, 0.95)) for k in range(16)]
    mid = m.vertex((x - 0.4, y + 0.5, d), (0, 0, 1), (1.0, 1.0, 0.98))
    for k in range(16):
        m.tri(mid, ring[k], ring[(k + 1) % 16])
    return [m]


def scaled(m):
    """(the moon stands 58 m off: 1024ths of a metre would not hold it, so it is made a quarter as large and as far)"""
    m.v = [(tuple(c / 4 for c in p), n, c_, st) for p, n, c_, st in m.v]
    return m


def turning():
    """The sign that turns: a lit box of four faces on a post. Its middle is at x 0, z 0."""
    m, p = Mesh(FACES, 3), Mesh(-1, 3)
    s, y0, y1 = 0.62, 1.55, 2.79
    for k, (a, u) in enumerate((((-s, s), (1, 0)), ((s, s), (0, -1)), ((s, -s), (-1, 0)), ((-s, -s), (0, 1)))):
        st = (32 * (k & 1) + 0.5, 32 * (k >> 1) + 31.5)
        m.panel((a[0], y0, a[1]), (u[0] * 2 * s, 0, u[1] * 2 * s), (0, y1 - y0, 0), 1, 1, st, 31, -31, own((1, 1, 1)))
    dark = own((0.10, 0.10, 0.14))
    p.box((-s - 0.06, y1, -s - 0.06), (s + 0.06, y1 + 0.10, s + 0.06), dark)
    p.box((-s - 0.06, y0 - 0.10, -s - 0.06), (s + 0.06, y0, s + 0.06), dark)
    p.lathe(0, 0, [(0.30, 0.0), (0.30, 0.08), (0.07, 0.16), (0.07, 1.5)], 6, own((0.20, 0.21, 0.27)))
    return [m, p]


def lantern():
    """It hangs from the point 0, 0, 0 down."""
    m = Mesh(-1, 4)
    m.lathe(0, 0, [(0.015, -0.9), (0.015, 0.0)], 4, own((0.08, 0.08, 0.10)))
    m.lathe(0, 0, [(0.0, -1.62), (0.16, -1.60), (0.16, -1.54), (0.27, -1.42), (0.31, -1.25), (0.27, -1.08), (0.15, -0.96)], 8,
            lambda p, n: (1.0, 0.36 + 0.25 * clip(1 - abs(p[1] + 1.25) * 3), 0.16))
    m.lathe(0, 0, [(0.17, -0.96), (0.17, -0.90), (0.0, -0.88)], 8, own((0.55, 0.36, 0.12)))
    return [m]


def walker():
    """Coat, head and umbrella, facing x; the legs are apart, for they swing."""
    m = Mesh(-1, 5)
    def cloth(c):
        return lambda p, n: [v * (0.55 + 0.45 * clip(0.5 + 0.5 * n[0] + 0.4 * n[1])) for v in c]
    m.lathe(0, 0, [(0.27, 0.62), (0.22, 1.05), (0.20, 1.35), (0.10, 1.48)], 8, cloth((0.62, 0.16, 0.18)))
    m.lathe(0, 0, [(0.0, 1.44), (0.10, 1.50), (0.12, 1.62), (0.09, 1.73), (0.0, 1.76)], 6, cloth((0.85, 0.62, 0.48)))
    m.lathe(0.18, 0.12, [(0.015, 1.05), (0.015, 2.12)], 4, own((0.25, 0.25, 0.3)))
    n = 8
    for k in range(n):                                  # the umbrella, its gores in two colours, both sides
        c = (0.95, 0.76, 0.20) if k & 1 else (0.86, 0.30, 0.16)
        a, b = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        pts = [(0.18, 2.16, 0.12)] + [(0.18 + 0.72 * math.cos(q), 1.86, 0.12 - 0.72 * math.sin(q)) for q in (a, b)]
        t = [m.vertex(p, (0, 1, 0), [v * (0.75 + 0.25 * math.cos(a)) for v in c]) for p in pts]
        m.tri(*t)
        t = [m.vertex(p, (0, -1, 0), [v * 0.42 for v in c]) for p in (pts[0], pts[2], pts[1])]
        m.tri(*t)
    leg = Mesh(-1, 6)                                   # from the hip at 0, 0, 0 down
    leg.box((-0.07, -0.66, -0.06), (0.07, 0.0, 0.06), own((0.10, 0.11, 0.18)))
    leg.box((-0.08, -0.72, -0.07), (0.17, -0.62, 0.07), own((0.16, 0.10, 0.08)))
    return [m, leg]


def scene():
    return floor() + houses() + columns() + basin() + posts() + benches() + cable() + water() + [scaled(m) for m in moon()] + turning() + lantern() + walker()


# ----------------------------------------------------------------------
#  THE PICTURES
# ----------------------------------------------------------------------
BIG = 8


def font(size):
    return ImageFont.truetype(os.path.join(HERE, "Lato-Regular.ttf"), size)


def noise(w, h, seed, blur):
    a = np.random.default_rng(seed).random((h, w))
    f = Image.fromarray((np.tile(a, (3, 3)) * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(blur))
    a = np.asarray(f, float)[h:2 * h, w:2 * w]
    return (a - a.mean()) / (a.std() + 1e-9)


def slabs(w, h, cx, cy, seed):
    """Joints of a field of slabs, every second row moved by half a slab: 0 in the joint, 1 on the stone; and each slab's number."""
    y, x = np.mgrid[0:h, 0:w]
    row = y // cy
    x2 = (x + (row & 1) * (cx // 2)) % w
    dx, dy = np.minimum(x2 % cx, cx - 1 - x2 % cx), np.minimum(y % cy, cy - 1 - y % cy)
    return np.clip(np.minimum(dx, dy) / 1.0, 0, 1), (x2 // cx) + row * 7 + seed


def grey4(a):
    """A field of 0 to 1 as I4, two texels a byte."""
    e = np.clip(a * 15 + (np.indices(a.shape).sum(0) % 2) * 0.4 - 0.2 + 0.5, 0, 15).astype(int)
    return bytes((int(r[i]) << 4) | int(r[i + 1]) for r in e for i in range(0, a.shape[1], 2))


def paving():
    joint, which = slabs(64, 64, 32, 32, 3)
    tone = np.array([0.74, 0.86, 0.80, 0.93, 0.70, 0.88, 0.79, 0.83])[which % 8]
    return np.clip((tone + 0.06 * noise(64, 64, 5, 0.8) + 0.05 * noise(64, 64, 6, 4)) * (0.45 + 0.55 * joint), 0, 1)


def stone():
    joint, which = slabs(64, 64, 32, 16, 1)
    tone = np.array([0.80, 0.90, 0.84, 0.95, 0.78])[which % 5]
    return np.clip((tone + 0.05 * noise(64, 64, 9, 1.0)) * (0.62 + 0.38 * joint), 0, 1)


def rgba16(c):
    r, g, b = (max(0, min(255, int(v))) >> 3 for v in c)
    return (r << 11) | (g << 6) | (b << 1) | 1


def indexed(img):
    """A big picture made small, 16 colours: the texels (4 bits) and the palette."""
    s = img.resize((64, 64), Image.BOX).quantize(16, method=Image.MEDIANCUT, dither=Image.NONE)
    pal = (s.getpalette() + [0] * 48)[:48]
    a = np.asarray(s)
    return bytes((int(r[i]) << 4) | int(r[i + 1]) for r in a for i in range(0, 64, 2)), [rgba16(pal[k * 3:k * 3 + 3]) for k in range(16)]


def upper():
    """Two bays, 3.25 x 3.2 m: shuttered windows, some lit."""
    im = Image.new("RGB", (64 * BIG, 64 * BIG), (58, 44, 52))
    d = ImageDraw.Draw(im)
    B = BIG
    for y in range(0, 64, 8):
        d.line((0, y * B, 64 * B, y * B), fill=(50, 38, 46), width=B // 2)
    for k, (glass, bar) in enumerate((((255, 206, 110), (120, 78, 40)), ((40, 52, 84), (26, 28, 44)))):
        x = (6 + 32 * k) * B
        d.rectangle((x - 2 * B, 12 * B, x + 22 * B, 52 * B), fill=(92, 78, 80))
        d.rectangle((x, 14 * B, x + 20 * B, 50 * B), fill=glass)
        d.rectangle((x + 9 * B, 14 * B, x + 11 * B, 50 * B), fill=bar)
        d.rectangle((x, 27 * B, x + 20 * B, 28.5 * B), fill=bar)
        d.rectangle((x - 3 * B, 52 * B, x + 23 * B, 55 * B), fill=(112, 98, 100))
        if k == 0:
            d.polygon((x, 14 * B, x + 7 * B, 14 * B, x, 40 * B), fill=(232, 150, 84))
            d.polygon((x + 20 * B, 14 * B, x + 13 * B, 14 * B, x + 20 * B, 40 * B), fill=(232, 150, 84))
    return im


def ground():
    """An arch with a lit shop window, and a dark door beside it."""
    im = Image.new("RGB", (64 * BIG, 64 * BIG), (66, 52, 56))
    d = ImageDraw.Draw(im)
    B = BIG
    for y in range(0, 64, 11):
        d.line((0, y * B, 64 * B, y * B), fill=(48, 38, 44), width=B)
    d.pieslice((3 * B, 8 * B, 41 * B, 46 * B), 180, 360, fill=(104, 88, 84))
    d.rectangle((3 * B, 27 * B, 41 * B, 64 * B), fill=(104, 88, 84))
    d.pieslice((6 * B, 11 * B, 38 * B, 43 * B), 180, 360, fill=(255, 190, 92))
    d.rectangle((6 * B, 27 * B, 38 * B, 56 * B), fill=(255, 214, 130))
    d.rectangle((6 * B, 56 * B, 38 * B, 64 * B), fill=(60, 34, 32))
    for x in (6, 16, 27, 37):
        d.rectangle((x * B, 26 * B, (x + 1.4) * B, 56 * B), fill=(74, 40, 34))
    d.rectangle((6 * B, 26 * B, 38 * B, 27.6 * B), fill=(74, 40, 34))
    for x, h, c in ((10, 8, (170, 60, 50)), (20, 12, (70, 90, 130)), (31, 9, (60, 110, 80))):
        d.ellipse((x * B, (56 - h) * B, (x + 5) * B, 56 * B), fill=c)
    d.rectangle((46 * B, 24 * B, 60 * B, 64 * B), fill=(40, 34, 46))
    d.rectangle((48 * B, 26 * B, 58 * B, 40 * B), fill=(70, 86, 120))
    return im


def signs():
    im = Image.new("RGB", (64 * BIG, 64 * BIG), (10, 8, 18))
    B = BIG
    for k, (text, c) in enumerate((("CAFE LUNA", (70, 235, 255)), ("BOOKS", (255, 150, 60)), ("CINEMA", (255, 70, 120)), ("HOTEL", (120, 255, 130)))):
        tile = Image.new("RGB", (64 * B, 16 * B), (10, 8, 18))
        d = ImageDraw.Draw(tile)
        d.rounded_rectangle((B, B, 63 * B, 15 * B), 4 * B, outline=c, width=B)
        size = 100
        while d.textlength(text, font=font(size)) > 54 * B:
            size -= 1
        d.text((32 * B, 8 * B), text, font=font(size), fill=c, anchor="mm", stroke_width=5, stroke_fill=c)
        im.paste(tile, (0, 16 * B * k))
    return im


def faces():
    im = Image.new("RGB", (64 * BIG, 64 * BIG))
    B = BIG
    for k, (text, back, c) in enumerate((("TEA", (250, 196, 60), (120, 20, 30)), ("JAZZ", (30, 90, 190), (255, 240, 190)),
                                         ("OPEN", (200, 40, 60), (255, 236, 200)), ("ZOO", (40, 150, 100), (255, 240, 120)))):
        tile = Image.new("RGB", (32 * B, 32 * B), back)
        d = ImageDraw.Draw(tile)
        d.rectangle((B, B, 31 * B, 31 * B), outline=c, width=B)
        size = 160
        while d.textlength(text, font=font(size)) > 25 * B:
            size -= 1
        d.text((16 * B, 14 * B), text, font=font(size), fill=c, anchor="mm", stroke_width=5, stroke_fill=c)
        d.rectangle((6 * B, 24 * B, 26 * B, 26 * B), fill=c)
        im.paste(tile, (32 * B * (k & 1), 32 * B * (k >> 1)))
    return im


def water_art():
    """64 x 32 texels, 2.5 x 2.5 m a half: red the ground's height, green and blue its slope across and along, 16 is flat."""
    joint, which = slabs(64, 32, 32, 32, 3)
    high = np.clip(0.90 + noise(64, 32, 21, 3.0) * 0.045 - 0.10 * (1 - joint), 0, 1)
    f = 1.6 * noise(64, 32, 23, 1.8) + 0.3 * noise(64, 32, 24, 0.8)
    sx, sz = (np.roll(f, -1, 1) - np.roll(f, 1, 1)), (np.roll(f, -1, 0) - np.roll(f, 1, 0))
    g, b = np.clip(16 + sx * 5.0, 0, 31), np.clip(16 + sz * 5.0, 0, 31)
    return b"".join(struct.pack(">H", (round(r * 31) << 11) | (int(x) << 6) | (int(y) << 1) | 1)
                    for r, x, y in zip(high.flat, g.flat, b.flat))


def glow():
    y, x = np.mgrid[0:32, 0:32]
    a = np.clip(1.0 - np.hypot(x - 15.5, y - 15.5) / 15.5, 0, 1) ** 2.2
    return bytes(0xF0 | int(round(v * 15)) for v in a.flat)


def art():
    out, pals = bytearray(grey4(paving()) + grey4(stone())), []
    for im in (upper(), ground(), signs(), faces()):
        t, p = indexed(im)
        out += t
        pals += p
    out += water_art() + glow() + struct.pack(">64H", *pals)
    return bytes(out)


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -I rf_assets.py <output folder>")
    folder = sys.argv[1]
    os.makedirs(folder, exist_ok=True)
    meshes = scene()
    head, body = bytearray(struct.pack(">I", len(meshes))), bytearray()
    at = 4 + 24 * len(meshes)
    fill = -at & 7
    for m in meshes:
        head += struct.pack(">3I2iI", at + fill + len(body), len(m.v), len(m.t), m.tex, m.group, m.shift)
        body += m.data()
    head += bytes(fill)
    with open(os.path.join(folder, "rf_scene.bin"), "wb") as f:
        f.write(head + body)
    a = art()
    with open(os.path.join(folder, "rf_art.bin"), "wb") as f:
        f.write(a)
    print("rf_scene.bin: %d meshes, %d vertices, %d triangles, %d bytes, the largest %d; rf_art.bin: %d bytes"
          % (len(meshes), sum(len(m.v) for m in meshes), sum(len(m.t) for m in meshes), len(head) + len(body), max(len(m.data()) for m in meshes), len(a)))


if __name__ == "__main__":
    main()

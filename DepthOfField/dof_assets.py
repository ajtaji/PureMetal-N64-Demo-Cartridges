#!/usr/bin/env python3
"""dof_assets.py - the depth of field demo's meshes and textures, all made here (Python with numpy and Pillow).

    python -I dof_assets.py <output folder>

  dof_scene.bin   how many meshes and how many things on the table (32 bits each); for each mesh where it starts in the file, its
                  vertices, its triangles and its position shift (four of 32 bits); for each thing its first mesh, x and z in units,
                  its turn in degrees and its kind (0 a piece by the two near lanterns, 1 one by the two far ones, 2 and 3 a lantern;
                  five of 32 bits). A piece has three meshes one after the other: for near, for farther and for far away.
                  A mesh is its vertices of 20 bytes (x y z times 2^shift, the normal in 32767ths, all 16 bits; the colour
                  00 RR GG BB; S and T in 32nds of a texel) and its triangles of three 16-bit numbers, filled up to 8 bytes
  dof_tex.bin     two by two squares of the table, 64 x 64 texels of 4 bits, then their palette, 16 colours RGBA 5-5-5-1, then
                  32 bytes of nothing, then the shadow, 32 x 32 texels IA 8-8
All big-endian.

The measure: a square of the board is 64 units wide. Below everything is in squares; the files are in units.
"""
import math
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageFilter

UNIT = 64.0
SHIFT = 7


def clip(v):
    return max(0.0, min(1.0, v))


class Mesh:
    """Vertices and counter-clockwise triangles whose three vertices lie within the 32 the RSP holds at once."""

    def __init__(self, shift=SHIFT):
        self.v, self.t, self.shift = [], [], shift

    def vertex(self, p, n=(0, 1, 0), c=(255, 255, 255), st=(0, 0)):
        self.v.append((p, n, c, st))
        return len(self.v) - 1

    def tri(self, a, b, c):
        lo = min(a, b, c) & ~3
        assert max(a, b, c) - lo < 32, (a, b, c)
        self.t.append((a, b, c))

    def quad(self, a, b, c, d):
        self.tri(a, b, c)
        self.tri(a, c, d)

    def lathe(self, profile, slices, colour):
        """A profile of (radius, height) turned round the Y axis. A point given twice makes an edge; None starts a new part."""
        pts = profile
        n = len(pts)
        normals = []
        for i in range(n):
            a = pts[i - 1] if i > 0 and pts[i - 1] != pts[i] else pts[i]
            b = pts[i + 1] if i + 1 < n and pts[i + 1] != pts[i] else pts[i]
            dr, dy = b[0] - a[0], b[1] - a[1]
            q = math.hypot(dr, dy) or 1.0
            normals.append((dy / q, -dr / q))
        while len(self.v) & 3:
            self.vertex((0, 0, 0))
        base = len(self.v)
        for (r, y), (nr, ny) in zip(pts, normals):
            for k in range(slices):
                a = 2 * math.pi * k / slices
                c = colour(r, y, ny) if callable(colour) else colour
                self.vertex((r * math.cos(a), y, -r * math.sin(a)), (nr * math.cos(a), ny, -nr * math.sin(a)), c)
        for i in range(n - 1):
            if pts[i] == pts[i + 1]:
                continue
            for k in range(slices):
                a, b = base + i * slices + k, base + i * slices + (k + 1) % slices
                c, d = b + slices, a + slices
                if pts[i][0] > 1e-4:
                    self.tri(a, b, c)
                if pts[i + 1][0] > 1e-4:
                    self.tri(a, c, d)

    def data(self):
        out = bytearray()
        s = UNIT * (1 << self.shift)
        for p, n, c, st in self.v:
            q = math.sqrt(sum(x * x for x in n)) or 1.0
            out += struct.pack(">6h", *(max(-32767, min(32767, round(x * s))) for x in p), *(round(x / q * 32767) for x in n))
            out += struct.pack(">4B2h", 0, *(max(0, min(255, int(x))) for x in c), *(round(x * 32) for x in st))
        for t in self.t:
            out += struct.pack(">3H", *t)
        while len(out) & 7:
            out.append(0)
        return out


def box(m, lo, hi, colour):
    """A box, each face with its own four vertices and normal. colour(p, n) or a colour."""
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    for n, ps in (((0, 0, 1), ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))),
                  ((0, 0, -1), ((x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0))),
                  ((1, 0, 0), ((x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1))),
                  ((-1, 0, 0), ((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0))),
                  ((0, 1, 0), ((x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)))):
        m.quad(*(m.vertex(p, n, colour(p, n) if callable(colour) else colour) for p in ps))


# ----------------------------------------------------------------------
#  THE PIECES
# ----------------------------------------------------------------------
def ball(r, y, steps, first=1):
    """The upper points of a ball's profile round (0, y), from its foot to its top."""
    return [(r * math.sin(math.pi * k / steps), y - r * math.cos(math.pi * k / steps)) for k in range(first, steps)] + [(0.0, y + r)]


def shaded(colour):
    """A piece's colour, darker towards its foot, where less light comes."""
    return lambda r, y, ny: tuple(c * (0.45 + 0.55 * clip(y / 0.6)) for c in colour)


def fewer(profile, much):
    """The profile without the points that lie within much of the line between their neighbours."""
    def cut(p):
        if len(p) < 3:
            return p
        (ax, ay), (bx, by) = p[0], p[-1]
        q = math.hypot(bx - ax, by - ay) or 1e-9
        d = [abs((bx - ax) * (y - ay) - (x - ax) * (by - ay)) / q for x, y in p]
        k = max(range(1, len(p) - 1), key=lambda i: d[i])
        return cut(p[:k + 1])[:-1] + cut(p[k:]) if d[k] > much else [p[0], p[-1]]
    if not much:
        return profile
    once = [p for i, p in enumerate(profile) if i == 0 or p != profile[i - 1]]
    return cut(once)


# a piece's three levels of detail: the sides, and how much of its profile may go
LEVELS = [(12, 0.0), (8, 0.018), (6, 0.05)]

FOOT = [(0.43, 0.0), (0.43, 0.13), (0.43, 0.13), (0.36, 0.20), (0.33, 0.30), (0.33, 0.30)]


def pawn(colour, slices, much):
    m = Mesh()
    m.lathe(fewer(FOOT + [(0.20, 0.42), (0.14, 0.66), (0.13, 0.86), (0.25, 0.93), (0.25, 0.99), (0.12, 1.03)]
            + ball(0.26, 1.24, 8, 2), much), slices, shaded(colour))
    return m


def rook(colour, slices, much):
    m = Mesh()
    m.lathe(fewer(FOOT + [(0.25, 0.42), (0.21, 0.80), (0.21, 1.12), (0.31, 1.24), (0.33, 1.42), (0.33, 1.42), (0.23, 1.42), (0.23, 1.42),
                    (0.20, 1.34), (0.0, 1.34)], much), slices, shaded(colour))
    for k in range(6 if slices > 6 else 0):                                # the battlements
        a = math.pi / 3 * k
        ca, sa = math.cos(a), math.sin(a)
        t = Mesh()
        box(t, (0.215, 1.40, -0.09), (0.325, 1.58, 0.09), colour)
        base = len(m.v)
        for (x, y, z), (nx, ny, nz), c, st in t.v:
            m.vertex((x * ca + z * sa, y, -x * sa + z * ca), (nx * ca + nz * sa, ny, -nx * sa + nz * ca), c, st)
        for tr in t.t:
            m.tri(*(base + i for i in tr))
    return m


def bishop(colour, slices, much):
    m = Mesh()
    m.lathe(fewer(FOOT + [(0.21, 0.44), (0.14, 0.80), (0.13, 1.20), (0.26, 1.28), (0.26, 1.35), (0.13, 1.40), (0.22, 1.54), (0.245, 1.70),
                    (0.20, 1.90), (0.10, 2.06), (0.05, 2.10)] + ball(0.085, 2.17, 5, 2), much), slices, shaded(colour))
    return m


def queen(colour, slices, much):
    m = Mesh()
    m.lathe(fewer(FOOT + [(0.24, 0.46), (0.16, 0.90), (0.14, 1.45), (0.28, 1.54), (0.28, 1.62), (0.15, 1.68), (0.20, 1.90), (0.33, 2.22),
                    (0.33, 2.22), (0.25, 2.20), (0.17, 2.30)] + ball(0.11, 2.42, 5, 2), much), slices, shaded(colour))
    return m


def king(colour, slices, much):
    m = Mesh()
    m.lathe(fewer(FOOT + [(0.26, 0.46), (0.18, 0.92), (0.16, 1.55), (0.30, 1.64), (0.30, 1.72), (0.17, 1.78), (0.22, 2.02), (0.30, 2.32),
                    (0.30, 2.32), (0.18, 2.42), (0.0, 2.46)], much), slices, shaded(colour))
    box(m, (-0.045, 2.42, -0.045), (0.045, 2.86, 0.045), colour)
    box(m, (-0.15, 2.60, -0.045), (0.15, 2.70, 0.045), colour)
    return m


HORSE = [(0.27, 0.30), (0.24, 0.56), (0.10, 0.84), (0.17, 1.00), (0.40, 0.92), (0.51, 1.03), (0.48, 1.20), (0.27, 1.45), (0.12, 1.62),
         (0.06, 1.86), (-0.07, 1.64), (-0.28, 1.47), (-0.39, 1.12), (-0.36, 0.72), (-0.27, 0.30)]


def ears(poly):
    """A simple polygon, counter-clockwise, cut into triangles."""
    def area(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    left, out = list(range(len(poly))), []
    while len(left) > 3:
        for k in range(len(left)):
            i, j, n = left[k - 1], left[k], left[(k + 1) % len(left)]
            a, b, c = poly[i], poly[j], poly[n]
            if area(a, b, c) <= 1e-9:
                continue
            if any(area(a, b, poly[q]) >= 0 and area(b, c, poly[q]) >= 0 and area(c, a, poly[q]) >= 0
                   for q in left if q not in (i, j, n)):
                continue
            out.append((i, j, n))
            left.remove(j)
            break
        else:
            raise SystemExit("dof_assets: the horse's outline is not a simple one")
    return out + [tuple(left)]


def knight(colour, slices, much):
    """A foot as the others' and a horse's head cut out of a board, its edges taken off."""
    m = Mesh()
    m.lathe(fewer(FOOT + [(0.30, 0.36), (0.0, 0.40)], much), slices, shaded(colour))
    n = len(HORSE)
    cx, cy = 0.02, 1.0
    inner = [(cx + (x - cx) * 0.80, cy + (y - cy) * 0.88) for x, y in HORSE]
    out = []
    for k in range(n):
        ax, ay = HORSE[k - 1]
        bx, by = HORSE[(k + 1) % n]
        q = math.hypot(bx - ax, by - ay)
        out.append(((by - ay) / q, -(bx - ax) / q))
    tone = shaded(colour)
    for side in (1, -1):
        while len(m.v) & 3:
            m.vertex((0, 0, 0))
        base = len(m.v)
        for (x, y) in inner:
            m.vertex((x, y, side * 0.19), (0, 0, side), tone(0, y, 0))
        for a, b, c in ears(inner):
            m.tri(*((base + a, base + b, base + c) if side > 0 else (base + a, base + c, base + b)))
    rings = ((inner, 0.19, 0.6), (HORSE, 0.11, 0.25), (HORSE, -0.11, -0.25), (inner, -0.19, -0.6))
    if slices == 6:                                                        # far away the edges stay sharp
        rings = (rings[0], rings[3])
    for (pa, za, na), (pb, zb, nb) in zip(rings, rings[1:]):
        for k in range(n):
            j = (k + 1) % n
            ids = []
            for p, z, nz, i in ((pa, za, na, k), (pb, zb, nb, k), (pb, zb, nb, j), (pa, za, na, j)):
                ids.append(m.vertex((p[i][0], p[i][1], z), (out[i][0], out[i][1], nz), tone(0, p[i][1], 0)))
            m.quad(*ids)
    return m


# ----------------------------------------------------------------------
#  THE TABLE, THE LANTERNS, THE HALL
# ----------------------------------------------------------------------
TABLE = 32                                              # its length in squares, from z = 4 away from the viewer
LANTERNS = [(-3.0, -3.0), (3.0, -9.5), (-3.0, -16.5), (3.0, -24.0)]
WARM = (1.0, 0.72, 0.38)


def lantern_frame():
    m = Mesh()
    iron = (120, 104, 84)
    box(m, (-0.55, 0.0, -0.55), (0.55, 0.16, 0.55), iron)
    for x in (-0.44, 0.44):
        for z in (-0.44, 0.44):
            box(m, (x - 0.05, 0.16, z - 0.05), (x + 0.05, 1.62, z + 0.05), iron)
    box(m, (-0.55, 1.62, -0.55), (0.55, 1.72, 0.55), iron)
    for k in range(4):                                  # the roof
        a = math.pi / 2 * k
        ca, sa = round(math.cos(a)), round(math.sin(a))
        ids = []
        for x, y, z in ((-0.55, 1.72, 0.55), (0.55, 1.72, 0.55), (0.12, 2.10, 0.12), (-0.12, 2.10, 0.12)):
            ids.append(m.vertex((x * ca + z * sa, y, -x * sa + z * ca), (0.66 * sa, 0.75, 0.66 * ca), iron))
        m.quad(*ids)
    box(m, (-0.12, 2.10, -0.12), (0.12, 2.24, 0.12), iron)
    return m


def lantern_glass():
    """What glows: not lit, its own colours."""
    m = Mesh()

    def glow(p, n):
        t = clip(1.0 - abs(p[1] - 0.75) / 0.95)
        return (255, 130 + 120 * t, 40 + 150 * t * t)
    for y0, y1 in ((0.16, 0.75), (0.75, 1.62)):
        box(m, (-0.36, y0, -0.36), (0.36, y1, 0.36), glow)
    return m


MOST = 1.1                                              # the light at which a square has its texture's full colour


def light_at(p, n):
    """The lanterns' light on the table at p, red, green, blue, as a colour the texture is multiplied by."""
    out = [0.15, 0.17, 0.27]
    for x, z in LANTERNS:
        d = (x - p[0], 0.95 - p[1], z - p[2])
        q = math.sqrt(sum(v * v for v in d))
        much = 2.6 * max(0.0, sum(a * b for a, b in zip(d, n)) / q + 0.10) / (1.0 + (q / 1.9) ** 2)
        for k in range(3):
            out[k] += much * WARM[k]
    return tuple(255 * min(1.0, v / MOST) for v in out)


NEAR_END = -6                                           # nearer than this a square is a square, farther four are one


def table():
    """The table. Wherever two of its parts meet, both have the same corner points: a corner in the middle of a neighbour's edge
    would leave single pixels open between them."""
    m = Mesh(4)
    top = (0, 1, 0)

    def flat(x0, x1, z0, z1, s1, t1, s0=0, t0=0, tint=(1, 1, 1)):
        ids = []
        for p, st in (((x0, 0, z0), (s0, t1)), ((x1, 0, z0), (s1, t1)), ((x1, 0, z1), (s1, t0)), ((x0, 0, z1), (s0, t0))):
            ids.append(m.vertex(p, top, tuple(a * b for a, b in zip(light_at(p, top), tint)), st))
        m.quad(*ids)
    for z in range(4, NEAR_END, -1):
        for x in range(-4, 4):
            s0, t0 = 32 * (x & 1), 32 * (z & 1)
            flat(x, x + 1, z, z - 1, s0 + 32, t0 + 32, s0, t0)
    end = 4 - TABLE
    for z in range(NEAR_END, end, -2):
        for x in range(-4, 4, 2):
            if z < NEAR_END:
                flat(x, x + 2, z, z - 2, 64, 64)
                continue
            a, b, c, d, e = (m.vertex(p, top, light_at(p, top), st) for p, st in      # the first row: the small squares' corners too
                             (((x, 0, z), (0, 64)), ((x + 1, 0, z), (32, 64)), ((x + 2, 0, z), (64, 64)),
                              ((x + 2, 0, z - 2), (64, 0)), ((x, 0, z - 2), (0, 0))))
            m.tri(a, b, e)
            m.tri(b, c, d)
            m.tri(b, d, e)
    # the rim: the strip inside a light square, darkened
    wood = (0.62, 0.40, 0.28)
    rows = list(range(4, NEAR_END, -1)) + list(range(NEAR_END, end + 1, -2))
    for z0, z1 in zip(rows, rows[1:] + [end]):
        for x0, x1 in ((-4.6, -4), (4, 4.6)):
            flat(x0, x1, z0, z1, 24, 30, 4, 2, wood)
    across = (-4.6, -4, -2, 0, 2, 4, 4.6)
    for x0, x1 in zip(across, across[1:]):
        flat(x0, x1, end, end - 0.6, 16 + 14 * x1 / 4.6, 14, 16 + 14 * x0 / 4.6, 2, wood)
    return m


def disc(m, x, y, z, r, colour):
    ring = [m.vertex((x + r * math.cos(math.pi / 3 * k), y + r * math.sin(math.pi / 3 * k), z), c=colour) for k in range(6)]
    for k in range(1, 5):
        m.tri(ring[0], ring[k], ring[k + 1])


WALL = -58.0                                            # where the wall stands


def wall():
    """The dark wall behind the table, a mesh of its own: it is drawn first. It is so wide that its triangles are clipped, and the
    library draws a mesh's clipped triangles after its others: in one mesh with the windows it would cover them."""
    m = Mesh(2)

    def tone(x, y):
        return tuple(a + (b - a) * clip((y + 10) / 36) if y > -20 else a * 0.4 for a, b in zip((52, 30, 26), (16, 24, 56)))
    rows = (-60, -10, 4, 26)
    for a, b in zip(rows, rows[1:]):
        m.quad(*(m.vertex(p, c=tone(p[0], p[1])) for p in ((-75, a, WALL), (75, a, WALL), (75, b, WALL), (-75, b, WALL))))
    return m


def hall():
    """Before the wall: tall windows and strings of small lamps. Not lit."""
    m = Mesh(2)
    z = WALL
    for x in (-40.5, -27, -13.5, 0, 13.5, 27, 40.5):                 # the windows: moonlight in panes
        for i in range(2):
            for j in range(4):
                a, b = x - 2.5 + 2.6 * i, 2 + 3.4 * j
                c = [(70, 104, 170), (96, 132, 196), (120, 156, 214), (140, 176, 228)][j]
                m.quad(*(m.vertex(p, c=c) for p in ((a, b, z + 0.5), (a + 2.2, b, z + 0.5), (a + 2.2, b + 3.0, z + 0.5), (a, b + 3.0, z + 0.5))))
    lamps = ((255, 206, 96), (255, 120, 60), (255, 236, 170), (120, 220, 255), (255, 90, 110), (150, 255, 170))
    for s, (y, dz) in enumerate(((13.5, -44.0), (8.0, -50.0), (17.0, -52.0))):
        for k in range(11):
            x = (k - 5) * 5.0 + 1.7 * s
            sag = 3.0 * (1 - ((x / 5.0) % 5 - 2.5) ** 2 / 6.25)
            disc(m, x, y - sag, dz, 0.62, lamps[(k * 5 + s * 2) % 6])
    return m


# ----------------------------------------------------------------------
#  WHAT STANDS WHERE
# ----------------------------------------------------------------------
IVORY, RED = (238, 216, 176), (150, 40, 34)
KINDS = [pawn, rook, knight, bishop, queen, king]
# the kind, the colour (0 ivory, 1 red), the square's column (0 - 7) and z of its middle, the turn in degrees
PIECES = [(2, 0, 4.9, 0.4, 150), (0, 1, 2.6, -1.6, 0), (5, 1, 5.5, -4.5, 0), (3, 0, 3.4, -5.5, 0), (1, 1, 1.5, -7.5, 15),
          (4, 0, 4.5, -8.5, 0), (0, 0, 2.5, -10.5, 0), (2, 1, 4.5, -12.5, 205), (3, 1, 2.5, -14.5, 0), (5, 0, 5.4, -15.5, 0),
          (0, 1, 3.5, -18.5, 0), (1, 0, 5.5, -20.5, 0), (4, 1, 3.5, -22.5, 0), (2, 0, 1.6, -24.0, 330), (0, 0, 5.0, -26.0, 0)]


def shadows():
    """Under each thing a soft dark spot, drawn over the table; longer on the side away from the nearest lantern."""
    m = Mesh(4)
    spots = [(c - 4, z, 0.62) for _, _, c, z, _ in PIECES] + [(x, z, 0.85) for x, z in LANTERNS]
    for x, z, r in spots:
        dx = dz = 0.0
        near = min(((x - a) ** 2 + (z - b) ** 2, a, b) for a, b in LANTERNS)
        if near[0] > 0.01:
            q = math.sqrt(near[0])
            dx, dz = (x - near[1]) / q, (z - near[2]) / q
        else:
            dz = -1.0
        # along (dx, dz) from -r to r + 0.9, across from -r to r
        ids = []
        long = r + (0.9 if near[0] > 0.01 else 0.0)
        for a, b, st in ((-r, -r, (0, 0)), (-r, r, (31, 0)), (long, r, (31, 31)), (long, -r, (0, 31))):
            ids.append(m.vertex((x + a * dx + b * dz, 0.0, z + a * dz - b * dx), c=(255, 255, 255), st=st))
        m.quad(*ids)
        p = [m.v[i][0] for i in ids]
        up = (p[1][2] - p[0][2]) * (p[2][0] - p[0][0]) - (p[1][0] - p[0][0]) * (p[2][2] - p[0][2])
        if up < 0:
            m.t[-2:] = [(a, c, b) for a, b, c in m.t[-2:]]
    return m


def rgba16(c):
    r, g, b = (max(0, min(255, int(v))) >> 3 for v in c)
    return struct.pack(">H", (r << 11) | (g << 6) | (b << 1) | 1)


def textures():
    rng = np.random.default_rng(1981)
    noise = Image.fromarray((np.tile(rng.random((64, 64)), (3, 3)) * 255).astype("uint8"))
    a = np.asarray(noise.filter(ImageFilter.BoxBlur(1)), float)
    a = np.stack([np.roll(a, k, 1) for k in range(-6, 7)]).mean(0)[64:128, 64:128]     # fibres along the table's width
    a = (a - a.mean()) / a.std()
    g = np.clip(1.0 + 0.10 * a, 0.72, 1.18)
    for k in (0, 32):                                   # the gaps between the squares
        g[k, :] *= 0.7
        g[:, k] *= 0.7
    light = (np.indices((64, 64)) // 32).sum(0) & 1
    tone = np.clip((g - 0.60) / 0.60 * 7.99, 0, 7).astype(int)
    index = tone + 8 * light
    palette = b"".join(rgba16([v * (0.60 + 0.60 * (k + 0.5) / 8) for v in base])
                       for base in ((122, 68, 44), (246, 220, 172)) for k in range(8))
    board = bytes((int(row[i]) << 4) | int(row[i + 1]) for row in index for i in range(0, 64, 2))
    y, x = np.mgrid[0:32, 0:32]
    d = np.hypot((x - 15.5) / 15.0, (y - 15.5) / 15.0)
    al = np.clip(1.0 - d, 0, 1) ** 0.9 * 1.5
    spot = b"".join(bytes((0, int(min(0.72, v) * 255))) for v in al.flat)
    return board + palette + bytes(32) + spot


def build():
    """The meshes, the things (first mesh, x, z, turn, kind)."""
    meshes, index, things = [table(), shadows(), wall(), hall(), lantern_frame(), lantern_glass()], {}, []
    for kind, red, col, z, turn in PIECES:
        if (kind, red) not in index:
            index[kind, red] = len(meshes)
            meshes += [KINDS[kind](RED if red else IVORY, *level) for level in LEVELS]
        things.append((index[kind, red], col - 4, z, turn, 0 if z > -12.0 else 1))
    for k, (x, z) in enumerate(LANTERNS):
        things.append((4, x, z, 0, 2 + (k >> 1)))
    return meshes, things


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -I dof_assets.py <output folder>")
    folder = sys.argv[1]
    os.makedirs(folder, exist_ok=True)
    meshes, things = build()
    head, body = bytearray(struct.pack(">2I", len(meshes), len(things))), bytearray()
    at = 8 + 16 * len(meshes) + 20 * len(things)
    fill = -at & 7
    for m in meshes:
        head += struct.pack(">4I", at + fill + len(body), len(m.v), len(m.t), m.shift)
        body += m.data()
    for k, x, z, turn, kind in things:
        head += struct.pack(">5i", k, round(x * UNIT), round(z * UNIT), turn, kind)
    head += bytes(fill)
    with open(os.path.join(folder, "dof_scene.bin"), "wb") as f:
        f.write(head + body)
    with open(os.path.join(folder, "dof_tex.bin"), "wb") as f:
        f.write(textures())
    print("dof_scene.bin: %d meshes, %d vertices, %d triangles, %d bytes; %d things"
          % (len(meshes), sum(len(m.v) for m in meshes), sum(len(m.t) for m in meshes), len(head) + len(body), len(things)))


if __name__ == "__main__":
    main()

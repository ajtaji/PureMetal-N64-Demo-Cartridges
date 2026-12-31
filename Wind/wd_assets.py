#!/usr/bin/env python3
"""wd_assets.py - what the wind demo reads from the cartridge, made from rules: nothing is downloaded, nothing is drawn by hand.

    python -I wd_assets.py OUTDIR

  wd_field.bin   what the RSP's own programs read:
      +0      the mask of the wind's field, 51 rows of 256 bytes, its row -1 first (wd_ids.pmi)
      +13056  the ground under the grass: 48 x 48 cells of 8 bytes (wd_grass.n64rsp)
      +31488  the blades' block, 2,432 bytes: the words that never change, the pattern of 48 blades; the parameters are the CPU's
      +33920  the ground's texture, 32 x 32 bytes, repeats both ways
  wd_scene.bin   the meshes: a word, how many; for each 16 bytes: vertices, triangles, where they begin, 0;
      a vertex is 16 bytes: x, y, z (256ths), s, t (32nds of a texel), 0, $00RRGGBB; a triangle three halves
  wd_leaves.bin  +0 a leaf's picture, 16 x 16 x 8 (light and alpha); +256 the 256 leaves at the start, 96 bytes for eight
      (wd_leaves.n64rsp); +3328 the block of the leaves' command, 176 bytes; the eye's numbers in it are the CPU's
and, beside this file, wd_scene.pmi: where the things stand
It also reads wind.n64 and stops the build when a text of it does not fit its place, with the font's own widths, or a file its room.
"""
import math
import os
import re
import struct
import sys

import numpy as np
from PIL import ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
N = 48
STEP = 3                                            # the ground's lattice under the field
TEXELS = 8                                          # texels of the ground's texture a unit
HAZE = np.array([176, 196, 206.0])
# what stands in the wind: x, z, the radius the wind sees, what it is
RING = [(27 + 6.2 * math.cos(math.radians(a)), 21 + 6.2 * math.sin(math.radians(a))) for a in (8, 62, 104, 158, 205, 262, 318)]
THINGS = [(x, z, 0.95, "stone") for x, z in RING] + [(13.0, 34.0, 1.0, "tree"), (38.0, 34.0, 1.9, "mill")]


def smooth_noise(x, z, seed, size):
    """smooth noise, 0 to 1, a lattice of random numbers size units wide"""
    g = np.random.default_rng(seed).random((64, 64))
    x = np.asarray(x, float) / size
    z = np.asarray(z, float) / size
    i, j = np.floor(x).astype(int), np.floor(z).astype(int)
    f, h = x - i, z - j
    f, h = f * f * (3 - 2 * f), h * h * (3 - 2 * h)
    a = g[j & 63, i & 63] * (1 - f) + g[j & 63, (i + 1) & 63] * f
    b = g[(j + 1) & 63, i & 63] * (1 - f) + g[(j + 1) & 63, (i + 1) & 63] * f
    return a * (1 - h) + b * h


def height(x, z):
    """the hill with its waves; farther out rolling land that rises towards the horizon"""
    x, z = np.asarray(x, float), np.asarray(z, float)
    hill = 3.0 * np.exp(-((x - 27) ** 2 + (z - 21) ** 2) / (2 * 12.0 ** 2))
    waves = 0.28 * np.sin(x * 0.31 + 1) * np.cos(z * 0.27) + 0.10 * np.sin(x * 0.6 + z * 0.5)
    out = np.maximum(np.maximum(-x, x - 48), np.maximum(-z, z - 48))
    out = np.clip(out, 0, None)
    far = np.clip(out / 50.0, 0, 1)
    land = 14.0 * far ** 1.5 * smooth_noise(x + 200, z + 200, 3, 34.0) - 2.2 * np.sin(np.clip(out / 26, 0, 1) * math.pi)
    return hill + waves * (1 - far) + land


def lattice(x, z):
    """the height of the ground's mesh at a whole place inside the field"""
    x0, z0 = x // STEP * STEP, z // STEP * STEP
    fx, fz = (x - x0) / STEP, (z - z0) / STEP
    a, b, c, d = height(x0, z0), height(x0, z0 + STEP), height(x0 + STEP, z0 + STEP), height(x0 + STEP, z0)
    if fz >= fx:                                    # the triangle a b c, else a c d: LpmMeshQuad's two
        return a + (b - a) * (fz - fx) + (c - a) * fx if fz > fx else a + (c - a) * fx
    return a + (c - a) * fz + (d - a) * (fx - fz)


def solid():
    x, z = np.meshgrid(np.arange(N), np.arange(N))
    s = np.zeros((N, N), bool)
    for tx, tz, r, _ in THINGS:
        s |= (x - tx) ** 2 + (z - tz) ** 2 < r * r + 0.35
    return s


def mask():
    s = solid()
    p = np.pad(s, 1)
    walls = p[1:-1, :-2].astype(int) + p[1:-1, 2:] + p[:-2, 1:-1] + p[2:, 1:-1]
    air = np.where(s, 0, 64)
    air[0] = air[-1] = 0
    air[:, 0] = air[:, -1] = 0
    out = np.zeros((51, 256), np.uint8)
    out[1:49, 0:48] = np.where(s | (air == 0), 0, walls * 64)
    out[1:49, 64:112] = air
    out[1:49, 144:240] = np.repeat(np.where(s, 255, 0), 2, axis=1)
    return out.tobytes()


def tone(x, z):
    """how light the grass is by nature, -1 to 1: large patches and small ones"""
    return np.clip(1.5 * (smooth_noise(x + 100, z + 100, 11, 9.0) - 0.5) + 0.9 * (smooth_noise(x + 100, z + 100, 12, 3.0) - 0.5), -1, 1)


def ground():
    s = solid()
    out = bytearray()
    for z in range(N):
        for x in range(N):
            h = lattice(x, z)
            a, b = lattice(min(x + 1, N), z) - h, lattice(x, min(z + 1, N)) - h
            bare = z == N - 1 or x == N - 1 or s[z:z + 2, x:x + 2].any()
            out += struct.pack(">hhhBb", round(h * 1024), round(a * 1024), round(b * 1024), 0 if bare else 96, int(round(float(tone(x + .5, z + .5)) * 26)))
    return bytes(out)


def blades():
    """the words of 16 shaded triangles that never change, then 6 groups of 8 blades: any number of groups covers the patch evenly"""
    rng = np.random.default_rng(5)
    out = bytearray(2432)
    for k in range(16):
        struct.pack_into(">H", out, k * 96, 0x0C80)
        struct.pack_into(">H", out, k * 96 + 38, 255)
    for g in range(6):
        v = np.zeros((7, 8))
        for i in range(8):
            fx, fz = (i % 4 + rng.random()) / 4, (i // 4 + rng.random()) / 2
            if g & 1:
                fx, fz = fz, fx
            v[:, i] = [fx * 65535, fz * 65535, 0.5 * rng.uniform(.68, 1.3) * 1024, rng.uniform(-.22, .22) * 32768, rng.uniform(-.22, .22) * 32768,
                       rng.uniform(-32768, 32767), rng.uniform(-.25, .25) * 32768]
        out[1536 + g * 112:1536 + (g + 1) * 112] = np.round(v).astype(int).astype(">i4").reshape(-1, 1).view(np.uint8).reshape(-1, 4)[:, 2:].tobytes()
    return bytes(out)


def leaves():
    y, x = np.mgrid[0:16, 0:16] + .5 - 8
    u, v = (x + y) / 11.3, (y - x) / 11.3           # along the leaf, across it; it lies on the diagonal
    r = 0.62 * np.clip(1 - np.abs(u) ** 1.7, 0, None) * (1 - .25 * u)
    shape = np.abs(v) < r
    light = np.where(np.abs(v) < .07, 9, np.where((np.abs(np.abs(v) - ((u + 5) * 2.2 % 1) * .45) < .05), 11, 14))
    out = bytearray(((light << 4) | np.where(shape, 15, 0)).astype(np.uint8).tobytes())
    rng = np.random.default_rng(41)
    for _ in range(32):
        g = np.stack([rng.integers(-24000, 24000, 8), rng.integers(-24000, 24000, 8), rng.integers(0, 2600, 8), rng.integers(-32768, 32767, 8),
                      rng.integers(-32768, 32767, 8), np.zeros(8, int)])
        out += g.astype(">i2").tobytes()
    word = [1, 2, 850, -26, 24064, -24064, 7168, 32767] + [0] * 24
    word += [0, 0, 0, 831, 640, 480, 307, 20480, 87, 257, 40, 14, 1500, 20, 6, 16384, 4096, 9421, 40, 6000, 300, 22937, 9830, 3]
    out += struct.pack(">56h", *word)
    side = [(224, 140, 40), (206, 96, 36), (232, 178, 62), (190, 74, 34), (150, 132, 44), (214, 120, 30), (238, 196, 90), (170, 84, 40)]
    for k in (1.0, .62):
        for c in side:
            out += bytes([int(q * k) for q in c] + [255])
    return bytes(out)


def ground_texture():
    """short grass seen from above: strokes, soft enough to stay quiet far away"""
    rng = np.random.default_rng(21)
    t = np.zeros((32, 32))
    for _ in range(150):
        x, y, v = rng.integers(0, 32), rng.integers(0, 32), rng.uniform(.3, 1)
        for k in range(rng.integers(2, 6)):
            t[(y + k) % 32, (x + (k >> 1) * rng.integers(0, 2)) % 32] += v
    t = sum(np.roll(np.roll(t, a, 0), b, 1) * w for a, b, w in ((0, 0, 1), (1, 0, .5), (-1, 0, .5), (0, 1, .5), (0, -1, .5)))
    t = (t - t.mean()) / t.std()
    return np.clip(196 + 30 * t, 110, 255).astype(np.uint8).tobytes()


# ---------------------------------------------------------------------- the meshes
SUN = np.array([-0.45, 0.62, 0.64])
SUN = SUN / np.linalg.norm(SUN)


class Mesh:
    def __init__(self):
        self.v, self.t = [], []

    def vertex(self, x, y, z, rgb, s=0.0, t=0.0):
        self.v.append((x, y, z, s, t, tuple(int(round(min(255, max(0, c)))) for c in rgb)))
        return len(self.v) - 1

    def quad(self, a, b, c, d):
        self.t += [(a, b, c), (a, c, d)]

    def data(self):
        out = bytearray()
        for x, y, z, s, t, c in self.v:
            out += struct.pack(">6hI", round(x * 256), round(y * 256), round(z * 256), round(s * 32), round(t * 32), 0, c[0] << 16 | c[1] << 8 | c[2])
        for t in self.t:
            assert max(t) - min(t) < 32
            out += struct.pack(">3h", *t)
        return bytes(out + b"\0" * (-len(out) % 16))


def slope_light(x, z):
    e = .5
    n = np.array([height(x - e, z) - height(x + e, z), 2 * e, height(x, z - e) - height(x, z + e)])
    return float(np.clip((n / np.linalg.norm(n)) @ SUN, 0, 1))


def land():
    """the ground: a lattice of 3 units under the field, wider and wider outside, cut into pieces of 5 x 5"""
    c = [-96, -66, -42, -24, -10] + list(range(0, 49, STEP)) + [58, 74, 98, 127]
    out = []
    for j in range(0, len(c) - 1, 5):
        for i in range(0, len(c) - 1, 5):
            m = Mesh()
            xs, zs = c[i:i + 6], c[j:j + 6]
            for z in zs:
                for x in xs:
                    k = 0.62 + 0.55 * slope_light(x, z) + 0.16 * float(tone(x, z))
                    m.vertex(x, float(height(x, z)), z, np.array([40, 64, 24.0]) * k, x * TEXELS, z * TEXELS)
            w = len(xs)
            for b in range(len(zs) - 1):
                for a in range(w - 1):
                    m.quad(b * w + a, (b + 1) * w + a, (b + 1) * w + a + 1, b * w + a + 1)
            out.append((m, (xs[0], zs[0])))
    return out


def stone(k):
    """a standing stone: seven rings of nine points, leaning, worn, mossy at the foot"""
    rng = np.random.default_rng(100 + k)
    m = Mesh()
    tall, wide, deep, turn = rng.uniform(2.1, 3.0), rng.uniform(.75, .95), rng.uniform(.45, .6), rng.uniform(0, math.pi)
    lean = rng.uniform(-.1, .1, 2)
    p, n = np.zeros((7, 9, 3)), 9
    for r in range(7):
        y = [-.5, .15, .8, 1.35, 1.85, 2.15, 2.3][r] / 2.3 * tall
        f = [1.12, 1.05, .98, .92, .84, .6, .12][r]
        for i in range(n):
            a = 2 * math.pi * i / n
            q = 0.86 + 0.28 * rng.random()
            x, z = (abs(math.cos(a)) ** .7 * math.copysign(1, math.cos(a)) * wide * f * q, abs(math.sin(a)) ** .7 * math.copysign(1, math.sin(a)) * deep * f * q)
            p[r, i] = x * math.cos(turn) - z * math.sin(turn) + lean[0] * y, y, x * math.sin(turn) + z * math.cos(turn) + lean[1] * y
    for r in range(6):
        idx = []
        for i in range(n):
            a, b, c, d = p[r, i], p[r, (i + 1) % n], p[r + 1, (i + 1) % n], p[r + 1, i]
            nn = np.cross(d - a, b - a)
            nn = nn / max(1e-6, np.linalg.norm(nn))
            li = 0.42 + 0.72 * max(0, float(nn @ SUN)) + 0.10 * rng.random()
            col = np.array([136, 132, 126.0]) * li
            moss = np.array([86, 104, 58.0]) * li
            low = max(0, .75 - a[1]) / .9
            q = [m.vertex(*v, col * (1 - g) + moss * g) for v, g in ((a, min(1, low + .1)), (d, max(0, low - .3)), (c, max(0, low - .3)), (b, min(1, low + .1)))]
            idx.append(q)
        for q in idx:
            m.quad(*q)
    return m


def lit(a, b, c, col, low=.42, high=.72):
    """a flat face's colour under the sun, a b c counter-clockwise"""
    n = np.cross(np.subtract(b, a), np.subtract(c, a))
    n = n / max(1e-9, np.linalg.norm(n))
    return np.array(col, float) * (low + high * max(0.0, float(n @ SUN)) + .10 * max(0.0, n[1]))


def face(m, pts, col, low=.42, high=.72):
    """a triangle or a four-sided face with one light; col: one colour, or one for each corner"""
    cols = col if isinstance(col, list) else [col] * len(pts)
    i = [m.vertex(*q, lit(pts[0], pts[1], pts[2], c, low, high)) for q, c in zip(pts, cols)]
    m.quad(*i) if len(i) == 4 else m.t.append(tuple(i))


def tube(m, a, b, ra, rb, n, col):
    """a branch: n sides from the point a, ra thick, to b, rb thick"""
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    u = np.cross(d, [0.0, 0, 1] if abs(d[2]) < .9 else [1.0, 0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    ring = lambda c, r, k: c + r * (math.cos(2 * math.pi * k / n) * u + math.sin(2 * math.pi * k / n) * v)
    for k in range(n):
        face(m, [ring(a, ra, k), ring(a, ra, k + 1), ring(b, rb, k + 1), ring(b, rb, k)], col)


def trunk():
    m = Mesh()
    bark = (104, 78, 56)
    tube(m, (0, -.4, 0), (.10, 1.5, .05), .46, .27, 7, bark)
    tube(m, (.10, 1.5, .05), (.28, 2.9, .10), .27, .15, 6, bark)
    for b, r in (((-1.0, 3.0, .4), .11), ((1.15, 2.9, -.45), .11), ((.2, 3.0, 1.0), .10), ((-.1, 3.1, -1.0), .10)):
        tube(m, (.12, 1.7, .06), b, .15, r, 5, bark)
    return m


BALLS = [(0.1, 4.3, 0.0, 1.45), (-1.25, 3.7, .45, 1.05), (1.35, 3.6, -.4, 1.10), (.25, 3.55, 1.25, 1.05), (-.1, 3.6, -1.25, 1.05), (.5, 5.1, .2, .95)]


def crown():
    """the leaves: six lumpy balls, warm autumn colours, the lower side dark; its origin is the ground at the trunk"""
    m = Mesh()
    rng = np.random.default_rng(77)
    t = (1 + 5 ** .5) / 2
    ico = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    tri = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
           (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for bx, by, bz, r in BALLS:
        v = [np.array(q) / math.sqrt(1 + t * t) for q in ico]
        w = {}
        def mid(i, j):
            k = (min(i, j), max(i, j))
            if k not in w:
                q = v[i] + v[j]
                v.append(q / np.linalg.norm(q))
                w[k] = len(v) - 1
            return w[k]
        faces = []
        for a, b, c in tri:
            d, e, f = mid(a, b), mid(b, c), mid(c, a)
            faces += [(a, d, f), (d, b, e), (f, e, c), (d, e, f)]
        far = [r * rng.uniform(.84, 1.12) for _ in v]
        base = np.array([[206, 128, 44], [196, 150, 52], [186, 104, 40]][rng.integers(0, 3)], float)
        for f in faces:
            pts = [np.array((bx, by, bz)) + v[i] * far[i] * (1, .82, 1) for i in f]
            mid_y = sum(q[1] for q in pts) / 3
            col = base * rng.uniform(.82, 1.12) * (0.62 + .38 * min(1, max(0, (mid_y - 2.7) / 2.4)))
            if mid_y > 2.6:
                face(m, pts, col, .46, .62)
    return m


HUB = (0.0, 4.55, 0.0)                              # of the mill, before it is turned: its sails turn round the x axis, before the tower
HUB_OUT = 1.45


def tower():
    """the mill without its sails; it looks along -x, against the wind"""
    m = Mesh()
    n = 8
    ring = lambda r, y, k: (r * math.cos(2 * math.pi * (k + .5) / n), y, r * math.sin(2 * math.pi * (k + .5) / n))
    white, wood, roof = (222, 214, 196), (120, 84, 56), (134, 62, 48)
    for y0, r0, y1, r1, c in ((-.5, 1.62, .5, 1.55, (150, 144, 134)), (.5, 1.5, 2.2, 1.3, white), (2.2, 1.3, 3.9, 1.08, white), (3.9, 1.22, 4.1, 1.22, wood), (4.1, 1.1, 4.75, 1.02, wood)):
        for k in range(n):
            face(m, [ring(r0, y0, k + 1), ring(r0, y0, k), ring(r1, y1, k), ring(r1, y1, k + 1)], c)
    for k in range(n):
        face(m, [ring(1.22, 3.9, k + 1), ring(1.22, 3.9, k), ring(1.08, 3.9, k), ring(1.08, 3.9, k + 1)], (90, 66, 46))
        face(m, [ring(1.2, 4.7, k + 1), ring(1.2, 4.7, k), (0, 5.85, 0)], roof)
    # the door and two windows, a finger's breadth before the wall that looks along -x and those beside it
    def panel(a, y0, y1, w, c):
        r = lambda y: (1.5 - (y - .5) * .1235) * math.cos(math.pi / n) + .03
        ca, sa = math.cos(a), math.sin(a)
        q = lambda y, s: (r(y) * ca - s * sa, y, r(y) * sa + s * ca)
        face(m, [q(y0, w), q(y0, -w), q(y1, -w), q(y1, w)], c, .8, .2)
    panel(math.pi, .5, 1.6, .28, (96, 62, 40))
    panel(math.pi, 2.6, 3.1, .17, (52, 58, 70))
    panel(math.pi / 2, 1.5, 2.0, .17, (52, 58, 70))
    panel(-math.pi / 2, 1.5, 2.0, .17, (52, 58, 70))
    tube(m, (0, HUB[1] - 0.05, 0), (-HUB_OUT - .15, HUB[1], 0), .16, .13, 6, wood)
    return m


def sails():
    """four sails round the x axis, seen from both sides: a spar and a cloth on a frame, a little turned out of the plane"""
    m = Mesh()
    wood, cloth = (112, 78, 52), (236, 226, 204)
    def both(pts, c):
        face(m, pts, c, .62, .42)
        face(m, pts[::-1], [np.array(c) * .82] * len(pts) if not isinstance(c, list) else c[::-1], .62, .42)
    for k in range(4):
        a = math.pi / 2 * k
        rot = lambda x, r, s: (x, r * math.cos(a) - s * math.sin(a), r * math.sin(a) + s * math.cos(a))
        both([rot(-.02, 0, -.07), rot(-.02, 0, .07), rot(-.02, 3.15, .05), rot(-.02, 3.15, -.05)], wood)
        for r0, r1 in ((.75, 1.52), (1.58, 2.33), (2.39, 3.1)):
            both([rot(.0, r0, .06), rot(-.16, r0, .74), rot(-.16, r1, .74), rot(.0, r1, .06)], cloth)
        both([rot(-.17, .7, .72), rot(-.17, .7, .80), rot(-.17, 3.15, .80), rot(-.17, 3.15, .72)], wood)
    return m


def sky():
    """a dome round the eye: haze at the horizon, blue above, warmer towards the sun"""
    m = Mesh()
    rows = [(-12, 0), (0, 0), (5, .16), (12, .36), (24, .62), (45, .86), (89, 1)]
    zen, sun = np.array([72, 124, 190.0]), np.array([246, 232, 196.0])
    for j in range(0, 16, 1):
        base = len(m.v)
        for i in range(2):
            a = 2 * math.pi * (j + i) / 16
            for e, f in rows:
                e_ = math.radians(e)
                d = np.array([math.cos(e_) * math.cos(a), math.sin(e_), math.cos(e_) * math.sin(a)])
                glow = max(0.0, float(d @ np.array([SUN[0], .16, SUN[2]]) / np.linalg.norm([SUN[0], .16, SUN[2]]))) ** 5 * .65
                c = HAZE * (1 - f) + zen * f
                m.vertex(*(d * 60), c * (1 - glow) + sun * glow)
        r = len(rows)
        for k in range(r - 1):
            m.quad(base + k, base + r + k, base + r + k + 1, base + k + 1)
    return m


class Metrics:
    """The font's widths in quarter pixels as tools/pmfont.py rounds them; kerning left out: it only draws letters together."""
    def __init__(self, px):
        self.px, self.em = px, 2000
        self.f = ImageFont.truetype(os.path.join(HERE, "Lato-Regular.ttf"), self.em, layout_engine=ImageFont.Layout.BASIC)
        a, d = self.f.getmetrics()
        self.line = math.ceil(a * px / self.em) + math.ceil(d * px / self.em)

    def width(self, text):
        return sum(int(self.f.getlength(c) * self.px * 4 / self.em + .5) for c in re.sub(r"\^\w", "", text)) / 4

    def height(self, text, room, spacing):
        """The height of a text broken at words, as LpmTextLayout breaks it."""
        lines = 0
        for part in text.split("\n"):
            now = ""
            for word in part.split(" "):
                if now and self.width(now + " " + word) > room:
                    lines, now = lines + 1, word
                else:
                    now = now + " " + word if now else word
                assert self.width(word) <= room, word
            lines += 1
        return lines * self.line + (lines - 1) * spacing


def check(sizes):
    """Every text of the program against its place, every file against its room. Numbers stand at their widest."""
    src = open(os.path.join(HERE, "wind.n64"), encoding="utf-8").read()
    small, title = Metrics(11), Metrics(14)

    def number(name):
        v = re.search(r"#%s = (\$?)([0-9A-Fa-f]+)" % name, src)
        return int(v.group(2), 16 if v.group(1) else 10)

    def texts(expression):
        """An expression's text: strings joined, a line's end for Chr(10), the widest digits for a number."""
        out = ""
        for m in re.finditer(r'"([^"]*)"|(\bnl\b)|(Chr\(10\))|(Str\()|(Tenth\()', expression):
            out += m.group(1) if m.group(1) is not None else "\n\n" if m.group(2) else "\n" if m.group(3) else "8888" if m.group(4) else "88.8"
        return out

    foot, text = number("FOOT"), number("TEXT")
    cards = re.findall(r"LpmTextLayout\(@(card\w)\[0\], 2048 \* 8, small, (.*)\)\n", src)
    assert len(cards) == 2
    for name, e in cards:
        t = texts(e)
        h = small.height(t, 288, 1)
        print("%s: %d pixels high of %d" % (name, h, foot - text))
        assert text + h <= foot, "the title card's text is too high: " + name
        assert 32 + 16 * len(t) <= 2048 * 8 and len(t) <= 2048
    names = re.findall(r'a = "(\^1[^"]*)"', src)
    assert len(names) == 4
    lines = re.findall(r"LpmTextPrint\((small|title), (\d+), (\d+), (.*)\)(?: *;.*)?\n", src)
    assert len(lines) == 5
    for font, x, y, e in lines:
        m = small if font == "small" else title
        w = m.width(texts(e))
        if e.startswith("a + "):
            w += max(m.width(n) for n in names) + m.width("   8888 blades")
        room = 288 if x == "160" else 300 - int(x)
        print("a line at %s, %s: %d pixels wide of %d" % (x, y, w, room))
        assert w <= room, "a line is too wide: " + e
        assert int(y) + m.line <= 232
    for name, size in sizes.items():
        assert size <= number(name), "%s: %d bytes" % (name, size)


def main(out):
    os.makedirs(out, exist_ok=True)
    field = mask() + ground() + blades() + ground_texture()
    assert len(field) == 34944
    open(os.path.join(out, "wd_field.bin"), "wb").write(field)
    pieces = land()
    meshes = [sky()] + [stone(k) for k in range(len(RING))] + [trunk(), tower(), crown(), sails()] + [m for m, _ in pieces]
    head, body = bytearray(struct.pack(">I", len(meshes)) + b"\0" * 12), bytearray()
    start = 16 + 16 * len(meshes)
    for m in meshes:
        head += struct.pack(">4I", len(m.v), len(m.t), start + len(body), 0)
        body += m.data()
    open(os.path.join(out, "wd_scene.bin"), "wb").write(head + body)
    with open(os.path.join(out, "wd_leaves.bin"), "wb") as f:
        f.write(leaves())
    with open(os.path.join(HERE, "wd_scene.pmi"), "w", newline="\n") as f:
        f.write("; Written by wd_assets.py: what stands in the grass, x and z in hundredths of a unit: the stones, the tree, the mill.\n")
        f.write("#STONES = %d\nDataSection\nstanding:\n" % len(RING))
        for x, z, _, _ in THINGS:
            f.write("  Data.l %d, %d\n" % (round(x * 100), round(z * 100)))
        f.write("EndDataSection\n")
    assert len(meshes) <= 64 and len(head + body) <= 0x60000
    check({"FIELDFILE_BYTES": len(field), "LEAFFILE_BYTES": os.path.getsize(os.path.join(out, "wd_leaves.bin"))})
    n = sum(len(m.t) for m in meshes)
    print("wd_scene.bin: %d meshes, %d vertices, %d triangles, %d bytes" % (len(meshes), sum(len(m.v) for m in meshes), n, len(head + body)))
    print("things:", [(round(x, 2), round(z, 2), round(float(height(x, z)), 2)) for x, z, _, _ in THINGS])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__)))

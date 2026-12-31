#!/usr/bin/env python3
"""mb_assets.py - the motion blur demo's course, meshes and textures, all made here (Python with numpy and Pillow).

    python -I mb_assets.py <output folder>

  mb_scene.bin   eight numbers of 32 bits: how many meshes, pieces of the course, points of its middle line, mesas, the first
                 mesa's mesh, the sky's, the craft's, the course's length in 256ths of a unit;
                 for each mesh where it starts in the file, its vertices, its triangles and its position shift (four of 32 bits);
                 for each piece 48 bytes: 0 rock or 1 tunnel, its mesh (the next one is its mesh for far away), its lights' mesh or 255, how many pieces can be seen from
                 it (itself among them), and which (at most 44);
                 for each point x, y, z of the floor's middle in 256ths of a unit (three of 32 bits);
                 filled up to 24,576 bytes, then the meshes: vertices of 20 bytes (x y z times 2^shift, the normal in 32767ths, not
                 used here, all 16 bits; the colour 00 RR GG BB; S and T in 32nds of a texel) and triangles of three 16-bit numbers,
                 filled up to 8 bytes
  mb_tex.bin     the rock, 64 x 64 texels of 4 bits, the tunnel's plates the same, then their palettes, 16 colours RGBA 5-5-5-1 each
All big-endian.

The measure: a unit is about 4 m; the files have 32 to the unit. The course and the mesas are written in just that and no finer: the 3D
pipeline folds a mesh's own unit into the camera's matrix, and the finer the unit, the fewer bits its rows keep. That tilts the drawn
depth a little, and the blur's paths are worked out from it. (With 128 to the unit a path was up to 2 pixels off, with 32 a half.) The course is one closed line, 4 units from ring to ring and 4
rings to a piece; the camera's place on it is a number of units from its start.
"""
import math
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageFilter

UNIT = 32.0
RINGS = 356                             # 4 a piece: 89 pieces
PIECES = RINGS // 4
K = 15                                  # points of a cross section, from the left rim (the tunnel's top) round the floor
TUNNEL = (37, 51)                       # the pieces that are the tunnel
POINTS = 1024
FAR = 400.0
MIDDLE = [(-140, 130), (-146, 50), (-138, -40), (-112, -112), (-40, -142), (40, -138), (88, -100), (70, -56), (10, -52),
          (-52, -46), (-80, 0), (-52, 48), (10, 52), (62, 16), (110, -28), (156, -20), (168, 40), (150, 104), (96, 146),
          (20, 158), (-70, 162)]


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def noise(*k):
    """A number from 0 to 1 that belongs to these whole numbers."""
    h = 2166136261
    for v in k:
        h = ((h ^ (int(v) & 0xFFFF)) * 16777619) & 0xFFFFFFFF
        h ^= h >> 13
    return ((h * 0x5BD1E995) & 0xFFFFFFFF) / 4294967296.0


class Mesh:
    """Vertices and counter-clockwise triangles whose three vertices lie within the 32 the RSP holds at once."""

    def __init__(self, shift):
        self.v, self.t, self.shift = [], [], shift

    def vertex(self, p, c, st=(0, 0)):
        self.v.append((tuple(p), tuple(c), st))
        return len(self.v) - 1

    def tri(self, a, b, c):
        lo = min(a, b, c) & ~3
        assert max(a, b, c) - lo < 32, (a, b, c)
        self.t.append((a, b, c))

    def quad(self, a, b, c, d):
        self.tri(a, b, c)
        self.tri(a, c, d)

    def plate(self, ps, cs, sts=((0, 0),) * 4):
        """Four corners, counter-clockwise from the front, a colour or four, texels."""
        cs = cs if isinstance(cs[0], (tuple, list, np.ndarray)) else (cs,) * 4
        self.quad(*(self.vertex(p, c, st) for p, c, st in zip(ps, cs, sts)))

    def prism(self, bottom, top, colour, size=8.0):
        """The sides between two rings of points (counter-clockwise from above) and the upper end."""
        n = len(bottom)
        mid = np.mean(np.array(bottom, float), 0)
        for i in range(n):
            j = (i + 1) % n
            ps = [bottom[i], bottom[j], top[j], top[i]]
            out = (np.array(ps[0], float) + ps[1]) / 2 - mid
            c = [colour(p, out) for p in ps]
            w = math.dist(bottom[i], bottom[j]) * size
            h = math.dist(bottom[i], top[i]) * size
            self.plate(ps, c, ((0, h), (w, h), (w, 0), (0, 0)))
        ids = [self.vertex(p, colour(p, (0, 1, 0)), (p[0] * size % 64, p[2] * size % 64)) for p in top]
        for i in range(1, n - 1):
            self.tri(ids[0], ids[i], ids[i + 1])

    def data(self):
        out = bytearray()
        for p, c, st in self.v:
            q = [round(a * UNIT * 2 ** self.shift) for a in p]
            assert max(map(abs, q)) < 32768, p
            r, g, b = (max(0, min(255, int(a))) for a in c)
            s, t = (round(a * 32) for a in st)
            assert max(abs(s), abs(t)) < 32768, st
            out += struct.pack(">6hI2h", *q, 0, 32767, 0, (r << 16) | (g << 8) | b, s, t)
        for t in self.t:
            out += struct.pack(">3H", *t)
        return bytes(out) + bytes(-len(out) & 7)


# ---- the course's middle line -------------------------------------------------------------------------------------------------
def even(q, n):
    d = np.linalg.norm(np.roll(q, -1, 0) - q, axis=1)
    s = np.r_[0, np.cumsum(d)]
    u = np.arange(n) * s[-1] / n
    r = np.vstack([q, q[:1]])
    return np.stack([np.interp(u, s, r[:, k]) for k in range(2)], 1), s[-1]


def middle():
    """POINTS places x, y, z of the floor's middle, evenly apart, and the whole length."""
    p, out = np.array(MIDDLE, float), []
    n = len(p)
    for i in range(n):
        a, b, c, d = p[i - 1], p[i], p[(i + 1) % n], p[(i + 2) % n]
        t = np.linspace(0, 1, 200, endpoint=False)[:, None]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    c, _ = even(np.concatenate(out), POINTS)
    f = np.fft.fft(c, axis=0)
    k = np.abs(np.fft.fftfreq(POINTS) * POINTS)
    c, length = even(np.fft.ifft(f * np.exp(-(k / 22.0) ** 2)[:, None], axis=0).real, POINTS)
    a = np.arange(POINTS) * 2 * math.pi / POINTS
    y = 5.0 * np.sin(2 * a + 0.6) + 2.5 * np.sin(5 * a + 2.0) + 1.2 * np.sin(9 * a)
    return np.stack([c[:, 0], y, c[:, 1]], 1), length


C, LENGTH = middle()
STEP = LENGTH / RINGS


def at(s):
    """The middle, the way on and the way to the right at s units from the start."""
    def point(u):
        u = (u / LENGTH * POINTS) % POINTS
        i = int(u)
        return C[i] + (C[(i + 1) % POINTS] - C[i]) * (u - i)
    f = point(s + 2) - point(s - 2)
    f[1] = 0
    f /= np.linalg.norm(f)
    return point(s), f, np.array([-f[2], 0, f[0]])


SUN = np.array([-0.55, 0.62, 0.56])
SUN /= np.linalg.norm(SUN)
LAMPS = ((90, 220, 255), (255, 90, 200), (255, 190, 80))


def rock(p, n, dark=1.0):
    """The rock's colour at a height above the floor: bands, lit by a low sun, blue in the shade."""
    n = np.array(n, float) / (np.linalg.norm(n) + 1e-9)
    band = (np.array((236, 128, 74)), np.array((206, 92, 62)), np.array((248, 168, 104)), np.array((178, 78, 70)))
    h = p[1] * 0.55
    c = band[int(math.floor(h)) & 3] * 0.6 + band[(int(math.floor(h)) + 1) & 3] * 0.4
    sun = max(0.0, float(n @ SUN))
    return np.minimum(255, (c * (0.40 + 0.95 * sun) + np.array((14, 16, 52)) * (1 - sun)) * dark)


def is_tunnel(r):
    return TUNNEL[0] * 4 <= r <= TUNNEL[1] * 4


def shape(r):
    """Half width, height of the left and the right wall of the canyon at ring r."""
    a = 2 * math.pi * r / RINGS
    w = 9.0 + 2.2 * math.sin(3 * a + 1) + 1.2 * math.sin(11 * a)
    left = 9.5 + 3.5 * math.sin(4 * a) + 2.0 * noise(r, 1) + 1.5 * math.sin(17 * a)
    right = 9.5 + 3.5 * math.sin(4 * a + 2.4) + 2.0 * noise(r, 2) + 1.5 * math.sin(19 * a + 1)
    d = min(abs(r - TUNNEL[0] * 4), abs(r - TUNNEL[1] * 4))      # by the tunnel's mouths higher and closer
    k = smooth(1 - d / 14)
    return w + (7.6 - w) * k, left + (14 - left) * k, right + (14 - right) * k


HEIGHTS = (1.0, 0.80, 0.55, 0.30, 0.07)


def ring(r, tunnel):
    """The cross section's K points across and up."""
    out = []
    if tunnel:
        for j in range(K):
            a = 2 * math.pi * j / (K - 1)
            out.append((-5.4 * math.sin(a), max(0.0, 4.3 + 5.4 * math.cos(a))))
        return out
    w, left, right = shape(r)
    for j, h in enumerate(HEIGHTS):
        out.append((-(w + 0.34 * h * left + 1.5 * (noise(r, j, 7) - 0.5) + (0.9 if j < 3 else 0)), h * left))
    for j, x in enumerate((-0.72, -0.36, 0.0, 0.36, 0.72)):
        out.append((x * w, 0.35 * abs(x) + 0.35 * noise(r, j, 9) - 0.2))
    for j, h in reversed(tuple(enumerate(HEIGHTS))):
        out.append((w + 0.34 * h * right + 1.5 * (noise(r, j, 8) - 0.5) + (0.9 if j < 3 else 0), h * right))
    return out


def place(r, x, y):
    c, f, right = at(r * STEP)
    return c + right * x + np.array([0, y, 0])


def piece(k, step=1):
    """Piece k: rock or tunnel, its mesh, its lights' mesh or None. With step 4 only its first ring and its last: for far away."""
    tunnel = TUNNEL[0] <= k < TUNNEL[1]
    m, glow = Mesh(0), Mesh(0)
    row = []
    for r in range(k * 4, k * 4 + 5, step):
        pts = ring(r % RINGS, tunnel)
        world = [place(r, *p) for p in pts]
        before = [place(r - 1, *p) for p in ring((r - 1) % RINGS, tunnel or (is_tunnel(r) and is_tunnel(r - 1)))]
        s = [0.0]
        for a, b in zip(pts, pts[1:]):
            s.append(s[-1] + math.dist(a, b))
        ids = []
        for j, p in enumerate(world):
            a, b = world[max(0, j - 1)], world[min(K - 1, j + 1)]
            if tunnel and j in (0, K - 1):
                a, b = world[K - 2], world[1]
            n = np.cross(b - a, world[j] - before[j])
            if tunnel:
                near, gap = min((abs(r - q), q) for q in range(TUNNEL[0] * 4 + 2, TUNNEL[1] * 4, 4))
                lamp = np.array(LAMPS[(gap // 4) % 3], float)
                c = lamp * (0.75 if near == 0 else 0.42 if near == 1 else 0.22) + np.array((36, 40, 54))
                if j in (0, K - 1):
                    c = c * 0.6 + 40
                st = (s[j] * 7.0, (r - k * 4) * STEP * 8)
            else:
                q = np.array((p[0], pts[j][1] + 1.3 * math.sin(r * 0.21), p[2]))
                c = rock(q, n, 0.86 + 0.28 * noise(r % RINGS, j, 3))
                if 5 <= j <= 9:
                    c = c * 0.55 + np.array((118, 84, 66))
                st = (s[j] * 7.0, (r - k * 4) * STEP * 8)
            ids.append(m.vertex(p, c, st))
        row.append(ids)
    for a, b in zip(row, row[1:]):
        for j in range(K - 1):
            m.quad(a[j], a[j + 1], b[j + 1], b[j])
    for end, r in ((TUNNEL[0], TUNNEL[0] * 4), (TUNNEL[1], TUNNEL[1] * 4)):          # the rock round the tunnel's mouths
        if (k == end - 1 and end == TUNNEL[0]) or (k == end and end == TUNNEL[1]):
            outer, inner = ring(r, False), ring(r, True)
            face = at(r * STEP)[1] * (-1 if end == TUNNEL[0] else 1)
            ia, ib = [], []
            for p, q in zip(outer, inner):
                ia.append(m.vertex(place(r, *p), rock((0, p[1], 0), face), (p[0] * 7, p[1] * 7)))
                ib.append(m.vertex(place(r, *q), (70, 60, 74), (q[0] * 7, q[1] * 7)))
            tris = [(ia[j], ia[j + 1], ib[j + 1]) for j in range(K - 1)] + [(ia[j], ib[j + 1], ib[j]) for j in range(K - 1)]
            ends = [m.vertex(m.v[i][0], m.v[i][1], m.v[i][2]) for i in (ia[0], ib[0], ia[K - 1], ib[K - 1])]
            top = m.vertex(place(r, 0, 17), rock((0, 17, 0), (0, 1, 0)), (0, 119))
            tris += [(ends[0], ends[1], top), (ends[2], top, ends[3])]
            for a, b, c in tris:
                m.tri(a, b, c) if end == TUNNEL[0] else m.tri(a, c, b)
    props(k, tunnel, m, glow)
    return tunnel, m, glow if glow.t else None


def box_ring(m, r, x0, x1, y0, y1, depth, colour):
    """A beam along the course's way across it: a box between two places of ring r's plane, `depth` units long."""
    c, f, right = at(r * STEP)
    up = np.array([0, 1.0, 0])
    p = [c + right * x + up * y + f * d for d in (0, depth) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    dim = lambda k: tuple(np.array(colour) * k)
    m.plate([p[0], p[1], p[2], p[3]], dim(1.0))
    m.plate([p[5], p[4], p[7], p[6]], dim(1.0))
    m.plate([p[4], p[0], p[3], p[7]], dim(0.8))
    m.plate([p[1], p[5], p[6], p[2]], dim(0.8))
    m.plate([p[3], p[2], p[6], p[7]], dim(0.9))
    m.plate([p[4], p[5], p[1], p[0]], dim(0.7))


ARCHES = (6, 22, 33, 60, 74, 84)
GATES = (3, 10, 17, 26, 30, 55, 64, 69, 78, 81, 87)


def props(k, tunnel, m, glow):
    r = k * 4 + 2
    lamp = np.array(LAMPS[k % 3], float)
    if tunnel:
        # a ring of light a little inside the wall, and two broken lines of it along the walls
        a = [(math.sin(t), math.cos(t)) for t in (math.pi * 2 * j / 14 for j in range(1, 14))]
        c, f, right = at(r * STEP)
        ids = []
        for x, y in a:
            for d in (-0.45, 0.45):
                ids.append(glow.vertex(c + right * (-5.2 * x) + np.array([0, max(0.1, 4.3 + 5.2 * y), 0]) + f * d, np.minimum(255, lamp * 0.8 + 60)))
        for j in range(0, len(ids) - 2, 2):
            glow.quad(ids[j], ids[j + 2], ids[j + 3], ids[j + 1])
        for q in range(4):
            c0, _, r0 = at((k * 4 + q + 0.25) * STEP)
            c1, _, r1 = at((k * 4 + q + 0.75) * STEP)
            for side in (-1, 1):
                lo, hi = np.array([0, 3.0, 0]), np.array([0, 3.35, 0])
                x = 5.05 * side
                ps = [c0 + r0 * x + lo, c1 + r1 * x + lo, c1 + r1 * x + hi, c0 + r0 * x + hi]
                glow.plate(ps if side < 0 else ps[::-1], (255, 236, 200))
        return
    if k in GATES:
        w = 6.6
        c = np.minimum(255, lamp * 0.85 + 40)
        for x in (-w, w - 0.5):
            box_ring(glow, r, x, x + 0.5, 0, 6.6, 0.5, c)
        box_ring(glow, r, -w + 0.5, w - 0.5, 6.1, 6.6, 0.5, c)
        box_ring(glow, r, -1.2, 1.2, 6.7, 7.5, 0.4, (255, 250, 230))
    if k in ARCHES:                                               # a bridge of rock over the canyon
        c, f, right = at(r * STEP)
        w, left, rh = shape(r)
        n = 6
        for i in range(n):
            q = []
            for t in (i / n, (i + 1) / n):
                x = -(w + 4) + t * 2 * (w + 4)
                y = 7.2 + 2.6 * math.sin(math.pi * t) + 0.6 * noise(k, i + round(t * n), 4)
                q.append((x, y, 1.9 + 0.9 * abs(2 * t - 1), 1.6 + 0.8 * abs(2 * t - 1)))
            P = [[c + right * x + f * d * dz + np.array([0, y + u * (h if u > 0 else 1), 0]) for d, u in ((-1, 0), (1, 0), (1, 1), (-1, 1))] for x, y, h, dz in q]
            for a, b, nn in ((0, 3, -f), (3, 2, (0, 1, 0)), (2, 1, f), (1, 0, (0, -1, 0))):
                ps = [P[0][a], P[1][a], P[1][b], P[0][b]]
                if np.dot(np.cross(ps[1] - ps[0], ps[2] - ps[0]), nn) < 0:
                    ps = ps[::-1]
                m.plate(ps, [rock((0, 9, 0), nn, 0.9 + 0.2 * noise(k, i, a))] * 4, ((0, 16), (20, 16), (20, 0), (0, 0)))
    elif k % 2 == 0:                                              # a pillar of rock at the side
        w, left, right_ = shape(r)
        side = -1 if noise(k, 5) < 0.5 else 1
        x, rad, h = side * (w - 1.6), 1.0 + 0.7 * noise(k, 6), 3.0 + 4.5 * noise(k, 7)
        c, f, right = at(r * STEP)
        def loop(y, q, turn):
            return [c + right * (x + q * math.cos(t)) + f * (q * math.sin(t)) * -1 + np.array([0, y, 0]) for t in (turn + 2 * math.pi * i / 5 for i in range(5))]
        lo, hi = loop(-0.3, rad * 1.3, k), loop(h, rad * 0.7, k + 0.3)
        m.prism(lo, hi, lambda p, n: rock((0, p[1] - c[1] + 1, 0), n))


def mesa(i):
    """A table mountain beyond the canyon's rim, two steps high."""
    x, z, rad, h = MESAS[i]
    m = Mesh(0)
    n = 9
    def loop(y, q, s):
        return [np.array([x + q * (0.85 + 0.3 * noise(i, j, s)) * math.cos(-2 * math.pi * j / n), y, z + q * (0.85 + 0.3 * noise(i, j, s)) * math.sin(-2 * math.pi * j / n)]) for j in range(n)]
    haze = lambda p, c: rock((0, p[1] * 0.35, 0), c) * 0.62 + np.array((96, 62, 84))
    a, b, c = loop(-6, rad * 1.5, 1), loop(h * 0.45, rad * 1.12, 1), loop(h, rad * 0.95, 2)
    m.prism(a, b, haze, 2.0)
    m.prism(b, c, haze, 2.0)
    return m


# (outside the canyon everywhere: checked below)
MESAS = [(-62, -96, 17, 34), (20, -98, 15, 27), (30, 100, 24, 36), (-90, 106, 20, 30), (110, 40, 19, 38), (-10, 0, 17, 26),
         (-190, -20, 18, 34), (20, -186, 20, 30), (210, 95, 18, 40), (150, -80, 22, 33), (-60, 205, 18, 28), (-185, 90, 15, 24)]


def sky():
    """The sky, the sun and the far ridge, on a drum of 300 units round the eye. It goes with the camera and has no depth.

    Every pixel of it costs the RDP time, and most of the drum is hidden: so each layer begins only a little under the lowest
    place the one before it leaves open, and the program fills what lies below the ridge with GROUND before anything else."""
    m = Mesh(0)
    n = 24
    bands = ((20, (250, 176, 136)), (45, (240, 140, 130)), (120, (120, 92, 160)), (300, (40, 48, 116)))
    way = lambda j: (math.sin(2 * math.pi * j / n), -math.cos(2 * math.pi * j / n))
    for (y0, c0), (y1, c1) in zip(bands, bands[1:]):
        for j in range(n):
            (ax, az), (bx, bz) = way(j), way(j + 1)
            m.plate([(ax * 290, y0, az * 290), (bx * 290, y0, bz * 290), (bx * 290, y1, bz * 290), (ax * 290, y1, az * 290)], (c0, c0, c1, c1))
    a = math.atan2(SUN[0], -SUN[2])                               # the sun's disc
    mid = np.array((math.sin(a) * 280, 62, -math.cos(a) * 280))
    side = np.array((math.cos(a), 0, math.sin(a)))
    for rad, col in ((20, (252, 178, 130)), (13, (255, 240, 200))):
        ids = [m.vertex(mid + side * rad * math.cos(t) + np.array((0, rad * math.sin(t), 0)), col) for t in (2 * math.pi * i / 12 for i in range(12))]
        for i in range(1, 11):
            m.tri(ids[0], ids[i], ids[i + 1])
    for layer, (rad, low, rise, col) in enumerate(((275, 22, 62, (158, 98, 138)), (262, 8, 42, (104, 58, 100)))):
        ground = (5, -12)[layer]
        q = 72
        rng = np.random.default_rng(12 + layer)
        turn = 2 * math.pi * np.arange(q) / q
        tops = sum(a * np.sin(f * turn + p) for a, f, p in zip((0.5, 0.45, 0.4, 0.35), (5, 9, 14, 23), rng.random(4) * 6.3))
        tops = tops + 0.5 * (rng.random(q) - 0.5)
        tops = low + rise * (tops - tops.min()) / (tops.max() - tops.min())
        slope = np.roll(tops, -1) - np.roll(tops, 1)
        for i in range(q):
            j = (i + 1) % q
            (ax, az), (bx, bz) = [(math.sin(turn[k]), -math.cos(turn[k])) for k in (i, j)]
            hi = [np.minimum(255, np.array(col) * (1.05 + 0.25 * max(-1.0, min(1.0, slope[k] / 14)))) for k in (i, j)]
            foot = np.array(col) * 0.72                         # (the colour 60 under the eye: the layer's shade grows from there)
            feet = [foot + (hi[k] - foot) * (ground + 60) / (tops[(i, j)[k]] + 60) for k in (0, 1)]
            m.plate([(ax * rad, ground, az * rad), (bx * rad, ground, bz * rad), (bx * rad, tops[j], bz * rad), (ax * rad, tops[i], az * rad)], (feet[0], feet[1], hi[1], hi[0]))
    return m


def craft():
    """The racing craft, nose towards -Z: a sled. Two slim runners of the whole length, a low striped deck between them over the
    rear half, a round lamp in the deck's middle, a cross bar in front and one behind. 1.9 units wide."""
    m = Mesh(4)
    light = np.array((-0.35, 0.85, 0.4))

    def part(verts, faces):
        v = np.array(verts, float)
        mid = v.mean(0)
        for f, col in faces:
            ps = [v[i] for i in f]
            n = np.cross(ps[1] - ps[0], ps[2] - ps[0])
            if n @ (np.mean(ps, 0) - mid) < 0:
                ps, n = ps[::-1], -n
            n = n / np.linalg.norm(n)
            lit = 0.52 + 0.55 * max(0.0, n @ light)
            ids = [m.vertex(p, np.minimum(255, np.array(col) * lit)) for p in ps]
            for i in range(1, len(ids) - 1):
                m.tri(ids[0], ids[i], ids[i + 1])

    def box(x0, x1, y0, y1, z0, z1, top, side, end):
        v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
        part(v, [((2, 3, 7, 6), top), ((0, 1, 5, 4), side), ((0, 2, 6, 4), side), ((1, 3, 7, 5), side), ((0, 1, 3, 2), end), ((4, 5, 7, 6), end)])
    cream, moss, deep, mint = (250, 236, 200), (94, 150, 96), (44, 62, 58), (150, 255, 214)
    for s in (-1, 1):                                             # a runner: six-sided, drawn out to an edge in front, blunt behind
        x = 0.80 * s
        a = [(x - 0.13, -0.10, -0.55), (x + 0.13, -0.10, -0.55), (x + 0.13, 0.06, -0.55), (x, 0.15, -0.55), (x - 0.13, 0.06, -0.55)]
        b = [(p[0], p[1], 1.05) for p in a]
        tip = [(x - 0.05, 0.02, -1.55), (x + 0.05, 0.02, -1.55)]
        part(a + b + tip, [((0, 1, 6, 5), deep), ((1, 2, 7, 6), moss), ((2, 3, 8, 7), cream), ((3, 4, 9, 8), cream), ((4, 0, 5, 9), moss),
                           ((5, 6, 7, 8, 9), deep), ((0, 1, 11, 10), deep), ((1, 2, 11), moss), ((2, 3, 11), cream), ((3, 11, 10), cream), ((3, 4, 10), cream), ((4, 0, 10), moss)])
        q = [(x - 0.08, -0.05, 1.07), (x + 0.08, -0.05, 1.07), (x + 0.08, 0.05, 1.07), (x - 0.08, 0.05, 1.07)]
        m.plate(q, mint)                                          # its light behind
    for k in range(4):                                            # the deck's stripes
        z = -0.05 + 0.27 * k
        box(-0.68, 0.68, -0.02, 0.05, z, z + 0.265, cream if k & 1 else moss, deep, deep)
    box(-0.70, 0.70, -0.03, 0.03, -0.62, -0.52, moss, deep, deep)
    ring = [(0.30 * math.cos(2 * math.pi * i / 8), 0.30 * math.sin(2 * math.pi * i / 8)) for i in range(8)]
    lo, hi = [(px, 0.05, 0.42 + pz) for px, pz in ring], [(px * 0.6, 0.21, 0.42 + pz * 0.6) for px, pz in ring]
    part(lo + hi, [((i, (i + 1) % 8, 8 + (i + 1) % 8, 8 + i), deep) for i in range(8)] + [(tuple(range(8, 16)), mint)])
    return m


def seen():
    """For every piece which others can be seen from it: a line from somewhere in it to somewhere in the other that stays inside."""
    s = np.arange(0, LENGTH, 2.0)
    line = np.array([at(v)[0][[0, 2]] for v in s])
    wide = np.array([6.0 if is_tunnel(r) else shape(r)[0] + 5.5 for r in (s / STEP).astype(int) % RINGS])
    x = np.arange(-240, 240)
    cells = np.stack(np.meshgrid(x, x, indexing="ij"), -1).reshape(-1, 2).astype(float)      # which units of the plan are inside
    inside = np.zeros(len(cells), bool)
    for p, w in zip(line, wide):
        inside |= ((cells - p) ** 2).sum(1) < w * w
    inside = inside.reshape(480, 480)
    probe = []
    for k in range(PIECES):
        w = 4.5 if TUNNEL[0] <= k < TUNNEL[1] else 7.0
        probe.append(np.array([place(k * 4 + r, x, 0)[[0, 2]] for r in (0, 2, 4) for x in (-w, 0, w)]))
    t = np.linspace(0, 1, 200)[:, None, None, None]
    out = []
    for k in range(PIECES):
        got = []
        for j in range(PIECES):
            gap = min((j - k) % PIECES, (k - j) % PIECES)
            q = np.rint(probe[k][:, None] * (1 - t) + probe[j][None] * t).astype(int) + 240
            if gap <= 1 or inside[q[..., 0], q[..., 1]].all(0).any():
                got.append((gap, j))
        assert len(got) <= 44, (k, len(got))
        out.append([j for _, j in sorted(got)])
    return out


# ---- the textures ----------------------------------------------------------------------------------------------------------------
def rgba16(c):
    r, g, b = (max(0, min(255, int(v))) >> 3 for v in c)
    return struct.pack(">H", (r << 11) | (g << 6) | (b << 1) | 1)


def pack4(index):
    return bytes((int(row[i]) << 4) | int(row[i + 1]) for row in index for i in range(0, 64, 2))


def textures():
    rng = np.random.default_rng(2007)
    def soft(rad):
        q = Image.fromarray((np.tile(rng.random((64, 64)), (3, 3)) * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(rad))
        a = np.asarray(q, float)[64:128, 64:128]
        return (a - a.mean()) / a.std()
    a = 0.55 * soft(4) + 0.45 * soft(1.6) + 0.35 * soft(0.7)
    crack = np.abs(soft(3.0))
    a = np.where(crack < 0.10, a - 1.8, a)
    rocks = np.clip((a - a.mean()) / a.std() * 3.0 + 9.0, 0, 15).astype(int)
    y, x = np.mgrid[0:64, 0:64]
    b = 9 + 1.2 * soft(1.0)                                 # plates: seams, rivets, a dark and a light field
    b += np.where((x // 32 + y // 32) & 1, 2.0, -1.5)
    b = np.where((x % 32 < 2) | (y % 32 < 2), 2, b)
    b = np.where((x % 32 == 2) | (y % 32 == 2), 14, b)
    b = np.where(((x % 32 - 7) ** 2 + (y % 32 - 7) ** 2 < 5) | ((x % 32 - 26) ** 2 + (y % 32 - 26) ** 2 < 5), 4, b)
    plates = np.clip(b, 0, 15).astype(int)
    pal = b"".join(rgba16((70 + 12.3 * k, 58 + 13.0 * k, 52 + 13.2 * k)) for k in range(16))
    pal += b"".join(rgba16((40 + 14.3 * k, 44 + 14.0 * k, 52 + 13.4 * k)) for k in range(16))
    return pack4(rocks) + pack4(plates) + pal


def build():
    meshes, pieces = [], []
    for k in range(PIECES):
        tunnel, m, glow = piece(k)
        meshes += [m, piece(k, 4)[1]]                       # near and far, one after the other
        rec = [int(tunnel), len(meshes) - 2, 255]
        if glow:
            meshes.append(glow)
            rec[2] = len(meshes) - 1
        pieces.append(rec)
    first = len(meshes)
    plan = C[:, [0, 2]]
    for i, (x, z, rad, h) in enumerate(MESAS):
        gap = np.linalg.norm(plan - np.array((x, z)), axis=1).min() - rad * 1.15 * 1.5
        assert gap > 8, ("a mesa stands in the canyon", i, gap)
        meshes.append(mesa(i))
    meshes += [sky(), craft()]
    for rec, s in zip(pieces, seen()):
        rec += [len(s)] + s
    return meshes, pieces, first


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -I mb_assets.py <output folder>")
    folder = sys.argv[1]
    os.makedirs(folder, exist_ok=True)
    meshes, pieces, first = build()
    head = bytearray(struct.pack(">8i", len(meshes), PIECES, POINTS, len(MESAS), first, first + len(MESAS), first + len(MESAS) + 1, round(LENGTH * 256)))
    body = bytearray()
    start = 24576
    for m in meshes:
        head += struct.pack(">4I", start + len(body), len(m.v), len(m.t), m.shift)
        body += m.data()
    for rec in pieces:
        head += bytes(rec) + bytes(48 - len(rec))
    for p in C:
        head += struct.pack(">3i", *(round(v * 256) for v in p))
    assert len(head) <= start, len(head)
    head += bytes(start - len(head))
    with open(os.path.join(folder, "mb_scene.bin"), "wb") as f:
        f.write(head + body)
    with open(os.path.join(folder, "mb_tex.bin"), "wb") as f:
        f.write(textures())
    print("mb_scene.bin: %d meshes, %d vertices (most %d), %d triangles, %d bytes; the course %.1f units; at most %d pieces seen"
          % (len(meshes), sum(len(m.v) for m in meshes), max(len(m.v) for m in meshes), sum(len(m.t) for m in meshes), len(head) + len(body), LENGTH, max(r[3] for r in pieces)))


if __name__ == "__main__":
    main()

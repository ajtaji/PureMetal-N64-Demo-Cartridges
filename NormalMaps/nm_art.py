#!/usr/bin/env python3
"""nm_art.py - the temple: its carvings as height fields, the normal maps made from them, the stone's colours, the meshes

  python -I nm_art.py <folder>        writes nm_tex.bin, nm_scene.bin and nm_orb.bin there, and nm_sheet.png to look at

Pillow and numpy, nothing downloaded. Everything is drawn here: seven reliefs of 128 x 128 texels, and brick, cobbles, runes, a
knot, coffers and a column's shaft, which repeat.

A NORMAL MAP here is two numbers a texel, how much the surface leans across and down: I (the intensity of an IA16 texel) and A (its
alpha), 0 to 255 for -1 to 1. They are the height's differences, turned round: a slope of 1 is 45 degrees, and together they are
held to that. The third part of the normal is 1 and is not stored; the RSP makes the sum's length 1.

THE STONE'S COLOUR is 4 bits a texel, dark in the cuts and light on the edges; the RDP mixes two colours of a kind of stone by it.

nm_tex.bin: the texels, one picture after another (nm_scene.bin has the places).
nm_scene.bin, 32-bit numbers, big-endian:
  0 "NMSC"   4 pictures   8 meshes   12 where the vertices begin
  16 a picture: 8 words: width, height, then where in nm_tex.bin: the normals at full size, at half, at a quarter (reliefs only), the
     colour at full size (reliefs: at half), at half (reliefs: at a quarter), and 0
  then a mesh: 8 words: vertices, triangles, where its vertices are, where its triangles, orientation, picture,
     what it is (its kind: ROOM ... below), where the program looks it up (slot)
     After the twelve pictures two that hold several (BANDS, FARS): their first word of texels is the normals', their sixth the stone's
  a vertex: x y z (256ths, 16 bits), normal x y z (32,767 is 1), s t (32nds of a texel), its colour (32 bits, RGBx)
THE ORIENTATIONS (FRAMES): normal, the way s grows, the way t grows. The vertex's colour is the first of the three colours with
which the RDP turns a texel into a normal in the world (normal_maps.n64, NormalMode).
"""
import functools
import math
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

R = 0.70710678
# across = the normal turned to the right as one looks at the wall
FRAMES = [((1, 0, 0), (0, 0, -1), (0, -1, 0)), ((-1, 0, 0), (0, 0, 1), (0, -1, 0)), ((0, 0, 1), (1, 0, 0), (0, -1, 0)),
          ((0, 0, -1), (-1, 0, 0), (0, -1, 0)), ((0, 1, 0), (1, 0, 0), (0, 0, 1)), ((0, -1, 0), (1, 0, 0), (0, 0, -1)),
          ((R, 0, R), (R, 0, -R), (0, -1, 0)), ((R, 0, -R), (-R, 0, -R), (0, -1, 0)),
          ((-R, 0, R), (R, 0, R), (0, -1, 0)), ((-R, 0, -R), (-R, 0, R), (0, -1, 0))]
K = 89.25                                   # a normal's 1 in the buffer: 0.7 x 127.5
TPU = 64.0                                  # texels a unit


def frame_colours(f):
    """The three colours of an orientation: at I = 0 A = 0, at A = 1, at I = 1 A = 1; and the flat normal's."""
    n, t, b = (np.array(v, float) for v in FRAMES[f])
    c0 = 127.5 + K * (n - t - b)
    return [np.clip(np.rint(c), 0, 255).astype(int) for c in (c0, c0 + 2 * K * b, c0 + 2 * K * (b + t), 127.5 + K * n)]


# ----------------------------------------------------------------------
#  drawing heights
# ----------------------------------------------------------------------
def edt(mask):
    """How far each pixel of the mask is from the nearest pixel outside it."""
    big = 1e6
    f = np.where(mask, big, 0.0)
    for axis in (0, 1):
        f = np.moveaxis(f, axis, 0)
        n = f.shape[0]
        i = np.arange(n)
        d = (i[:, None] - i[None, :]) ** 2          # to, from
        g = np.empty_like(f)
        for c in range(f.shape[1]):
            g[:, c] = (d + f[None, :, c]).min(axis=1)
        f = np.moveaxis(g, 0, axis)
    return np.sqrt(f)


SS = 2                                      # heights are drawn twice as large


class Relief:
    """A height field of w x h texels. Shapes are drawn as masks and rise from their edges as a round or a flat form."""

    def __init__(self, w, h, wrap=False):
        self.w, self.h, self.wrap = w, h, wrap
        self.z = np.zeros((h * SS, w * SS))

    def mask(self, draw):
        q = 2
        W, H = self.w, self.h
        im = Image.new('L', ((3 if self.wrap else 1) * W * SS * q, (3 if self.wrap else 1) * H * SS * q), 0)
        d = ImageDraw.Draw(im)
        o = (W, H) if self.wrap else (0, 0)
        k = SS * q

        class P:
            """ImageDraw in texels; a repeating picture draws each shape nine times."""
            def __getattr__(_, name):
                def f(xy, **kw):
                    pts = np.array(xy, float).reshape(-1, 2)
                    if 'width' in kw:
                        kw['width'] = max(1, int(round(kw['width'] * k)))
                    for ox in ((-W, 0, W) if self.wrap else (0,)):
                        for oy in ((-H, 0, H) if self.wrap else (0,)):
                            p = (pts + np.array(o) + (ox, oy)) * k
                            getattr(d, name)([tuple(v) for v in p], **kw)
                return f

            def blob(s, x, y, r):
                s.ellipse([(x - r, y - r), (x + r, y + r)], fill=255)

            def path(s, pts, r0, r1=None):
                """a stroke through the points, r0 thick (half) at its start and r1 at its end"""
                r1 = r0 if r1 is None else r1
                pts = np.array(pts, float)
                for a in range(len(pts) - 1):
                    n = max(2, int(np.hypot(*(pts[a + 1] - pts[a])) * 2))
                    for u in np.linspace(0, 1, n):
                        t = (a + u) / (len(pts) - 1)
                        x, y = pts[a] * (1 - u) + pts[a + 1] * u
                        s.blob(x, y, r0 + (r1 - r0) * t)
        draw(P())
        im = im.resize((im.width // q, im.height // q), Image.BOX)
        return np.array(im) > 127

    def _crop(self, a):
        if not self.wrap:
            return a
        H, W = self.h * SS, self.w * SS
        return a[H:2 * H, W:2 * W]

    def add(self, draw, height, edge, flat=False, mode='add'):
        """The shape raised by height, rising over edge texels: round, or straight and then flat."""
        m = self.mask(draw)
        d = edt(m) / SS
        x = np.clip(d / edge, 0, 1)
        p = x if flat else np.sqrt(np.clip(1 - (1 - x) ** 2, 0, 1))
        p = self._crop(p) * height
        if mode == 'add':
            self.z = self.z + p
        else:                                       # over: what is below it is covered
            self.z = np.where(self._crop(m), np.maximum(p + mode, 0), self.z)
        return self

    def smooth(self, r):
        self.z = blur(self.z, r * SS, self.wrap)
        return self

    def noise(self, rng, amount, size):
        """Uneven stone."""
        a = rng.normal(size=(self.h * SS, self.w * SS))
        a = blur(a, size * SS, True)
        self.z = self.z + a / a.std() * amount
        return self


def blur(a, r, wrap):
    if r <= 0:
        return a
    n = int(math.ceil(r * 3))
    k = np.exp(-np.arange(-n, n + 1) ** 2 / (2 * r * r))
    k /= k.sum()
    for axis in (0, 1):
        p = np.pad(a, [(n, n) if x == axis else (0, 0) for x in (0, 1)], mode='wrap' if wrap else 'edge')
        a = np.apply_along_axis(lambda v: np.convolve(v, k, 'valid'), axis, p)
    return a


def half(a):
    return (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4


def slopes(z, wrap):
    """How the surface leans at each texel, across and down, from the heights drawn SS times as large."""
    p = np.pad(z, 1, mode='wrap' if wrap else 'edge')
    sx = (p[1:-1, :-2] - p[1:-1, 2:]) * SS / 2
    sy = (p[:-2, 1:-1] - p[2:, 1:-1]) * SS / 2
    sx, sy = half(sx), half(sy)
    return hold(sx, sy)


def hold(sx, sy):
    k = np.maximum(1, np.sqrt(sx * sx + sy * sy) / 0.98)
    return sx / k, sy / k


def ia16(s):
    sx, sy = s
    a = np.clip(np.rint(np.stack([sx, sy], -1) * 127.5 + 127.5), 0, 255).astype(np.uint8)
    return a


def stone(z, wrap, rng, rough=0.06):
    """The stone's brightness, 0 to 1: light where it stands out from what is round it, dark in the cuts."""
    d = z - blur(z, 3 * SS, wrap)
    e = z - blur(z, 1 * SS, wrap)
    v = 0.62 + 0.17 * np.clip(d, -2.5, 1.5) + 0.25 * np.clip(e, -1, 1)
    n = blur(rng.normal(size=z.shape), 0.8 * SS, True)
    n2 = blur(rng.normal(size=z.shape), 6 * SS, True)
    v = v + n / n.std() * rough + n2 / n2.std() * rough
    return np.clip(half(v), 0.08, 1)


# ----------------------------------------------------------------------
#  the reliefs
# ----------------------------------------------------------------------
def panel(seed):
    """A sunk field in a moulded frame."""
    r = Relief(128, 128)
    r.add(lambda p: p.rectangle([(0, 0), (127.9, 127.9)], fill=255), 0, 1)

    def ring(a, b):
        def f(p):
            p.rectangle([(a, a), (128 - a, 128 - a)], fill=255)
            p.rectangle([(b, b), (128 - b, 128 - b)], fill=0)
        return f
    r.add(ring(1.5, 8), 3.4, 3.0)
    r.add(ring(9.5, 12), 1.2, 1.2)
    return r


def done(r, seed, rough=0.35):
    rng = np.random.default_rng(seed)
    r.smooth(0.45)
    r.noise(rng, rough * 0.35, 1.3)
    r.noise(rng, rough, 5)
    return r


def circle(x, y, r, n=40, a0=0.0, a1=2 * math.pi):
    return [(x + r * math.cos(a0 + (a1 - a0) * i / n), y + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def sun():
    r = panel(1)
    c = 64
    for i in range(16):
        a = i * math.pi / 8
        u, v = np.array((math.cos(a), math.sin(a))), np.array((-math.sin(a), math.cos(a)))
        if i % 2 == 0:
            r.add(lambda p: p.polygon([tuple(c + u * 28 + v * 7), tuple(c + u * 49), tuple(c + u * 28 - v * 7)], fill=255), 4.5, 5)
        else:
            q = [tuple(c + u * (27 + 20 * t) + v * 4.0 * math.sin(t * 6.5)) for t in np.linspace(0, 1, 14)]
            r.add(lambda p: p.path(q, 3.4, 0.8), 3.6, 3.0)
    r.add(lambda p: p.blob(c, c, 29), 6, 9, mode=2.0)
    r.add(lambda p: p.path(circle(c, c, 27.0), 1.5), 1.5, 1.4)
    # the face
    r.add(lambda p: p.polygon([(61.5, 50), (66.5, 50), (69.5, 69), (58.5, 69)], fill=255), 4.0, 3.6)        # nose
    for s in (-1, 1):
        r.add(lambda p: p.path([(c + s * 5, 51), (c + s * 11, 47.5), (c + s * 19, 51)], 2.2, 1.4), 2.6, 2.0)   # brow
        r.add(lambda p: p.ellipse([(c + s * 11.5 - 6, 53), (c + s * 11.5 + 6, 60)], fill=255), -1.6, 2.5)
        r.add(lambda p: p.ellipse([(c + s * 11.5 - 4.4, 54), (c + s * 11.5 + 4.4, 59.4)], fill=255), 3.0, 2.4)
        r.add(lambda p: p.blob(c + s * 11.5, 56.7, 1.3), -1.6, 1.2)
        r.add(lambda p: p.blob(c + s * 15, 69, 6.5), 1.8, 6)                                                  # cheek
    r.add(lambda p: p.path([(54, 76), (59, 74.5), (64, 75.5), (69, 74.5), (74, 76)], 1.5), 2.2, 1.4)          # lips
    r.add(lambda p: p.path([(56, 79), (64, 81), (72, 79)], 1.7), 2.4, 1.6)
    r.add(lambda p: p.path([(54, 77.6), (64, 78), (74, 77.6)], 0.6), -1.2, 0.8)
    r.add(lambda p: p.blob(64, 87, 4.5), 1.6, 4)
    for x, y in ((20, 20), (108, 20), (20, 108), (108, 108)):
        flower(r, x, y, 6)
    return done(r, 1)


def flower(r, x, y, k, petals=6):
    for i in range(petals):
        a = 2 * math.pi * i / petals
        r.add(lambda p: p.path([(x + k * 0.35 * math.cos(a), y + k * 0.35 * math.sin(a)), (x + k * 0.95 * math.cos(a), y + k * 0.95 * math.sin(a))], k * 0.2, k * 0.33), k * 0.3, k * 0.3)
    r.add(lambda p: p.blob(x, y, k * 0.32), k * 0.42, k * 0.3)


def serpent():
    r = panel(2)
    pts = []
    for i in range(121):
        t = i / 120
        y = 103 - 74 * t
        x = 64 + 33 * math.sin(t * 3 * math.pi + 0.2) * (1 - 0.25 * t)
        pts.append((x, y))
    n = len(pts)
    r.add(lambda p: p.path(pts, 2.0, 9.0), 7, 7)
    # scales: short cuts across the body
    for i in range(3, n - 6, 2):
        (x0, y0), (x1, y1) = pts[i - 1], pts[i + 1]
        d = np.array((x1 - x0, y1 - y0)) / np.hypot(x1 - x0, y1 - y0)
        s = np.array((-d[1], d[0]))
        w = 2.0 + 7.0 * i / n
        m = np.array(pts[i])
        r.add(lambda p: p.path([tuple(m - s * w - d * w * 0.4), tuple(m + d * w * 0.15), tuple(m + s * w - d * w * 0.4)], 0.75), -1.5, 0.75)
    hx, hy = pts[-1]
    r.add(lambda p: p.polygon([(hx - 11, hy + 3), (hx - 8, hy - 8), (hx + 6, hy - 12), (hx + 22, hy - 5), (hx + 23, hy + 1), (hx + 8, hy + 8)], fill=255), 6, 6, mode=4.5)
    r.add(lambda p: p.blob(hx + 6, hy - 4, 2.6), 2.4, 2.2)
    r.add(lambda p: p.blob(hx + 6.6, hy - 4, 1.0), -1.6, 1)
    r.add(lambda p: p.path([(hx + 22, hy + 1), (hx + 12, hy + 2.6), (hx + 4, hy + 2)], 0.7), -1.8, 0.8)
    r.add(lambda p: p.path([(hx + 23, hy - 1), (hx + 30, hy + 2), (hx + 34, hy - 1)], 0.9), 1.4, 0.9)
    r.add(lambda p: p.path([(hx + 30, hy + 2), (hx + 34, hy + 5)], 0.9), 1.4, 0.9)
    for x, y in ((24, 26), (104, 104), (24, 104)):
        flower(r, x, y, 7, 8)
    return done(r, 2)


def tree():
    r = panel(3)
    rng = np.random.default_rng(33)
    r.add(lambda p: p.path([(64, 112), (62, 94), (65, 78), (64, 66)], 7, 4), 6, 5)
    for s in (-1, 1):
        r.add(lambda p: p.path([(64, 108), (64 + s * 10, 111), (64 + s * 22, 108), (64 + s * 32, 112)], 4, 1.2), 3.6, 3)
        r.add(lambda p: p.path([(64, 104), (64 + s * 8, 113), (64 + s * 17, 114)], 3, 1), 3, 2.4)
    tips = []

    def branch(x, y, a, l, w, depth):
        x2, y2 = x + math.cos(a) * l, y + math.sin(a) * l
        m = ((x + x2) / 2 + math.sin(a) * l * 0.12, (y + y2) / 2 - math.cos(a) * l * 0.12)
        r.add(lambda p: p.path([(x, y), m, (x2, y2)], w, w * 0.68), w * 1.1, w)
        if depth == 0:
            tips.append((x2, y2, a))
            return
        for da in ((-0.62, 0.05, 0.62) if depth == 3 else (-0.45, 0.45)):
            branch(x2, y2, a + da, l * 0.72, w * 0.66, depth - 1)
        tips.append((x2, y2, a + 1.3))
    branch(64, 68, -math.pi / 2, 12, 3.8, 3)
    for s in (-1, 1):
        branch(64, 74, -math.pi / 2 + s * 1.15, 18, 3.0, 2)
    for x, y, a in tips:
        if 15 < x < 113 and 15 < y < 100:
            u = np.array((math.cos(a), math.sin(a)))
            v = np.array((-u[1], u[0]))
            m = np.array((x, y)) + u * 3.6
            q = [tuple(m - u * 4.6), tuple(m + v * 2.7 - u * 0.6), tuple(m + u * 4.8), tuple(m - v * 2.7 - u * 0.6)]
            r.add(lambda p: p.polygon(q, fill=255), 3.2, 2.3, mode=1.6)
            r.add(lambda p: p.path([tuple(m - u * 4), tuple(m + u * 4)], 0.45), -0.9, 0.6)
    return done(r, 3)


def ship():
    r = panel(4)
    r.add(lambda p: p.polygon([(24, 80), (34, 97), (92, 97), (105, 78), (98, 81), (30, 83)], fill=255), 7, 7)
    for i, y in enumerate((86, 90, 94)):
        r.add(lambda p: p.path([(27 + i * 3, y), (60, y + 1), (101 - i * 3, y)], 0.55), -1.3, 0.7)
    r.add(lambda p: p.path([(24, 80), (18, 72), (19, 63), (24, 60), (27, 64)], 2.6, 1.6), 4, 2.4)             # stern
    r.add(lambda p: p.path([(105, 78), (111, 68), (109, 58), (103, 57), (102, 62)], 2.6, 1.7), 4, 2.4)        # stem
    r.add(lambda p: p.path([(64, 82), (64, 20)], 2.2, 1.6), 3.4, 2)
    r.add(lambda p: p.path([(33, 28), (95, 28)], 1.6), 3, 1.6)
    # the sail, full of wind, in stripes
    r.add(lambda p: p.polygon([(35, 29), (93, 29), (97, 45), (95, 66), (64, 70), (33, 66), (31, 45)], fill=255), 8, 16, mode=2.4)
    for i in range(1, 7):
        x = 35 + i * 58 / 7
        r.add(lambda p: p.path([(x, 30), (x + (x - 64) * 0.13, 47), (x + (x - 64) * 0.06, 67)], 0.7), -1.5, 0.8)
    for i in range(9):                                                                                       # shields
        r.add(lambda p: p.blob(34 + i * 7.6, 82, 3.9), 3.4, 3.2, mode=5)
        r.add(lambda p: p.blob(34 + i * 7.6, 82, 1.2), 1.5, 1.1)
    for j, y in enumerate((99, 106, 113)):                                                                   # the sea
        q = [(x, y + 2.6 * math.sin(x * 0.33 + j * 1.9)) for x in range(14, 115, 2)]
        r.add(lambda p: p.path(q, 1.9), 2.6, 1.8)
    r.add(lambda p: p.blob(103, 27, 7), 3, 5)
    return done(r, 4)


def knot():
    r = panel(5)
    c = 64
    strands = []
    for i in range(4):
        a = i * math.pi / 2 + math.pi / 4
        strands.append(circle(c + 21 * math.cos(a), c + 21 * math.sin(a), 25, 64))
    strands.append(circle(c, c, 35, 80))
    for q in strands:
        r.add(lambda p: p.path(q, 4.3), 4.2, 3.9, mode=1.0)
        r.add(lambda p: p.path(q, 0.7), -1.4, 0.8)
    # over and under: at every crossing one strand is drawn again above the other
    k = 0
    for i in range(len(strands)):
        for j in range(i + 1, len(strands)):
            a, b = np.array(strands[i]), np.array(strands[j])
            d = np.hypot(a[:, None, 0] - b[None, :, 0], a[:, None, 1] - b[None, :, 1])
            hit = []
            for m in np.argwhere(d < 1.6):
                if all(np.hypot(*(a[m[0]] - h)) > 6 for h in hit):
                    hit.append(a[m[0]])
                    s = strands[i] if k % 2 else strands[j]
                    at = m[0] if k % 2 else m[1]
                    k += 1
                    n = len(s) - 1
                    q = [s[(at + e) % n] for e in range(-3, 4)]
                    r.add(lambda p: p.path(q, 5.2), 0.6, 0.8, mode=1.0)
                    r.add(lambda p: p.path(q, 4.3), 5.6, 3.9, mode=1.8)
                    r.add(lambda p: p.path(q, 0.7), -1.4, 0.8)
    flower(r, c, c, 9, 8)
    for x, y in ((21, 21), (107, 21), (21, 107), (107, 107)):
        flower(r, x, y, 7)
    return done(r, 5)


def fishes():
    r = panel(6)
    c = np.array((64.0, 64.0))
    for s in (1, -1):
        spine = [c + s * 27 * np.array((math.cos(a), math.sin(a))) * (1, 1) for a in np.linspace(0.15, 2.55, 40)]
        w = [13 * math.sin(math.pi * min(1, (0.16 + t * 0.9))) ** 0.8 + 1.5 for t in np.linspace(0, 1, 40)]
        r.add(lambda p: [p.blob(q[0], q[1], k) for q, k in zip(spine, w)], 8, 10, mode=1.0)
        for i in range(9, 36, 3):
            d = spine[i + 1] - spine[i - 1]
            d = d / np.hypot(*d)
            v = np.array((-d[1], d[0]))
            for j in (-2, -1, 0, 1, 2):
                m = spine[i] + v * w[i] * 0.36 * j + d * (1.6 if j % 2 else 0)
                if abs(j) * 0.36 < 0.8:
                    r.add(lambda p: p.path([tuple(m - v * 2 - d * 0.2), tuple(m - d * 1.9), tuple(m + v * 2 - d * 0.2)][::1], 0.6), -1.3, 0.7)
        tail = spine[-1]
        d = spine[-1] - spine[-4]
        d = d / np.hypot(*d)
        v = np.array((-d[1], d[0]))
        r.add(lambda p: p.polygon([tuple(tail - d * 3), tuple(tail + d * 13 + v * 9), tuple(tail + d * 8), tuple(tail + d * 13 - v * 9)], fill=255), 4, 4)
        head = spine[3]
        out = (head - c) / np.hypot(*(head - c))
        r.add(lambda p: p.blob(*(head + out * 2), 3.2), 2.6, 2.4)
        r.add(lambda p: p.blob(*(head + out * 2), 1.3), -1.8, 1.2)
        g = spine[8]
        d = spine[9] - spine[7]
        d = d / np.hypot(*d)
        v = np.array((-d[1], d[0]))
        r.add(lambda p: p.path([tuple(g - v * 10), tuple(g + d * 3.0), tuple(g + v * 10)], 0.8), -2, 0.9)
        r.add(lambda p: p.path([tuple(spine[18] + out * 9), tuple(spine[21] + out * 21), tuple(spine[27] + (spine[27] - c) / 27 * 11)], 3, 1.5), 3, 2.6)
    r.add(lambda p: p.blob(64, 64, 6), 4, 5)
    for i, (x, y) in enumerate(((20, 20), (108, 20), (20, 108), (108, 108))):
        r.add(lambda p: p.path([(x + (6 - t * 0.09) * math.cos(t * 0.17), y + (6 - t * 0.09) * math.sin(t * 0.17)) for t in range(60)], 1.2), 2.2, 1.2)
    return done(r, 6)


# ----------------------------------------------------------------------
#  what repeats
# ----------------------------------------------------------------------
def brick():
    r = Relief(64, 32, True)
    rng = np.random.default_rng(11)
    for row in range(2):
        for i in range(2):
            x, y = i * 32 + (16 if row else 0), row * 16
            r.add(lambda p: p.rounded_rectangle([(x + 1, y + 1), (x + 30.6, y + 14.6)], radius=6, fill=255), 3.0 + rng.uniform(-.5, .5), 2.6)
    for _ in range(9):
        x, y = rng.uniform(0, 64), rng.uniform(0, 32)
        r.add(lambda p: p.blob(x, y, rng.uniform(1, 2.2)), -0.9, 1.6)
    return done(r, 11, 0.45)


def cobble():
    r = Relief(64, 32, True)
    rng = np.random.default_rng(12)
    pts = [((i + (j % 2) * 0.5) * 12.8 + rng.uniform(-1.6, 1.6), (j + 0.5) * 8 + rng.uniform(-1, 1)) for j in range(4) for i in range(5)]
    y, x = np.mgrid[0:32 * SS, 0:64 * SS] / SS
    d = []
    for px, py in pts:
        dx = (x - px + 32) % 64 - 32
        dy = (y - py + 16) % 32 - 16
        d.append(np.hypot(dx, dy * 1.35))
    d = np.sort(np.array(d), axis=0)
    e = np.clip((d[1] - d[0]) / 7.5, 0, 1)
    r.z = 5.2 * np.sqrt(np.clip(1 - (1 - e) ** 2, 0, 1))
    return done(r, 12, 0.4)


RUNES = [[((0, 0), (0, 12)), ((0, 1), (5, -1)), ((0, 6), (5, 4))], [((0, 0), (0, 12)), ((0, 2), (5, 5), (0, 8))],
         [((0, 0), (0, 12)), ((6, 0), (6, 12)), ((0, 2), (6, 7))], [((3, 0), (3, 12)), ((0, 3), (3, 0), (6, 3))],
         [((0, 0), (0, 12)), ((0, 0), (5, 3), (0, 6), (5, 12))], [((0, 0), (0, 12)), ((0, 4), (6, 8)), ((6, 0), (6, 12)), ((0, 8), (6, 4))]]


def runes():
    r = Relief(64, 32, True)
    for y in (1.8, 30.2):
        r.add(lambda p: p.path([(-4, y), (68, y)], 1.5), 2.6, 1.5)
    for i, k in enumerate((0, 2, 4, 3, 5)):
        for stroke in RUNES[k]:
            q = [(5 + i * 12.8 + x, 9.6 + yy * 1.07) for x, yy in stroke]
            r.add(lambda p: p.path(q, 1.35), -2.3, 1.35)
    r.z = np.maximum(r.z, -2.6)
    return done(r, 13, 0.3)


def frieze():
    """A plait of three strands."""
    r = Relief(64, 32, True)
    for y in (1.6, 30.4):
        r.add(lambda p: p.path([(-4, y), (68, y)], 1.4), 2.4, 1.4)
    n = 192

    def strand(k):
        return [(x / 3.0, 16 + 8.6 * math.sin(2 * math.pi * (x / n + k / 3.0) * 2)) for x in range(-30, n + 31)]
    s = [strand(k) for k in range(3)]
    for q in s:
        r.add(lambda p: p.path(q[::3], 3.0), 3.2, 2.8, mode=0.6)
    # each strand over the next where it goes down, under it where it goes up
    for k in range(3):
        q = s[k]
        for i in range(30, n + 30):
            y0, y1 = q[i - 1][1], q[i + 1][1]
            if abs(q[i][1] - 16) < 5.2 and y1 > y0:
                seg = [q[j] for j in range(max(0, i - 2), i + 3)]
                r.add(lambda p: p.path(seg, 3.0), 4.2, 2.8, mode=1.1)
    return done(r, 14, 0.25)


def coffer():
    r = Relief(64, 32, True)
    for i in range(2):
        x = i * 32

        def f(p, a):
            p.rectangle([(x + a, a), (x + 32 - a, 32 - a)], fill=255)
        r.add(lambda p: f(p, 3), -3.2, 2.2, True)
        r.add(lambda p: f(p, 7), -2.2, 1.8, True)
        flower(r, x + 16, 16, 7.5, 6 if i else 8)
    return done(r, 15, 0.3)


def shaft():
    """One face of a column of eight, 16 texels wide: round, with a roll that climbs 8 texels a face."""
    r = Relief(16, 64, True)
    y, x = np.mgrid[0:64 * SS, 0:16 * SS] / SS
    y, x = y + 0.25, x + 0.25
    u = (y - x * 0.5) % 32
    roll = np.where(u < 13, 3.2 * np.sqrt(np.clip(1 - ((u - 6.5) / 6.5) ** 2, 0, 1)), 0)
    bead = np.where((u > 18) & (u < 27), 2.4 * np.sqrt(np.clip(1 - ((u - 22.5) / 4.5) ** 2 - (((x * 1.0 + u * 0) % 8 - 4) / 4.0) ** 2, 0, 1)), 0)
    r.z = roll + bead
    r.smooth(0.4)
    rng = np.random.default_rng(16)
    r.noise(rng, 0.12, 1.2)
    return r


def shaft_slopes(z):
    sx, sy = slopes(z, True)
    lean = np.tan((np.arange(16) + 0.5 - 8) / 8 * math.pi / 8)      # the face is flat, the column is not
    return hold(sx * 0.9 + lean[None, :], sy)


# ----------------------------------------------------------------------
#  the pictures
# ----------------------------------------------------------------------
BRICK, COBBLE, RUNE, KNOT, COFFER, SHAFT, SUN = range(7)          # then the six reliefs of the side walls
NAMES = ['brick', 'cobbles', 'runes', 'plait', 'coffers', 'shaft', 'sun', 'serpent', 'tree', 'ship', 'knot', 'fishes']


def make_pictures():
    out = []
    for name, f in zip(NAMES, (brick, cobble, runes, frieze, coffer, shaft, sun, serpent, tree, ship, knot, fishes)):
        r = f()
        rng = np.random.default_rng(100 + len(out))
        s = shaft_slopes(r.z) if name == 'shaft' else slopes(r.z, r.wrap)
        c = stone(r.z, r.wrap, rng)
        out.append((name, r.wrap, s, c))
    return out


def level(s, wrap, across=True):
    """Half the size. Leaning surfaces that cancel out leave a flatter one: that is right, seen from afar."""
    if across:
        return half(s[0]), half(s[1])
    return tuple((a[0::2] + a[1::2]) / 2 for a in s)


def i4(c):
    v = np.clip(np.rint(c * 15), 0, 15).astype(np.uint8)
    return ((v[:, 0::2] << 4) | v[:, 1::2]).tobytes()


CUT = 0x29000                                 # normal_maps.n64 keeps the texels in two places: before this one, and from it on


def write_pictures(pics):
    data, table = bytearray(), []
    fars = np.full((96, 64), 0.5)

    def whole(n):                                  # the next n bytes lie on one side of CUT
        while len(data) & 15:
            data.append(0)
        if len(data) < CUT < len(data) + n:
            data.extend(bytes(CUT - len(data)))

    def put(b):
        whole(len(b))
        at = len(data)
        data.extend(b)
        return at
    for name, wrap, s, c in pics:
        h, w = c.shape
        if wrap:
            wide = name != 'shaft'
            n0 = put(ia16(s).tobytes())
            s1 = level(s, True, wide)
            n1 = put(ia16(s1).tobytes())
            c1 = half(c) if wide else (c[0::2] + c[1::2]) / 2
            table.append((w, h, n0, n1, 0, put(i4(c)), put(i4(c1)), 0))
        else:
            a = ia16(s)
            whole(a.nbytes)
            n0 = len(data)
            for ty in range(4):
                for tx in range(2):
                    k = put(a[ty * 32:ty * 32 + 32, tx * 64:tx * 64 + 64].tobytes())
                    n0 = k if tx + ty == 0 else n0
            s1 = level(s, False)
            a = ia16(s1)
            whole(a.nbytes)
            n1 = put(a[:32].tobytes())
            put(a[32:].tobytes())
            n2 = put(ia16(level(s1, False)).tobytes())
            c1 = half(c)
            c2 = half(c1)
            table.append((w, h, n0, n1, n2, put(i4(c1)), put(i4(c2)), 0))
            if name != 'sun':
                k = len(table) - 2 - SUN
                fars[(k >> 1) * 32:(k >> 1) * 32 + 32, (k & 1) * 32:(k & 1) * 32 + 32] = c2
    # BANDS and FARS
    s1 = [level(pics[k][2], True) for k in (RUNE, KNOT)]
    n1 = put(ia16([np.vstack((s1[0][i], s1[1][i])) for i in (0, 1)]).tobytes())
    table.append((32, 32, n1, n1, 0, put(i4(np.vstack([half(pics[k][3]) for k in (RUNE, KNOT)]))), 0, 0))
    table.append((64, 96, 0, 0, 0, put(i4(fars)), 0, 0))
    return bytes(data), table


# ----------------------------------------------------------------------
#  the temple: 6 wide, 4 high, from z = 2 to z = -14
# ----------------------------------------------------------------------
class Mesh:
    def __init__(self, frame, pic, kind, a, b, tile=0):
        self.frame, self.pic, self.kind, self.a, self.b, self.tile, self.quads = frame, pic, kind, a, b, tile, []

    def quad(self, corner, wide, high, s=0.0, t=0.0, tpu=TPU, f=0, cuts=((), (), (), ())):
        """corner: where s and t are smallest. cuts: more vertices on its edges, for JOINS: the first edge's places along s, the
        far edge's along t, the last edge's along s, the near edge's along t."""
        self.quads.append((np.array(corner, float), wide, high, s, t, tpu, f, cuts))
        return self


SLABS = [2.0, -2.0, -6.0, -10.0]                  # each 4 units on from here
COLUMNS = [-2.0, -6.0, -10.0]
WALL_RELIEFS = [[5, 1], [1, 2], [3, 5], [2, 4]]   # left, right, by slab: numbers after SUN


# WHAT A MESH IS (its kind). The room and the columns are cut into runs of slabs, a mesh for every run from slab a to slab b, so that a
# view takes one mesh for what is near and one for what is far, however long the hall is. The normals' meshes have one orientation
# each (the RDP needs its colours for each); the stone's have all of theirs together.
ROOM, COLS, SMOOTH, TILE, HALF, WHOLE, SRELIEF, SROOM, SFAR, SBRICK, SSHAFT = range(11)
BANDS = 12                                        # after the pictures: runes above, plait below, at half size, for what is far
FARS = 13                                         # and the stone of the side walls' reliefs together, a quarter of their size


# JOINS. Two pieces that meet have the same vertices along the edge they share, so that the RDP leaves no pixel between them open. A
# relief near the eye comes in eight tiles, and one farther off in two halves or whole: so the walls have two forms, NEAR with a
# vertex at every corner of a tile and FAR at every corner of a half, and a slab's walls and reliefs are always of one form.
# A mesh's form is its tile (0 far, 1 near; a half: 2 more).
NEAR, FAR = 1, 0
FORMS = ((BRICK, NEAR), (RUNE, NEAR), (KNOT, NEAR), (BRICK, FAR), (BANDS, FAR))


def runs(first, last):
    return [(a, b) for a in range(first, last + 1) for b in range(a, last + 1)]


def temple():
    out = []

    def m(frame, pic, kind, a, b, tile=0):
        out.append(Mesh(frame, pic, kind, a, b, tile))
        return out[-1]

    def at(side, k, u, y):                         # side 0 the left wall, looking along +x, 1 the right
        z = SLABS[k]
        return (-3.0, y, z - u) if side == 0 else (3.0, y, z - 4 + u)

    ends = (0.25, 0.75, 3.25, 3.75)                # the heights at which the end wall's pieces meet its corners

    def walls(e, side, a, b, what, near):          # the run's long pieces in one, so that few triangles make a row of pixels
        n = 4 * (b - a + 1)
        first = b if side else a                   # u grows with z on the right wall, against it on the left
        s = -32 * n                                # the pictures repeat: their coordinates are kept round 0, inside 16 bits

        across = [v for k in range(b - a + 1) for v in ((4 * k + 1, 4 * k + 2, 4 * k + 3) if near else (4 * k + 1, 4 * k + 3))]
        down = (0.5, 1, 1.5) if near else (1,)

        def long(y, high, t=0):
            c = [y - v for v in reversed(ends) if b == 3 and y - high < v < y]
            e.quad(at(side, first, 0, y), n, high, s, t, f=side, cuts=(across if y == 1 else (), () if side else c, across if y - high == 3 else (), c if side else ()))
        if what == BRICK:
            long(0.5, 0.5)
            long(4, 0.5)
            cuts = [0] + [v for k in range(b - a + 1) for v in (4 * k + 1, 4 * k + 3)] + [n]
            for u, v in zip(cuts[::2], cuts[1::2]):
                e.quad(at(side, first, u, 3), v - u, 2, (u % 4) * TPU, 0, f=side, cuts=((), down if v < n else (), (), down if u else ()))
        if what == RUNE:
            long(1, 0.5)
        if what == KNOT:
            long(3.5, 0.5)
        if what == BANDS:
            long(1, 0.5)
            long(3.5, 0.5, 32)

    def end(e, what, near):                        # the end wall round its sun, 2.5 units wide
        z = -14.0
        across, half_ = (1.75, 3, 4.25) if near else (1.75, 4.25), (0.25,)
        down, side = (0.625, 1.25, 1.875) if near else (1.25,), (0.25, 2.25)
        if what == BRICK:
            e.quad((-3, 0.25, z), 6, 0.25, f=2).quad((-3, 4, z), 6, 0.25, f=2)
            e.quad((-3, 3.25, z), 1.75, 2.5, f=2, cuts=((), down, (), side)).quad((1.25, 3.25, z), 1.75, 2.5, f=2, cuts=((), side, (), down))
        if what in (RUNE, BANDS):
            e.quad((-3, 0.75, z), 6, 0.5, f=2, cuts=(across, half_, (), half_))
        if what in (KNOT, BANDS):
            e.quad((-3, 3.75, z), 6, 0.5, 0, 32 if what == BANDS else 0, f=2, cuts=((), half_, across, half_))

    def back(e):
        c = (0.5, 1, 3, 3.5)
        e.quad((3, 4, 2.0), 6, 4, f=3, cuts=((), c, (), c))

    def flat(e, a, b, what):
        n = 4 * (b - a + 1)
        if what == COBBLE:
            e.quad((-3, 0, SLABS[b] - 4), 6, n, -192, -32 * n, f=4)
        else:
            e.quad((-3, 4, SLABS[a]), 6, n, -192, -32 * n, f=5)
    ap = 0.3
    side8 = 2 * ap * math.tan(math.pi / 8)
    order = [0, 7, 3, 9, 1, 8, 2, 6]               # the orientations going round the way s grows

    def shafts(e, k, f):
        n, t = np.array(FRAMES[f][0]), np.array(FRAMES[f][1])
        for x in (-2.2, 2.2):
            # its own scales: 15 texels wide and 64 a unit high. From the middle of the first texel to the middle of the last: past
            # them the RDP mixes the two, which lean opposite ways, and that is a line between two faces
            e.quad(np.array((x, 3.5, COLUMNS[k])) + n * ap - t * side8 / 2, side8, 3.0, 0.5, order.index(f) * 8, None, f)

    def blocks(e, k, f):                           # the columns' feet and heads
        z = COLUMNS[k]
        n, t = np.array(FRAMES[f][0]), np.array(FRAMES[f][1])
        for x in (-2.2, 2.2):
            if f < 4:
                e.quad(np.array((x, 0.5, z)) + n * 0.4 - t * 0.4, 0.8, 0.5, 6.4, 0, f=f)
                e.quad(np.array((x, 4.0, z)) + n * 0.45 - t * 0.45, 0.9, 0.5, 3.2, 0, f=f)
            else:
                y, r = ((0.5, 0.4), (3.5, 0.45))[f - 4]
                e.quad((x - r, y, z - r if f == 4 else z + r), 2 * r, 2 * r, f=f)

    # the normals' meshes: the room
    for a, b in runs(0, 3):
        for what, near in FORMS:
            for side in (0, 1):
                e = m(side, what, ROOM, a, b, near)
                walls(e, side, a, b, what, near)
        for f, what in ((4, COBBLE), (5, COFFER)):
            flat(m(f, what, ROOM, a, b), a, b, what)
        for what, near in FORMS:
            if a == b == 3:
                end(m(2, what, ROOM, 3, 3, near), what, near)
        if a == b == 0:
            back(m(3, BRICK, ROOM, 0, 0))
    # the columns
    for a, b in runs(0, 2):
        for f in range(6):
            e = m(f, BRICK, COLS, a, b)
            for k in range(a, b + 1):
                blocks(e, k, f)
        for f in order:
            e = m(f, SHAFT, COLS, a, b)
            for k in range(a, b + 1):
                shafts(e, k, f)
        e = m(0, SHAFT, SMOOTH, a, b)              # far off: without a map, the normals run from corner to corner
        for k in range(a, b + 1):
            for f in range(6):
                blocks(e, k, f)
            for f in order:
                shafts(e, k, f)
    # the reliefs, in three sizes: eight tiles, two halves, one
    sun = 128 / 2.5
    where = [(side, SUN + WALL_RELIEFS[k][side], k, lambda x, y, s=side, k=k: at(s, k, 1 + x * 2, 3 - y * 2), 2, TPU) for k in range(4) for side in (0, 1)]
    where.append((2, SUN, 3, lambda x, y: (-1.25 + x * 2.5, 3.25 - y * 2.5, -14.0), 2.5, sun))
    for f, pic, k, spot, size, tpu in where:
        for tile in range(8):
            m(f, pic, TILE, k, k, tile).quad(spot((tile & 1) / 2, (tile >> 1) / 4), size / 2, size / 4, tpu=tpu, f=f)
        c, d = (size / 2,), (size / 4,)
        full = (c, (size / 4, size / 2, size * 3 / 4), c, (size / 4, size / 2, size * 3 / 4))
        for h in (0, 1):
            m(f, pic, HALF, k, k, h).quad(spot(0, h / 2), size, size / 2, tpu=tpu, f=f)
            m(f, pic, HALF, k, k, 2 + h).quad(spot(0, h / 2), size, size / 2, tpu=tpu, f=f, cuts=(() if h else c, d, c if h else (), d))
        m(f, pic, WHOLE, k, k).quad(spot(0, 0), size, size, tpu=tpu, f=f, cuts=((), c, (), c))
        m(f, pic, SRELIEF, k, k, NEAR).quad(spot(0, 0), size, size, tpu=tpu, f=f, cuts=full)
        if pic == SUN:                             # (far off the others' stone is SFAR's)
            m(f, pic, SRELIEF, k, k, FAR).quad(spot(0, 0), size, size, tpu=tpu, f=f, cuts=((), c, (), c))
    # the stone's: the room, the reliefs far off; then the columns, a row of two at a time, for they are drawn from far to near
    for a, b in runs(0, 3):
        for what in (COBBLE, COFFER):
            flat(m(0, what, SROOM, a, b), a, b, what)
        for what, near in FORMS:
            e = m(0, what, SROOM, a, b, near)
            for side in (0, 1):
                walls(e, side, a, b, what, near)
            if b == 3:
                end(e, what, near)
            if a == 0 and what == BRICK:
                back(e)
        for near in (FAR, NEAR):
            e = m(0, FARS, SFAR, a, b, near)
            for k in range(a, b + 1):
                for side in (0, 1):
                    n = WALL_RELIEFS[k][side] - 1
                    e.quad(at(side, k, 1, 3), 2, 2, (n & 1) * 32, (n >> 1) * 32, 16.0, f=side, cuts=((1,), (0.5, 1, 1.5), (1,), (0.5, 1, 1.5)) if near else ((), (1,), (), (1,)))
    for k in range(3):
        e = m(0, BRICK, SBRICK, k, k)
        for f in range(6):
            blocks(e, k, f)
        e = m(0, SHAFT, SSHAFT, k, k)
        for f in order:
            shafts(e, k, f)
    return out


def corners(mesh):
    """A mesh's pieces, each its vertices as (place, s, t) in turn: along its first edge from s and t least, and round."""
    for c, wide, high, s, tt, tpu, f, cuts in mesh.quads:
        n, t, b = (np.array(v, float) for v in FRAMES[f])
        ks, kt = (15 / wide, TPU) if tpu is None else (tpu, tpu)
        ring = [(x, 0) for x in (0, *cuts[0])] + [(wide, y) for y in (0, *cuts[1])] + [(x, high) for x in (wide, *reversed(cuts[2]))] + [(0, y) for y in (high, *reversed(cuts[3]))]
        yield ring, [(c + t * x + b * y, s + x * ks, tt + y * kt) for x, y in ring]


@functools.lru_cache(None)
def triangles(ring):
    """A piece's outline cut into triangles, with the least length of cuts; none is flat, though vertices stand on straight edges."""
    n = len(ring)

    @functools.lru_cache(None)
    def best(i, k):
        if k - i < 2:
            return 0.0, ()
        found = None
        for j in range(i + 1, k):
            (ax, ay), (bx, by), (cx, cy) = ring[i], ring[j], ring[k]
            if abs((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) < 1e-9:
                continue
            p, q = best(i, j), best(j, k)
            if p is None or q is None:
                continue
            v = p[0] + q[0] + math.dist(ring[i], ring[j]) + math.dist(ring[j], ring[k])
            if found is None or v < found[0] - 1e-9:
                found = v, p[1] + q[1] + ((i, k, j),)
        return found
    return best(0, n - 1)[1]


def smooth(p, f):
    """The normal, as a colour, at a corner of a far column: its shaft is round; feet and heads lean out a little at their corners."""
    n = np.array(FRAMES[f][0], float)
    x, z = p[0] - (2.2 if p[0] > 0 else -2.2), p[2] - min(COLUMNS, key=lambda c: abs(c - p[2]))
    if 0.5 <= p[1] <= 3.5 and math.hypot(x, z) < 0.34:
        n = np.array((x, 0, z)) / math.hypot(x, z)
    return [int(round(127.5 + 89.25 * v)) for v in n]


def slot(m):
    """Where normal_maps.n64 looks a mesh up (Slot): 16 places for each thing that is drawn, by run (first x 4 + last) or by tile."""
    run = m.a * 4 + m.b
    room = [BRICK, COBBLE, RUNE, KNOT, COFFER, BANDS]
    relief = 8 if m.pic == SUN else m.a * 2 + m.frame
    wall = m.frame + 4 if m.pic == BRICK and m.tile == NEAR and m.frame < 2 else room.index(m.pic) * 6 + m.frame if m.kind == ROOM else 0
    if m.kind == ROOM and m.pic == BRICK and m.tile == NEAR and m.frame == 2:
        run = 14                                   # the end wall's brick, near
    g, r = {ROOM: lambda: (wall, run), COLS: lambda: ((36 if m.pic == BRICK else 42) + m.frame, run),
            SMOOTH: lambda: (52, run), TILE: lambda: (53 + relief, m.tile), HALF: lambda: (53 + relief, (8, 9, 12, 13)[m.tile]),
            WHOLE: lambda: (53 + relief, 10), SRELIEF: lambda: (53 + relief, 11 if m.tile == NEAR else 14), SROOM: lambda: (71 if m.pic == BRICK and m.tile == NEAR else 62 + room.index(m.pic), run),
            SFAR: lambda: (72 if m.tile == NEAR else 68, run), SBRICK: lambda: (69, m.a), SSHAFT: lambda: (70, m.a)}[m.kind]()
    return g * 16 + r


def write_scene(meshes, table):
    head, verts = bytearray(), bytearray()
    size = 16 + 32 * len(table) + 32 * len(meshes)
    for m in meshes:
        vat, count, tris = len(verts), 0, []
        for (ring, q), (*_, f, _) in zip(corners(m), m.quads):
            col = frame_colours(f)[0]
            if m.kind == SMOOTH:
                col = None
            n = [int(round(v * 32767)) for v in FRAMES[f][0]]
            for p, s, t in q:
                verts += struct.pack('>8h', *(int(round(v * 256)) for v in p), *n, int(round(s * 32)), int(round(t * 32)))
                verts += struct.pack('>4B', *(smooth(p, f) if col is None else col), 255)
            tris += [tuple(count + i for i in t) for t in triangles(tuple(ring))]
            count += len(q)
        tat = len(verts)
        for a in tris:
            verts += struct.pack('>3H', *a)
        while len(verts) & 3:
            verts.append(0)
        head += struct.pack('>8i', count, len(tris), size + vat, size + tat, m.frame, m.pic, m.kind, slot(m))
    out = b'NMSC' + struct.pack('>3i', len(table), len(meshes), size)
    assert len({slot(m) for m in meshes}) == len(meshes)
    for e in table:
        out += struct.pack('>8i', *e)
    return out + bytes(head) + bytes(verts)


def orb():
    """A light's glow, 32 x 32, 4 bits brightness, 4 bits alpha."""
    y, x = np.mgrid[0:32, 0:32] - 15.5
    d = np.hypot(x, y) / 15.5
    a = np.clip(1 - d, 0, 1) ** 2.2
    core = np.clip((0.30 - d) / 0.12, 0, 1)
    a = np.clip(a * 0.75 + core, 0, 1)
    return ((np.rint(core * 15).astype(np.uint8) << 4) | np.rint(a * 15).astype(np.uint8)).tobytes()


def sheet(pics, path):
    im = Image.new('RGB', (6 * 200, 4 * 136), (30, 30, 40))
    d = ImageDraw.Draw(im)
    L = np.array((-0.55, -0.6, 0.58))
    for i, (name, wrap, s, c) in enumerate(pics):
        n = np.stack([s[0], s[1], np.ones_like(s[0])], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        lit = np.clip((n @ L), 0, 1) ** 1.0 * c
        g = Image.fromarray((np.clip(lit * 1.3, 0, 1) * 255).astype(np.uint8))
        e = Image.fromarray((np.clip(n * 0.5 + 0.5, 0, 1) * 255).astype(np.uint8))
        x, y = (i % 4) * 300, (i // 4) * 136
        im.paste(g, (x, y))
        im.paste(e, (x + 140, y))
        d.text((x + 4, y + 122), name, fill=(255, 220, 90))
    im.save(path)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else '.'
    pics = make_pictures()
    tex, table = write_pictures(pics)
    meshes = temple()
    scene = write_scene(meshes, table)
    open(out + '/nm_tex.bin', 'wb').write(tex)
    open(out + '/nm_scene.bin', 'wb').write(scene)
    open(out + '/nm_orb.bin', 'wb').write(orb())
    sheet(pics, out + '/nm_sheet.png')
    print('nm_art: %d pictures, %d bytes; %d meshes, %d pieces, %d bytes' % (len(table), len(tex), len(meshes), sum(len(m.quads) for m in meshes), len(scene)))


if __name__ == '__main__':
    main()

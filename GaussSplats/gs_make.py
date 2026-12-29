#!/usr/bin/env python3
"""gs_make.py - the still life of the Gaussian splats demo, made as splats (Python with numpy; Pillow for --look)

    python -I gs_make.py OUT [--look PICTURE]

WHAT IT WRITES into the folder OUT
  gs_splats.bin   the splats as the RSP reads them: 4,096 records of 32 bytes and one empty one
                    +0  x, y, z                 16 bits each, 256ths of a unit
                    +6  axis 1, +12 axis 2, +18 axis 3 (x, y, z each)      2,048ths of a unit: half the splat's size that way
                    +24 red, green, blue, alpha                            +28 nothing
  gs_facts.bin    the same splats as the CPU's sort reads them: 4,096 records of 16 bytes
                    +0  x, y, z, 0              as above
                    +8  the surface's normal, 16,384ths, 0                 0, 0, 0: seen from both sides
  gs_dot.bin      the one picture every splat is drawn with: 32 x 32 texels of 8 bits, a Gaussian that reaches 0 at the edge
  --look          a picture of the result drawn here, for whoever changes the scene

THE SPLATS ARE FITTED TO A MADE SCENE. Nothing here is trained from photographs. The scene is a still life written down as signed
distance shapes (a bowl of fruit, a vase, a pear, a lemon), and as sheets where a thing has no inside (the cloth, the petals,
the leaves). The steps:
  1. every shape is covered with many points on its surface: points from a thin shell round it, moved along the distance's
     slope until they lie on it. Points inside another shape are thrown away.
  2. THE ORDER, which makes any first part of the list a fair picture of the whole: always the point farthest from all those
     taken before, measured in the spacing its shape asks for (small things ask for small splats). 4,096 are taken.
  3. a splat's size is the distance to its neighbours in the list. Its two long axes lie in the surface along its directions
     of least and most curvature: where the surface bends more tightly than the splat is wide, the splat becomes narrow that
     way and longer the other. The third axis, along the normal, is thin.
  4. its colour is the shape's colour averaged over the splat, times a light that does not depend on the viewer: a warm lamp
     with soft shadows, a cool sky, the darkness of corners, a small gloss.
"""
import sys
import os
import numpy as np

TOTAL = 4096
RNG = np.random.default_rng(20231)
LAMP = np.array([0.50, 0.74, 0.45]) / np.linalg.norm([0.50, 0.74, 0.45])


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- distances
def sphere(p, c, r):
    return np.linalg.norm(p - c, axis=-1) - r


def ellipsoid(p, c, r, turn=None):
    q = p - c
    if turn is not None:
        q = q @ turn                                      # into the ellipsoid's own directions (the columns of turn)
    r = np.asarray(r, float)
    k0 = np.linalg.norm(q / r, axis=-1)
    k1 = np.linalg.norm(q / (r * r), axis=-1)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)


def capsule(p, a, b, ra, rb):
    ab = b - a
    t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(p - a - t[..., None] * ab, axis=-1) - lerp(ra, rb, t)


def tube(p, pts, r):
    """round a path of points; r a number a point"""
    d = np.full(p.shape[:-1], 1e9)
    for i in range(len(pts) - 1):
        d = np.minimum(d, capsule(p, pts[i], pts[i + 1], r[i], r[i + 1]))
    return d


def lathe(p, c, prof, thick):
    """a wall of the given thickness along a profile of (radius, height) points turned round the axis through c"""
    q = np.stack([np.hypot(p[..., 0] - c[0], p[..., 2] - c[2]), p[..., 1] - c[1]], -1)
    d = np.full(p.shape[:-1], 1e9)
    for a, b in zip(prof[:-1], prof[1:]):
        ab = b - a
        t = np.clip(((q - a) @ ab) / (ab @ ab), 0, 1)
        d = np.minimum(d, np.linalg.norm(q - a - t[..., None] * ab, axis=-1))
    return d - thick


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return lerp(b, a, h) - k * h * (1 - h)


def curve(points, n):
    """n points on a smooth curve through the given ones (Catmull and Rom)"""
    P = np.array(points, float)
    P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for t in np.linspace(0, len(points) - 1 - 1e-6, n):
        i = int(t)
        f = t - i
        a, b, c, d = P[i], P[i + 1], P[i + 2], P[i + 3]
        out.append(0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3))
    return np.array(out)


def frame(n):
    """three columns: two directions across n, and n"""
    n = unit(np.asarray(n, float))
    a = np.array([0.0, 1.0, 0.0]) if abs(n[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
    u = unit(np.cross(a, n))
    return np.stack([u, np.cross(n, u), n], 1)


def noise(p, f):
    """a smooth value of -1 to 1 that changes about f times a unit"""
    return (np.sin(p[..., 0] * f * 2.1 + 1.3 * np.sin(p[..., 1] * f * 1.7 + 0.4)) + np.sin(p[..., 1] * f * 2.3 + 1.1 * np.sin(p[..., 2] * f * 1.9))
            + np.sin(p[..., 2] * f * 2.0 + 1.2 * np.sin(p[..., 0] * f * 1.6 + 2.0))) / 3.0


# ---------------------------------------------------------------- the scene
# solids: (distance, colour, box low, box high, spacing, gloss)
SOLIDS = []
# sheets: (points and normals from a random generator, colour, spacing, both sides, a distance for the shadows or None)
SHEETS = []


def solid(f, colour, lo, hi, spacing, gloss):
    SOLIDS.append((f, colour, np.array(lo, float), np.array(hi, float), spacing, gloss))


def flat(rgb):
    rgb = np.array(rgb, float)
    return lambda p: np.broadcast_to(rgb, p.shape).copy()


BOWL = np.array([-0.62, 0.0, 0.42])
BOWL_PROFILE = np.array([[0.02, 0.10], [0.38, 0.10], [0.40, 0.04], [0.42, 0.12], [0.70, 0.26], [0.90, 0.50], [0.99, 0.74]])
VASE = np.array([0.98, 0.0, -0.52])
VASE_PROFILE = np.array([[0.02, 0.05], [0.24, 0.05], [0.34, 0.20], [0.41, 0.42], [0.39, 0.64], [0.27, 0.86], [0.18, 1.02], [0.18, 1.14], [0.26, 1.26]])


def bowl_colour(p):
    r = np.hypot(p[..., 0] - BOWL[0], p[..., 2] - BOWL[2])
    y = p[..., 1]
    c = np.broadcast_to(np.array([0.16, 0.36, 0.62]), p.shape).copy()
    a = np.arctan2(p[..., 2] - BOWL[2], p[..., 0] - BOWL[0])
    band = smooth(0.40, 0.44, y) * (1 - smooth(0.60, 0.64, y)) * smooth(-0.2, 0.2, np.sin(a * 12))
    c = lerp(c, np.array([0.90, 0.88, 0.78]), band[..., None])
    c = lerp(c, np.array([0.92, 0.72, 0.30]), smooth(0.70, 0.73, y)[..., None])
    return c


def vase_colour(p):
    y = p[..., 1]
    a = np.arctan2(p[..., 2] - VASE[2], p[..., 0] - VASE[0])
    c = np.broadcast_to(np.array([0.90, 0.87, 0.78]), p.shape).copy()
    wave = 0.44 + 0.09 * np.sin(a * 5)
    c = lerp(c, np.array([0.10, 0.48, 0.46]), (1 - smooth(wave - 0.02, wave + 0.03, y))[..., None])
    ring = smooth(0.80, 0.83, y) * (1 - smooth(0.92, 0.95, y))
    return lerp(c, np.array([0.80, 0.42, 0.16]), ring[..., None])


def orange_colour(p):
    return np.array([0.98, 0.52, 0.08]) * (1 + 0.07 * noise(p, 9.0))[..., None]


def apple(c, tilt, red):
    axis = unit(np.array(tilt, float))
    T = frame(axis)

    def f(p):
        q = (p - c) @ T
        r = np.hypot(q[..., 0], q[..., 1])
        s = np.hypot(r - 0.13, q[..., 2] * 1.03) - 0.215                  # a ring so fat that its hole is a dimple
        return np.where(r < 0.13, np.maximum(np.abs(q[..., 2]) - 0.17 - r * 0.33, s), s) * 0.9

    def col(p):
        q = (p - c) @ T
        t = smooth(0.02, 0.26, q[..., 2] + 0.08 * noise(p, 6.0))
        a = np.array([0.80, 0.09, 0.10]) if red else np.array([0.55, 0.72, 0.16])
        b = np.array([0.92, 0.68, 0.20]) if red else np.array([0.80, 0.80, 0.32])
        return lerp(a, b, (t * 0.75)[..., None])
    return f, col


def scene():
    solid(lambda p: lathe(p, BOWL, BOWL_PROFILE, 0.035), bowl_colour, BOWL + [-1.1, -0.02, -1.1], BOWL + [1.1, 0.80, 1.1], 0.105, 0.5)
    solid(lambda p: lathe(p, VASE, VASE_PROFILE, 0.035), vase_colour, VASE + [-0.5, -0.02, -0.5], VASE + [0.5, 1.32, 0.5], 0.088, 0.6)
    for c, r in (([-0.98, 0.62, 0.62], 0.31), ([-0.36, 0.60, 0.80], 0.30), ([-0.78, 0.58, 0.02], 0.30)):
        c = np.array(c)
        solid(lambda p, c=c, r=r: sphere(p, c, r), orange_colour, c - r - 0.02, c + r + 0.02, 0.105, 0.35)
    for c, t, red in (([-0.24, 0.66, 0.20], [0.4, 1, 0.2], True), ([-0.68, 0.98, 0.46], [-0.3, 1, 0.45], True), ([-1.16, 0.60, 0.16], [-0.6, 1, -0.1], False)):
        c = np.array(c)
        f, col = apple(c, t, red)
        solid(f, col, c - 0.42, c + 0.42, 0.105, 0.55)
        s = c + unit(np.array(t, float)) * 0.10
        e = s + unit(np.array(t, float) + [0.25, 0, 0.1]) * 0.24
        solid(lambda p, s=s, e=e: capsule(p, s, e, 0.022, 0.028), flat([0.34, 0.22, 0.12]), np.minimum(s, e) - 0.05, np.maximum(s, e) + 0.05, 0.075, 0.0)
    # the bananas: two, over the bowl's edge
    for k, (dx, dz, dy) in enumerate(((0.0, 0.0, 0.0), (0.05, 0.17, -0.05))):
        path = curve([[-0.12 + dx, 0.96 + dy, 0.02 + dz], [0.16 + dx, 1.03 + dy, 0.26 + dz], [0.38 + dx, 0.90 + dy, 0.52 + dz], [0.44 + dx, 0.66 + dy, 0.74 + dz]], 14)
        rad = 0.115 * np.sin(np.linspace(0.35, np.pi - 0.25, 14)) ** 0.6

        def banana_colour(p, a=path[0], b=path[-1]):
            t = np.minimum(np.linalg.norm(p - a, axis=-1), np.linalg.norm(p - b, axis=-1))
            c = np.array([0.98, 0.82, 0.20]) * (1 + 0.05 * noise(p, 12.0))[..., None]
            return lerp(np.array([0.36, 0.28, 0.10]), c, smooth(0.06, 0.16, t)[..., None])
        solid(lambda p, a=path, r=rad: tube(p, a, r), banana_colour, path.min(0) - 0.14, path.max(0) + 0.14, 0.095, 0.25)
    # the grapes, in front of the bowl on the cloth
    g = np.random.default_rng(5)
    spots = []
    for _try in range(3000):                               # as many as find room
        t = g.random()
        w = 0.33 * (1 - t) ** 0.6 + 0.05
        layer = 0.13 + (0.20 if g.random() < 0.4 * (1 - t) else 0.0)
        q = np.array([0.38 + t * 0.62, layer, 1.05 + (g.random() - 0.5) * 2 * w + 0.20 * t])
        if all(np.linalg.norm(q - s) > 0.185 for s in spots):
            spots.append(q)
    for q in spots:
        tint = np.array([0.36, 0.12, 0.42]) * (0.85 + 0.4 * g.random()) + np.array([0.10, 0.02, 0.0]) * g.random()
        solid(lambda p, q=q: sphere(p, q, 0.112), flat(tint), q - 0.13, q + 0.13, 0.078, 0.6)
    # the pear and the lemon
    pc = np.array([-1.32, 0.0, -0.78])

    def pear(p):
        return smin(ellipsoid(p, pc + [0, 0.31, 0], [0.34, 0.31, 0.34]), sphere(p, pc + [0.05, 0.70, 0.02], 0.165), 0.24)
    solid(pear, lambda p: lerp(np.array([0.80, 0.76, 0.24]), np.array([0.82, 0.42, 0.18]), smooth(-0.1, 0.9, (p[..., 0] - pc[0]) * 1.8 + 0.3 * noise(p, 5.0))[..., None]) * (1 + 0.05 * noise(p, 14.0))[..., None],
          pc + [-0.45, -0.02, -0.45], pc + [0.45, 0.95, 0.45], 0.105, 0.35)
    solid(lambda p: capsule(p, pc + [0.05, 0.84, 0.02], pc + [0.13, 1.05, 0.05], 0.022, 0.028), flat([0.34, 0.22, 0.12]), pc + [0, 0.78, -0.05], pc + [0.2, 1.10, 0.1], 0.075, 0.0)
    lc = np.array([-0.02, 0.215, -1.18])
    lt = frame([0.9, 0.12, 0.35])
    solid(lambda p: smin(ellipsoid(p, lc, [0.215, 0.215, 0.29], lt), sphere(p, lc + lt[:, 2] * 0.30, 0.045), 0.09), lambda p: np.array([0.99, 0.90, 0.24]) * (1 + 0.05 * noise(p, 13.0))[..., None],
          lc - 0.40, lc + 0.40, 0.095, 0.4)
    flowers()
    cloth()


def petal(base, out, up, length, width, cup, colour, spacing):
    """a sheet: from base along out, bent towards up by cup; colour(u, v) with u 0 at the base and 1 at the tip, v -1 to 1 across"""
    side = unit(np.cross(up, out))

    def make(n, rng):
        u, v = rng.random(n * 2), rng.random(n * 2) * 2 - 1
        half = np.sin(np.pi * np.clip(u, 0, 1) ** 0.75) ** 0.6
        keep = np.abs(v) < half
        u, v = u[keep][:n], v[keep][:n]
        return at(u, v), u, v

    def at(u, v):
        return base + out * (u * length)[..., None] + side * (v * width)[..., None] + up * (cup * length * u * u + 0.35 * width * v * v)[..., None]

    def normal(u, v):
        e = 1e-3
        a = (at(u + e, v) - at(u - e, v))
        b = (at(u, v + e) - at(u, v - e))
        n = unit(np.cross(a, b))
        return np.where((n @ up)[..., None] < 0, -n, n)
    area = length * width * 1.35
    SHEETS.append((make, normal, colour, spacing, True, area, 0.15))


HEADS = [([0.98, 2.28, -0.46], 0, 0.36), ([0.52, 1.98, -0.24], 1, 0.30), ([1.50, 2.02, -0.34], 2, 0.33), ([0.78, 2.02, -1.02], 2, 0.30),
         ([1.36, 2.22, -0.96], 1, 0.30), ([1.12, 1.76, 0.02], 0, 0.30), ([0.40, 1.60, -0.72], 0, 0.27), ([1.66, 1.62, -0.76], 1, 0.27)]


def flowers():
    mouth = VASE + [0, 1.20, 0]
    for k, (h, kind, size) in enumerate(HEADS):
        h = np.array(h)
        face = unit(unit(h - (mouth + [0, 0.1, 0])) + [0, 0.25, 0])
        side = unit(np.array([h[0] - mouth[0], 0, h[2] - mouth[2]]) + 1e-6)
        path = curve([VASE + [0, 0.5, 0] - side * 0.05, mouth + side * 0.10, lerp(mouth, h, 0.6) + side * 0.03, h - face * 0.02], 10)
        solid(lambda p, a=path: tube(p, a, np.full(10, 0.024)), flat([0.24, 0.46, 0.16]), path.min(0) - 0.06, path.max(0) + 0.06, 0.080, 0.1)
        F = frame(face)
        heart = {0: [0.16, 0.10, 0.10], 1: [0.96, 0.76, 0.14], 2: [0.98, 0.88, 0.45]}[kind]
        solid(lambda p, h=h, F=F, s=size: ellipsoid(p, h + F[:, 2] * 0.03, [s * 0.26, s * 0.26, s * 0.17], F), flat(heart), h - size * 0.4, h + size * 0.4, 0.062, 0.1)
        n = {0: 6, 1: 11, 2: 7}[kind]
        for j in range(n):
            a = j * 2 * np.pi / n + k
            out = F[:, 0] * np.cos(a) + F[:, 1] * np.sin(a)
            tilt = {0: 0.42, 1: 0.10, 2: 0.25}[kind]
            out = unit(out + F[:, 2] * tilt)
            up = unit(F[:, 2] - out * (F[:, 2] @ out))
            if kind == 0:
                col = lambda u, v: lerp(np.array([0.35, 0.03, 0.05]), np.array([0.94, 0.16, 0.10]), smooth(0.10, 0.45, u)[..., None])
                petal(h, out, up, size * 1.02, size * 0.50, 0.10, col, 0.088)
            elif kind == 1:
                col = lambda u, v: lerp(np.array([0.86, 0.84, 0.60]), np.array([0.98, 0.97, 0.94]), smooth(0.1, 0.5, u)[..., None])
                petal(h, out, up, size * 1.12, size * 0.23, -0.10, col, 0.072)
            else:
                col = lambda u, v: lerp(np.array([0.92, 0.80, 0.96]), np.array([0.52, 0.28, 0.84]), smooth(0.15, 0.7, u)[..., None])
                petal(h, out, up, size * 1.02, size * 0.38, -0.05, col, 0.082)
    g = np.random.default_rng(11)
    for j in range(9):
        a = j * 2 * np.pi / 9 + 0.3
        out = unit(np.array([np.cos(a), 0.55 + 0.5 * g.random(), np.sin(a)]))
        up = unit(np.array([0, 1, 0]) - out * out[1])
        base = mouth + [0, 0.02, 0] + np.array([np.cos(a), 0, np.sin(a)]) * 0.12
        col = lambda u, v: lerp(np.array([0.13, 0.36, 0.13]), np.array([0.42, 0.62, 0.22]), (0.3 + 0.5 * u - 0.3 * np.abs(v))[..., None])
        petal(base, out, up, 0.52 + 0.2 * g.random(), 0.13, -0.35, col, 0.095)


TABLE = 2.12                                               # the radius where the cloth goes over the edge


def cloth_at(a, r):
    """the cloth's point r units from its middle in direction a: on the table, over the edge, down in folds"""
    d = np.maximum(r - TABLE, 0.0)
    bend = 0.16                                            # over the edge along a quarter of a circle
    ang = np.clip(d / bend, 0, np.pi / 2)
    fall = np.maximum(d - bend * np.pi / 2, 0.0)
    fold = np.sin(a * 13 + 0.7 * np.sin(a * 3)) * 0.13 * smooth(0.0, 0.9, fall) + 0.10 * fall
    rad = np.minimum(r, TABLE) + bend * np.sin(ang) + fold
    y = -bend * (1 - np.cos(ang)) - fall
    p = np.stack([rad * np.cos(a), y, rad * np.sin(a)], -1)
    p[..., 1] += np.where(d > 0, 0.0, 0.014 * noise(p, 1.6)) - 0.01
    return p


def cloth_edge(a):
    return np.minimum(2.52 / np.maximum(np.abs(np.cos(a - 0.4)), np.abs(np.sin(a - 0.4))), 3.18)


def cloth():
    def make(n, rng):
        a = rng.random(n * 4) * 2 * np.pi
        r = np.sqrt(rng.random(n * 4)) * 3.4
        keep = r < cloth_edge(a)
        a, r = a[keep][:n], r[keep][:n]
        return cloth_at(a, r), a, r

    def normal(a, r):
        e = 2e-3
        n = np.cross(cloth_at(a + e, r) - cloth_at(a - e, r), cloth_at(a, r + e) - cloth_at(a, r - e))
        flatpart = r < 0.05
        n = unit(np.where(flatpart[..., None], np.array([0.0, 1.0, 0.0]), n))
        p = cloth_at(a, r)
        out = np.stack([np.cos(a) * (r > TABLE), np.where(r > TABLE, 0.2, 1.0), np.sin(a) * (r > TABLE)], -1)
        return np.where((np.sum(n * out, -1) < 0)[..., None], -n, n)

    def colour(a, r):
        x, z = r * np.cos(a - 0.4), r * np.sin(a - 0.4)
        m = np.maximum(np.abs(x), np.abs(z))
        c = np.broadcast_to(np.array([0.93, 0.90, 0.82]), a.shape + (3,)).copy()
        c = lerp(c, np.array([0.72, 0.16, 0.18]), (smooth(2.14, 2.18, m) * (1 - smooth(2.40, 2.44, m)))[..., None])
        check = smooth(-0.15, 0.15, np.sin(x * np.pi / 0.56)) * 0.5 + smooth(-0.15, 0.15, np.sin(z * np.pi / 0.56)) * 0.5
        return lerp(c, np.array([0.40, 0.55, 0.78]), (check * 0.85 * (1 - smooth(2.05, 2.15, m)))[..., None])
    SHEETS.append((make, normal, colour, 0.128, False, 27.0, 0.0))


# ---------------------------------------------------------------- points, light
def table_distance(p):
    q = np.stack([np.hypot(p[..., 0], p[..., 2]) - TABLE - 0.02, np.abs(p[..., 1] + 0.66) - 0.58], -1)
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(np.max(q, -1), 0)


def all_solids(p, but=-1):
    d = np.full(p.shape[:-1], 1e9)
    for i, (f, _c, lo, hi, _s, _g) in enumerate(SOLIDS):
        if i == but:
            continue
        near = np.all((p > lo - 0.6) & (p < hi + 0.6), -1)
        if near.any():
            d[near] = np.minimum(d[near], f(p[near]))
    return d


def slope(f, p, e=1.5e-3):
    g = np.zeros(p.shape)
    for k in range(3):
        o = np.zeros(3)
        o[k] = e
        g[:, k] = f(p + o) - f(p - o)
    return unit(g)


def light(p, n, albedo, gloss, both, blobs):
    """the light on a point: the same from wherever it is looked at"""
    q = p + n * 0.02
    facing = n @ LAMP
    if both is not None:
        facing = np.where(both, 0.35 + 0.65 * np.abs(facing), facing)
    shade = np.ones(len(p))
    t = np.full(len(p), 0.03)
    for _ in range(40):                                    # towards the lamp: how near does the way pass something
        s = q + LAMP * t[:, None]
        d = np.minimum(all_solids(s), table_distance(s))
        d = np.minimum(d, blobs(s))
        shade = np.minimum(shade, np.clip(7.0 * d / t, 0, 1))
        t += np.clip(d, 0.03, 0.2)
    corner = np.zeros(len(p))
    for k, h in enumerate((0.05, 0.12, 0.24, 0.42)):
        s = p + n * h
        corner += np.clip(h - np.minimum(all_solids(s), table_distance(s)), 0, h) / h * (0.34, 0.28, 0.22, 0.16)[k]
    open_ = np.clip(1 - 0.85 * corner, 0.12, 1)
    lamp = np.clip(facing, 0, 1) * shade
    sky = 0.5 + 0.5 * n[:, 1]
    lit = albedo * (np.array([1.02, 0.93, 0.78]) * (lamp * 0.86)[:, None] + np.array([0.42, 0.46, 0.56]) * (sky * open_ * 0.85)[:, None]
                    + np.array([0.32, 0.27, 0.22]) * (open_ * 0.8)[:, None])
    shine = np.clip(facing, 0, 1) ** 26 * shade * gloss
    return np.clip(lit + shine[:, None] * 0.55, 0, 1)


def gather():
    P, N, S, W, C, G, B = [], [], [], [], [], [], []
    many = 14                                              # candidates for every splat that will be taken, about
    for i, (f, col, lo, hi, spacing, gloss) in enumerate(SOLIDS):
        want, got, h = None, [], spacing * 0.25
        for _ in range(60):
            p = RNG.random((60000, 3)) * (hi - lo) + lo
            d = f(p)
            p = p[np.abs(d) < h]
            for _k in range(4):
                p = p - slope(f, p) * f(p)[:, None]
            p = p[np.abs(f(p)) < 0.002]
            got.append(p)
            if want is None:
                area = len(p) / 60000 * np.prod(hi - lo) / (2 * h)
                want = int(area / spacing ** 2 * many) + 20
            if sum(map(len, got)) >= want:
                break
        p = np.vstack(got)[:want]
        p = p[(all_solids(p, i) > 0.004) & (p[:, 1] > -0.005)]
        n = slope(f, p)
        P.append(p), N.append(n), S.append(np.full(len(p), spacing)), B.append(np.zeros(len(p), bool)), G.append(np.full(len(p), gloss))
        W.append(np.full(len(p), i))
        C.append(np.mean([col(p + spacing * 0.30 * unit(np.cross(n, RNG.normal(size=p.shape)))) for _k in range(8)], 0))
    for j, (make, normal, col, spacing, both, area, lift) in enumerate(SHEETS):
        p, u, v = make(int(area / spacing ** 2 * many) + 20, RNG)
        n = normal(u, v)
        c = col(u, v)
        k = all_solids(p) > (0.004 if both else 0.0)
        P.append(p[k]), N.append(n[k]), S.append(np.full(k.sum(), spacing)), B.append(np.full(k.sum(), both)), G.append(np.full(k.sum(), lift))
        W.append(np.full(k.sum(), 1000 + j)), C.append(c[k])
    return [np.concatenate(x) for x in (P, N, S, W, C, G, B)]


def order(P, N, S, B):
    """always the point farthest from those taken, in its own spacing; two sides of a thin wall are far from each other"""
    best = np.full(len(P), 1e9)
    taken = np.empty(TOTAL, int)
    k = int(np.argmin(np.linalg.norm(P - [0, 0.8, 0], axis=1)))
    for i in range(TOTAL):
        taken[i] = k
        turn = np.where(B | B[k], 0.0, 1.0 - np.clip(N @ N[k], -1, 1))
        d = (((P - P[k]) ** 2).sum(1)) / (S * S) + 3.0 * turn
        best = np.minimum(best, d)
        k = int(np.argmax(best))
    return taken


def axes(P, N, S, W, B):
    """the splats' three half sizes as vectors"""
    A = np.zeros((TOTAL, 3, 3))
    for i in range(TOTAL):
        same = np.where(W == W[i])[0]
        d = np.linalg.norm(P[same] - P[i], axis=1)
        d = d[(N[same] @ N[i] > 0.3) | B[i]] if len(same) > 5 else d
        d = np.sort(d)[1:6]
        gap = np.clip(d.mean() if len(d) >= 3 else S[i], S[i] * 0.55, S[i] * 1.6)
        T = frame(N[i])
        u, v = T[:, 0], T[:, 1]
        if W[i] < 1000:                                    # the shape's own curvature, from its slope a little way off
            f, e = SOLIDS[W[i]][0], gap * 0.4
            q = np.array([P[i] + u * e, P[i] - u * e, P[i] + v * e, P[i] - v * e])
            g = slope(f, q)
            m = np.array([[(g[0] - g[1]) @ u, (g[0] - g[1]) @ v], [(g[2] - g[3]) @ u, (g[2] - g[3]) @ v]]) / (2 * e)
            w, V = np.linalg.eigh((m + m.T) / 2)
            w = np.abs(w)
            u, v = T[:, 0] * V[0, 0] + T[:, 1] * V[1, 0], T[:, 0] * V[0, 1] + T[:, 1] * V[1, 1]
        else:
            w = np.zeros(2)
        half = gap * 1.42
        a = np.minimum(half, 1.15 / np.maximum(w, 1e-6))
        stretch = np.sqrt(np.clip(half * half / (a[0] * a[1]), 1, 2.6))
        a = np.where(a >= half * 0.999, a * stretch, a)
        A[i, 0], A[i, 1], A[i, 2] = u * a[0], v * a[1], N[i] * min(a.min() * 0.26, 0.05)
    return A


def dot():
    g = (np.arange(32) - 15.5) / 15.5
    r2 = g[:, None] ** 2 + g[None, :] ** 2
    edge = np.exp(-2.1)
    return np.clip(np.rint((np.exp(-2.1 * r2) - edge) / (1 - edge) * 255), 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- a look at it, drawn here
def look(path, P, A, C, N, B, sizes=(4096, 1536)):
    from PIL import Image
    tex = dot().astype(float) / 255
    pics = []
    for total in sizes:
        for yaw, pitch, dist in ((25, 20, 6.6), (205, 24, 6.6), (60, 12, 4.2)):
            y, t = np.radians(yaw), np.radians(pitch)
            at = np.array([0.0, 0.62, 0.0])
            eye = at + dist * np.array([np.sin(y) * np.cos(t), np.sin(t), np.cos(y) * np.cos(t)])
            f = unit(at - eye)
            r = unit(np.cross(f, [0, 1, 0]))
            u = np.cross(r, f)
            pic = np.full((240, 320, 3), 0.10)
            focal = 120 / np.tan(np.radians(24))
            grow = (TOTAL / total) ** 0.35
            q = P[:total] - eye
            z = q @ f
            seen = np.where(((-q * N[:total]).sum(1) > -0.10 * dist) | B[:total])[0]
            seen = seen[np.argsort(-z[seen])]
            fill = 0
            for i in seen:
                sx, sy = 160 + focal * (q[i] @ r) / z[i], 120 - focal * (q[i] @ u) / z[i]
                e = np.array([[a @ r - (q[i] @ r) / z[i] * (a @ f), -(a @ u) + (q[i] @ u) / z[i] * (a @ f)] for a in A[i]]) * focal * grow / z[i]
                m = e.T @ e + np.eye(2) * 0.3
                h = np.sqrt(m[1, 1])
                w = np.sqrt(np.linalg.det(m)) / h
                k = m[0, 1] / m[1, 1]
                fill += 4 * w * h
                y0, y1 = max(int(sy - h), 0), min(int(sy + h) + 1, 240)
                x0, x1 = max(int(sx - w - abs(k) * h), 0), min(int(sx + w + abs(k) * h) + 1, 320)
                if y0 >= y1 or x0 >= x1:
                    continue
                Y, X = np.mgrid[y0:y1, x0:x1]
                t_ = (Y - sy) / h
                s_ = (X - sx - k * (Y - sy)) / w
                ok = (np.abs(t_) < 1) & (np.abs(s_) < 1)
                a = np.where(ok, tex[np.clip((t_ * 15.5 + 15.5).astype(int), 0, 31), np.clip((s_ * 15.5 + 15.5).astype(int), 0, 31)], 0)[..., None] * 0.94
                pic[y0:y1, x0:x1] = pic[y0:y1, x0:x1] * (1 - a) + C[i] * a
            print("  look: %d splats, %d drawn, %d pixels filled" % (total, len(seen), fill))
            pics.append(pic)
    rows = [np.hstack(pics[i:i + 3]) for i in range(0, len(pics), 3)]
    Image.fromarray((np.clip(np.vstack(rows), 0, 1) * 255).astype(np.uint8)).save(path)


def main():
    if len(sys.argv) not in (2, 4) or (len(sys.argv) == 4 and sys.argv[2] != "--look"):
        sys.exit(__doc__)
    out = sys.argv[1]
    scene()
    P, N, S, W, C, G, B = gather()
    k = order(P, N, S, B)
    P, N, S, W, C, G, B = (x[k] for x in (P, N, S, W, C, G, B))
    heads = [(np.array(h), s) for h, _k, s in HEADS]

    def blobs(p):                                          # the flowers' shadows: a ball each
        d = np.full(len(p), 1e9)
        for h, s in heads:
            d = np.minimum(d, np.maximum(np.linalg.norm(p - h, axis=-1) - s * 0.75, 0.035))
        return d
    C = light(P, N, C, G, B, blobs)
    A = axes(P, N, S, W, B)
    rec = np.zeros((TOTAL + 1, 16), ">i2")
    rec[:TOTAL, 0:3] = np.rint(P * 256)
    rec[:TOTAL, 3:12] = np.rint(A.reshape(TOTAL, 9) * 2048)
    raw = bytearray(rec.tobytes())
    rgba = np.concatenate([np.rint(C * 255), np.full((TOTAL, 1), 240)], 1).astype(np.uint8)
    for i in range(TOTAL):
        raw[i * 32 + 24:i * 32 + 28] = rgba[i].tobytes()
    facts = np.zeros((TOTAL, 8), ">i2")
    facts[:, 0:3] = rec[:TOTAL, 0:3]
    facts[:, 4:7] = np.where(B[:, None], 0, np.rint(N * 16384))
    if np.abs(P).max() >= 4.0 or np.abs(A).max() >= 8.0:
        sys.exit("a splat lies outside the numbers' range")
    for name, data in (("gs_splats.bin", bytes(raw)), ("gs_facts.bin", facts.tobytes()), ("gs_dot.bin", dot().tobytes())):
        with open(os.path.join(out, name), "wb") as fh:
            fh.write(data)
    print("%d splats: %d on solids, %d on the cloth, %d on petals and leaves" % (TOTAL, (W < 1000).sum(), ((W >= 1000) & ~B).sum(), B.sum()))
    if len(sys.argv) == 4:
        look(sys.argv[3], P, A, C, N, B)


main()

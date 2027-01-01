# sl_cells.py - every splat of the garden, and the dark mesh under them (Python with numpy); for the PureMetal Forge demo SplatGarden
import math
import os
import struct
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sl_make                          # the ground and the things: the same garden

CELL = 4                                # meters


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def gh(x, z):
    r = np.hypot(x, z)
    return .25 * np.sin(x * .35 + 1) * np.sin(z * .3) + np.clip((r - 19) / 6, 0, 1) ** 2 * 3.5 - np.clip((9 - r) / 4, 0, 1) * .9


def scene():
    """every splat: place, three half axes (meters), normal (0: seen from both sides), color with alpha, in 0 to 1"""
    rng = np.random.default_rng(7)
    P, A, N, C = [], [], [], []

    def add(p, n, c, gap, alpha, flat=.25, both=False):
        m = len(p)
        n = unit(n)
        t = np.where(np.abs(n[:, 1:2]) < .9, [[0., 1, 0]], [[1., 0, 0]])
        u = unit(np.cross(t, n))
        v = np.cross(n, u)
        w = 1 + .35 * rng.random((m, 1))
        P.append(p)
        A.append(np.stack([u * gap * w, v * gap / w, n * gap * flat], 1))
        N.append(np.zeros((m, 3)) if both else n)
        C.append(np.concatenate([np.clip(c, 0, 1), np.full((m, 1), alpha)], 1))

    _, things = sl_make.garden()
    things = [((x / 65536 - 27), (z / 65536 - 27), r / 65536, k) for x, z, r, k in things]
    # the ground
    n = int(54 ** 2 / .30 ** 2)
    xz = (rng.random((n, 2)) - .5) * 54
    r = np.hypot(*xz.T)
    x, z = xz[(r > 8) & (r < 27)].T
    e = .05
    nn = np.stack([gh(x - e, z) - gh(x + e, z), np.full_like(x, 2 * e), gh(x, z - e) - gh(x, z + e)], -1)
    path = np.exp(-((np.hypot(x, z) - 15) / 1.1) ** 2)
    add(np.stack([x, gh(x, z) + .02, z], -1), nn, np.array([.10, .22, .13]) * (1 + .5 * rng.random((len(x), 1))) + path[:, None] * np.array([.16, .10, .05]), .30, .94)
    # tufts and flowers
    n = 5000
    t = rng.random(n) * 2 * np.pi
    r = np.where(rng.random(n) < .5, 12.8 - 3 * rng.random(n), 17 + 4 * rng.random(n))
    x, z = r * np.cos(t), r * np.sin(t)
    nn = np.stack([rng.normal(size=n), np.full(n, .5), rng.normal(size=n)], -1)
    c = np.where(rng.random((n, 1)) < .12, [[.75, .55, .95]], np.array([[.16, .34, .16]]) * (1 + rng.random((n, 1))))
    add(np.stack([x, gh(x, z) + .12 + .15 * rng.random(n), z], -1), nn, c, .20, .85, both=True)
    shapes = []
    for x, z, rad, kind in things:
        y = float(gh(x, z))
        if kind == 0:                    # a stone: an ellipsoid as wide as the thing one cannot walk through
            s = np.array([rad, 1.2 + .9 * rng.random(), rad * .85])
            q = np.array([x, y + .8, z])
            n = int(4 * np.pi * (s[0] * s[1] + s[0] * s[2] + s[1] * s[2]) / 3 / .04)
            d = unit(rng.normal(size=(n, 3)))
            p = q + d * s
            k = p[:, 1] > gh(p[:, 0], p[:, 2])
            p, d = p[k], unit(d[k] / s)
            c = np.array([.34, .35, .40]) * (.6 + .7 * rng.random((len(p), 1))) * (.55 + .45 * d[:, 1:2]) + (rng.random((len(p), 1)) < .25) * np.array([.0, .12, .03])
            add(p, d, c, .20, .94)
            shapes.append((0, x, y, z, rad, float(y + .8 + s[1]), s))
        elif kind == 1:                  # a tree: a trunk and a crown of soft clusters
            h = 3.0 + 1.2 * rng.random()
            n = 90
            t, yy = rng.random(n) * 2 * np.pi, rng.random(n) * h
            d = np.stack([np.cos(t), 0 * t, np.sin(t)], -1)
            add(np.array([x, y, z]) + d * (.28 - .03 * yy)[:, None] + np.stack([0 * yy, yy, 0 * yy], -1), d, np.array([.20, .15, .12]) * (.6 + .6 * rng.random((n, 1))), .25, .94)
            for _ in range(7):
                o = np.array([x + rng.normal() * 1.1, y + h + rng.random() * 1.5, z + rng.normal() * 1.1])
                d = unit(rng.normal(size=(170, 3)))
                add(o + d * (1.15 * rng.random((170, 1)) ** .33), d, np.array([.13, .32, .20]) * (.5 + .6 * rng.random((170, 1)) + .5 * np.clip(d[:, 1:2], 0, 1)), .27, .85, both=True)
            shapes.append((1, x, y, z, rad, y + h, None))
        else:                            # a lamp: a post and its light
            p = np.stack([np.full(8, x), y + .15 * np.arange(8), np.full(8, z)], -1)
            add(p, np.tile([0., 0, 1], (8, 1)), np.tile([.16, .13, .11], (8, 1)), .10, .94, 1., True)
            for gap, alpha, col in ((.55, .35, [1, .7, .3]), (.16, .95, [1, .95, .7])):
                add(np.array([[x, y + 1.3, z]]), np.array([[0., 0, 1]]), np.array([col]), gap, alpha, 1., True)
    # mist over the pond
    n = 160
    t, r = rng.random(n) * 2 * np.pi, 10 * np.sqrt(rng.random(n))
    add(np.stack([r * np.cos(t), .2 + .5 * rng.random(n), r * np.sin(t)], -1), np.tile([0., 1, 0], (n, 1)), np.tile([.35, .45, .60], (n, 1)), 1.3, .22, .25, True)
    return [np.concatenate(v) for v in (P, A, N, C)] + [shapes]


def roots(v):
    r = np.floor(np.sqrt(v.astype(float))).astype(np.int64)
    r += (r + 1) ** 2 <= v
    return r - (r * r > v)


# ---------------------------------------------------------------- the dark mesh under the splats
def mesh(shapes):
    """seven meshes of quads: four corners each, (x, y, z in 256ths, color)"""
    def corner(x, y, z, c):
        return struct.pack(">3h2xI", round(x * 256), round(y * 256), round(z * 256), c[0] << 16 | c[1] << 8 | c[2])
    out = []
    for a in (-27, 0):                   # the ground: a coarse grid, a little lower than the splats
        for b in (-27, 0):
            q = []
            for i in range(9):
                for j in range(9):
                    x, z = a + 3 * i, b + 3 * j
                    q.append(b"".join(corner(u, float(gh(u, v)) - .15, v, (20, 37, 24)) for u, v in ((x, z + 3), (x + 3, z + 3), (x + 3, z), (x, z))))
            out.append(q)
    stones = [s for s in shapes if s[0] == 0]
    for half in (stones[:7], stones[7:]):
        q = []
        for _, x, y, z, r, top, s in half:
            rings = []
            for yy, k, c in ((y - .3, .88, (34, 36, 42)), (y + .8, .90, (52, 54, 62)), (y + .8 + s[1] * .75, .55, (66, 68, 78))):
                rings.append([corner(x + r * k * math.cos(i * math.pi / 3), yy, z + r * .85 * k * math.sin(i * math.pi / 3), c) for i in range(6)])
            for lo, hi in zip(rings, rings[1:]):
                q += [lo[(i + 1) % 6] + lo[i] + hi[i] + hi[(i + 1) % 6] for i in range(6)]
            t = rings[2]
            q += [t[3] + t[2] + t[1] + t[0], t[5] + t[4] + t[3] + t[0]]
        out.append(q)
    q = []
    for _, x, y, z, r, top, _s in (s for s in shapes if s[0] == 1):
        c = [(x + .22 * u, z + .22 * v) for u, v in ((1, 0), (0, 1), (-1, 0), (0, -1))]
        for i in range(4):
            (x0, z0), (x1, z1) = c[i], c[(i + 1) % 4]
            q.append(corner(x1, y - .3, z1, (30, 24, 20)) + corner(x0, y - .3, z0, (30, 24, 20)) + corner(x0, top, z0, (44, 36, 30)) + corner(x1, top, z1, (44, 36, 30)))
    for i in range(4):                   # the water
        for j in range(4):
            x, z = -8 + 4 * i, -8 + 4 * j
            q.append(b"".join(corner(u, -.45, v, (24, 36, 58)) for u, v in ((x, z + 4), (x + 4, z + 4), (x + 4, z), (x, z))))
    out.append(q)
    return out

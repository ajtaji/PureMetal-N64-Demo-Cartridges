#!/usr/bin/env python3
"""ls_assets.py - makes the light shafts' scene and pictures (Python with numpy; nothing is read, all is drawn here)

    python -I ls_assets.py <folder>

Writes, into the folder:
  ls_scene.bin   the meshes: a big-endian file, read by LoadScene in light_shafts.n64
                   + 0  the number of parts, 32 bits, and a 0
                   + 8  for each part 32 bytes: vertices, triangles, where its vertices and its triangles stand in the file, its
                        picture (0 - 2), when it is drawn (0 always; the eye's x below 1, over 2 the next number; its z below 3,
                        over 4), that number x 256, and a 0
                   then the vertices, 20 bytes each: x y z (256 is one unit), normal x y z (32767 is 1), colour $RRGGBB, s t (32
                   is one texel), and the triangles, three vertex numbers of 16 bits
  ls_tex.bin     the pictures: three of 64 x 64 x 4 bits grey (2,048 bytes each: masonry, column stone, flagstones), then the
                 sun, 64 x 64 x 8 bits grey, then a speck of dust, 16 x 16 x 8 bits grey
"""
import math
import os
import struct
import sys

import numpy as np

RNG = np.random.default_rng(1207)
TEXELS = 24.0                                    # texels a unit of a wall


class Part:
    """One mesh: quads and triangles with a normal each, their corners counter-clockwise from the front."""

    def __init__(self, picture=0, when=0, edge=0.0):
        self.v, self.t, self.picture, self.when, self.edge = [], [], picture, when, edge
        self.seen = {}

    def face(self, pts, colours, uv=None, normal=None):
        p = [np.array(q, float) for q in pts]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        if np.linalg.norm(n) < 1e-9 and len(p) == 4:
            n = np.cross(p[2] - p[0], p[3] - p[0])
        n = n / max(np.linalg.norm(n), 1e-9)
        if uv is None:
            a = int(np.argmax(np.abs(n)))
            pick = {0: (2, 1), 1: (0, 2), 2: (0, 1)}[a]
            uv = [(q[pick[0]] * TEXELS, -q[pick[1]] * TEXELS if a != 1 else q[2] * TEXELS) for q in p]
        ds = math.floor(min(u for u, _ in uv) / 64) * 64      # kept near 0: a whole repeat less changes nothing
        dt = math.floor(min(w for _, w in uv) / 64) * 64
        at = []
        for k, q in enumerate(p):
            m = n if normal is None else np.array(normal[k], float)
            c = colours[k] if isinstance(colours, list) else colours
            key = (tuple(np.round(q * 256)), tuple(np.round(m * 256)), c, round((uv[k][0] - ds) * 32), round((uv[k][1] - dt) * 32))
            i = self.seen.get(key, -99)                   # a corner like one of the last few is that one: the RSP moves it once
            if i < len(self.v) - 26:
                i = self.seen[key] = len(self.v)
                self.v.append((q, m, c, uv[k][0] - ds, uv[k][1] - dt))
            at.append(i)
        for t in ((0, 1, 2), (0, 2, 3))[:len(p) - 2]:
            t = tuple(at[i] for i in t)
            if len(set(t)) == 3:
                self.t.append(t)


def rgb(c, k=1.0):
    return tuple(int(max(0, min(255, round(x * k)))) for x in c)


STONE = (188, 178, 166)


def prism(part, cx, cz, y0, y1, r0, r1, sides, c0, c1, turn=0.0, cap=False, under=False):
    """An upright column piece: radius r0 at y0, r1 at y1, its shade c0 at the foot and c1 at the head; closed above, below."""
    ring = [(math.sin(turn + 2 * math.pi * i / sides), math.cos(turn + 2 * math.pi * i / sides)) for i in range(sides + 1)]
    for i in range(sides):
        a, b = ring[i], ring[i + 1]
        w = 2 * math.pi * max(r0, r1) / sides * TEXELS
        part.face([(cx + a[0] * r0, y0, cz + a[1] * r0), (cx + b[0] * r0, y0, cz + b[1] * r0),
                   (cx + b[0] * r1, y1, cz + b[1] * r1), (cx + a[0] * r1, y1, cz + a[1] * r1)],
                  [rgb(STONE, c0), rgb(STONE, c0), rgb(STONE, c1), rgb(STONE, c1)],
                  uv=[(i * w, -y0 * TEXELS), (i * w + w, -y0 * TEXELS), (i * w + w, -y1 * TEXELS), (i * w, -y1 * TEXELS)],
                  normal=[(a[0], 0, a[1]), (b[0], 0, b[1]), (b[0], 0, b[1]), (a[0], 0, a[1])])
        if cap:
            part.face([(cx, y1, cz), (cx + a[0] * r1, y1, cz + a[1] * r1), (cx + b[0] * r1, y1, cz + b[1] * r1)], rgb(STONE, c1))
        if under:
            part.face([(cx, y0, cz), (cx + b[0] * r0, y0, cz + b[1] * r0), (cx + a[0] * r0, y0, cz + a[1] * r0)], rgb(STONE, c0 * 0.7))


def column(part, x, z, height=5.5, broken=False, far=False):
    t4, t8 = math.pi / 4, math.pi / 8
    if far:                                                   # seen from more than two bays away: six sides, two pieces
        prism(part, x, z, 0.0, 0.40, 1.02, 1.02, 4, 0.40, 0.55, t4)
        prism(part, x, z, 0.0, height - 0.75, 0.55, 0.49, 6, 0.50, 0.80, 0.0)
        prism(part, x, z, height - 0.75, height, 0.49, 1.00, 4, 0.62, 0.85, t4)
        return
    prism(part, x, z, 0.0, 0.40, 1.02, 1.02, 4, 0.40, 0.55, t4, True)
    if broken:
        prism(part, x, z, 0.40, height, 0.54, 0.50, 8, 0.50, 0.85, t8, True)
        return
    prism(part, x, z, 0.40, height - 0.8, 0.54, 0.48, 8, 0.50, 0.80, t8)
    prism(part, x, z, height - 0.8, height - 0.3, 0.48, 0.82, 8, 0.62, 0.80, t8)
    prism(part, x, z, height - 0.3, height, 1.05, 1.05, 4, 0.72, 0.85, t4, False, True)


def arch(half, spring, rise, n):
    """A pointed arch over 2 x half, from its left foot to its right one: n pieces a side, rise above the springing."""
    r = (half * half + rise * rise) / (2 * half)              # two arcs, their middles on the springing line
    top = math.asin(min(1.0, rise / r))
    left = [(-half + r - r * math.cos(top * i / n), spring + r * math.sin(top * i / n)) for i in range(n + 1)]
    return left + [(-u, y) for u, y in reversed(left[:-1])]


def shade(p, k=1.0):
    """Lighter towards the open top, darker in the corners by the floor; a little different everywhere."""
    chance = math.sin(p[0] * 12.99 + p[1] * 78.23 + p[2] * 37.72) * 43758.5453
    return rgb(STONE, k * (0.46 + 0.028 * min(max(p[1], 0.0), 13.0)) * (0.93 + 0.14 * (chance - math.floor(chance))))


def wall(part, org, along, u0, u1, y0, top, opens=(), thick=0.8, sides=(True, False), n=4):
    """An upright wall from u0 to u1 along a level direction, seen from the side where that direction leads to the right.
    top(u) is its height; opens are pointed openings (middle, half, sill, springing, rise), left to right."""
    al, up = np.array(along, float), np.array([0.0, 1.0, 0.0])
    out = np.cross(al, up)
    org = np.array(org, float)

    def at(u, y, d=0.0):
        return tuple(org + al * u + up * y - out * d)
    front, back = sides                                       # which of its two faces; the openings' thickness goes with the front

    def both(a, b, c, d):                                     # corners (u, y), counter-clockwise from the front
        if abs(a[1] - d[1]) + abs(b[1] - c[1]) < 0.02:
            return
        if front:
            q = [at(*x) for x in (a, b, c, d)]
            part.face(q, [shade(x) for x in q])
        if back:
            q = [at(x[0], x[1], thick) for x in (b, a, d, c)]
            part.face(q, [shade(x) for x in q])

    def inner(a, b):                                          # the opening's own thickness, from a to b
        if not front:
            return
        q = [at(*a), at(a[0], a[1], thick), at(b[0], b[1], thick), at(*b)]
        part.face(q, [shade(x, 0.82) for x in q])
    u = u0
    for mid, half, sill, spring, rise in opens:
        both((u, y0), (mid - half, y0), (mid - half, top(mid - half)), (u, top(u)))
        line = [(mid + x, y) for x, y in arch(half, spring, rise, n)]
        if sill > y0:
            both((mid - half, y0), (mid + half, y0), (mid + half, sill), (mid - half, sill))
            inner((mid - half, sill), (mid + half, sill))
        if spring > sill:
            inner((mid - half, spring), (mid - half, sill))
            inner((mid + half, sill), (mid + half, spring))
        for a, b in zip(line, line[1:]):
            both(a, b, (b[0], top(b[0])), (a[0], top(a[0])))
            inner(b, a)
        u = mid + half
    both((u, y0), (u1, y0), (u1, top(u1)), (u, top(u)))
    q = [at(u0, top(u0)), at(u1, top(u1)), at(u1, top(u1), thick), at(u0, top(u0), thick)]
    if front and not opens and thick > 0:
        part.face(q, [shade(x, 1.1) for x in q])


def bar(part, pts, wide, deep, z, shut=False, edges=False):
    """A stone bar along points (x, y) in a plane of one z: its front or its two edges. (From behind nobody sees it.)"""
    n = len(pts)
    side = []
    for i in range(n):
        a = pts[(i - 1) % n] if shut else pts[max(i - 1, 0)]
        b = pts[(i + 1) % n] if shut else pts[min(i + 1, n - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        m = math.hypot(dx, dy)
        side.append((-dy / m * wide / 2, dx / m * wide / 2))
    for i in range(n if shut else n - 1):
        j = (i + 1) % n
        p, q, s, t = pts[i], pts[j], side[i], side[j]
        l0, l1 = (p[0] + s[0], p[1] + s[1]), (q[0] + t[0], q[1] + t[1])
        r0, r1 = (p[0] - s[0], p[1] - s[1]), (q[0] - t[0], q[1] - t[1])
        for a, b, za, zb, k in ((r0, r1, z, z, 1.0), (l0, l1, z, z - deep, 0.8), (r1, r0, z, z - deep, 0.8)):
            if (k == 1.0) == edges:
                continue
            if k == 1.0:
                f = [(r0[0], r0[1], z), (r1[0], r1[1], z), (l1[0], l1[1], z), (l0[0], l0[1], z)]
            else:
                f = [(a[0], a[1], za), (b[0], b[1], za), (b[0], b[1], zb), (a[0], a[1], zb)]
            part.face(f, [shade(x, k) for x in f])


def floor():
    f = Part(2)
    for zi in range(9):
        for xi in range(4):
            x0, z0, w = -9 + xi * 4.5, zi * 5.0, 4.5
            q = [(x0, 0, z0 + 5), (x0 + w, 0, z0 + 5), (x0 + w, 0, z0), (x0, 0, z0)]
            f.face(q, [rgb(STONE, 0.52 + 0.14 * RNG.random()) for _ in q])
    return f


def ground():
    """The land round it, out to the horizon."""
    f = Part(2)
    grass, far = (92, 100, 66), (132, 112, 94)
    for x0, x1, z0, z1 in ((-90, -9, -90, 90), (9, 90, -90, 90), (-9, 9, -90, 0), (-9, 9, 45, 90)):
        q = [(x0, -0.02, z1), (x1, -0.02, z1), (x1, -0.02, z0), (x0, -0.02, z0)]
        f.face(q, [rgb(far if max(abs(a), abs(b)) > 60 else grass) for a, _, b in q], uv=[(a * 5, b * 5) for a, _, b in q])
    return f


NAVE = 5.5                                       # the arcades stand at x = - 5.5 and 5.5, the outer walls at - 9 and 9
BAY = 6.0                                        # from column to column; the first bay is behind the window's wall


def east_wall():
    """The wall with the great window, across the nave's far end, and the ends of the two aisles."""
    w = Part(0)
    tops = {-9.0: 7.0, -5.5: 9.5, -3.0: 13.4, 0.0: 15.2, 3.0: 13.6, 5.5: 9.0, 9.0: 5.2}
    ks = sorted(tops)

    def top(u):
        return float(np.interp(u, ks, [tops[k] for k in ks]))
    wall(w, (0, 0, 0), (1, 0, 0), -9, 9, 0, top, [(-7.2, 0.6, 2.6, 4.4, 1.2), (0, 3.0, 2.6, 7.2, 5.4), (7.2, 0.6, 2.0, 3.0, 1.0)], 1.0, n=6)
    return w


def tracery(edges):
    """Two upright bars, three small arches, and over them a wheel of stone: their fronts, or their edges, which show only near."""
    t = Part(1, 3 if edges else 0, 22.0)
    z = -0.35

    def put(pts, wide, shut=False):
        bar(t, pts, wide, 0.4, z, shut, edges)
    for x in (-1.0, 1.0):
        put([(x, 2.6), (x, 7.4)], 0.36)
    for m in (-2.0, 0.0, 2.0):
        put([(m + x, y) for x, y in arch(0.94, 6.6, 1.35, 2)], 0.24)
    put([(1.28 * math.cos(math.pi * i / 6), 9.55 + 1.28 * math.sin(math.pi * i / 6)) for i in range(12)], 0.32, True)
    put([(0.36 * math.cos(math.pi * i / 3), 9.55 + 0.36 * math.sin(math.pi * i / 3)) for i in range(6)], 0.2, True)
    for i in range(6):
        c, s = math.cos(math.pi * i / 3), math.sin(math.pi * i / 3)
        put([(0.42 * c, 9.55 + 0.42 * s), (1.2 * c, 9.55 + 1.2 * s)], 0.22)
    put([(-1.0, 7.7), (-1.75, 8.6), (-1.95, 9.9)], 0.24)
    put([(1.95, 9.9), (1.75, 8.6), (1.0, 7.7)], 0.24)
    return t


def columns(x, zs, broken=(), far=False, edge=None):
    """Columns in a row; with an edge, only while the eye's z is below it, or, the far ones, over it."""
    c = Part(1, 0 if edge is None else 4 if far else 3, edge or 0.0)
    for z in zs:
        column(c, x, z, far=far)
    for z, h in broken:
        column(c, x, z, h, True)
    return c


def arcade(side, first, last, upper, inside=True):
    """The wall over the columns, bays first to last - 1; its clerestory, with a window a bay, as far as bay upper - 1.
    side - 1: the left one, seen from the nave with the far end on the right. inside: the face to the nave, with the openings'
    thickness; else the face to the aisle, which only an eye on that side of the wall can see."""
    w = Part(0, 0 if inside else 1 if side < 0 else 2, side * (NAVE - 0.4))
    faces = (inside, not inside)
    if side < 0:
        org, al = (-NAVE + 0.4, 0, 0), (0, 0, -1)
    else:
        org, al = (NAVE - 0.4, 0, 0), (0, 0, 1)
    for b in range(first, last):
        z0, z1 = b * BAY, (b + 1) * BAY
        u0, u1 = (-z1, -z0) if side < 0 else (z0, z1)
        m = (u0 + u1) / 2
        ruin = b == last - 1 and b >= upper
        y1 = 9.0

        def top(u, m=m, ruin=ruin):
            return y1 - (abs(u) - b * BAY) * 0.28 if ruin else y1
        wall(w, org, al, u0, u1, 5.5, top, [(m, 2.45, 5.5, 5.5, 2.3)], 0.8, faces)
        if b < upper:
            h = 12.6 if b < upper - 1 else 12.0
            wall(w, org, al, u0, u1, 9.0, lambda u, b=b, h=h: h - (max(0.0, abs(u) - b * BAY - 2.0) * 0.55 if b == upper - 1 else 0.0),
                 [(m, 0.75, 9.8, 10.6, 0.9)], 0.8, faces, 2)
    return w


def ribs(back):
    """What stands of the roof: arches across the nave, and the vault between the first of them. back: the arches' far faces, seen
    only by an eye that has gone under them."""
    r = Part(0, 3 if back else 0, 18.0)
    line = arch(NAVE - 0.4, 9.6, 4.6, 5)
    inner = arch(NAVE - 0.9, 9.6, 4.1, 5)
    for z in (6.0, 12.0, 18.0):
        for (a, b), (c, d) in zip(zip(line, line[1:]), zip(inner, inner[1:])):
            faces = [([(*c, z + 0.3), (*d, z + 0.3), (*b, z + 0.3), (*a, z + 0.3)], 0.85), ([(*d, z + 0.3), (*c, z + 0.3), (*c, z - 0.3), (*d, z - 0.3)], 0.7)]
            if back:
                faces = [([(*d, z - 0.3), (*c, z - 0.3), (*a, z - 0.3), (*b, z - 0.3)], 0.85)]
            for f, k in faces:
                r.face(f, [shade(x, k) for x in f])
    if not back:
        for z0, z1, pieces in ((0.0, 6.0, range(10)), (6.0, 12.0, (0, 1, 2, 7, 8, 9)), (12.0, 18.0, (0, 1))):
            for i in pieces:
                a, b = line[i], line[i + 1]
                f = [(*b, z1), (*a, z1), (*a, z0), (*b, z0)]
                r.face(f, [shade(x, 0.55) for x in f])
    return r


def aisle_left(first, last):
    w = Part(0)
    for b in range(first, last):
        wall(w, (-9, 0, 0), (0, 0, -1), -(b + 1) * BAY, -b * BAY, 0, lambda u: 7.0 - 0.6 * math.sin(u * 0.9) - 0.05 * abs(u),
             [(-(b + 0.5) * BAY, 0.8, 2.2, 4.2, 1.3)], 0.7, n=2)
    return w


def aisle_right():
    """The right one has fallen: a low, broken rest of it."""
    w = Part(0)
    hs = [4.6, 3.0, 1.7, 1.2, 1.9, 0.9, 1.4, 0.7, 0.5]
    for i in range(8):
        wall(w, (9, 0, 0), (0, 0, 1), i * 5.0, i * 5.0 + 5.0, 0, lambda u, i=i: hs[i] + (hs[i + 1] - hs[i]) * (u - i * 5.0) / 5.0, (), 0.7)
    return w


def rubble(first, last):
    """Fallen stones with a z from first to last."""
    r = Part(1)
    for x, z, s in ((4.2, 26.5, 0.55), (6.2, 27.8, 0.8), (5.0, 32.4, 0.6), (7.2, 22.0, 0.5), (3.4, 30.2, 0.35), (-3.9, 33.4, 0.4), (7.0, 34.5, 0.9),
                    (-4.0, 3.4, 0.45), (3.0, 2.0, 0.5), (6.9, 16.0, 0.6), (4.0, 38.0, 0.5), (-6.8, 38.2, 0.7), (-3.0, 20.6, 0.3), (2.6, 14.2, 0.28)):
        if not first <= z < last:
            continue
        prism(r, x, z, -0.05, s * (0.8 + 0.7 * RNG.random()), s * 1.2, s * (0.7 + 0.4 * RNG.random()), 4, 0.42, 0.72, 6.28 * RNG.random(), True)
    if first == 0:
        return r
    # a fallen drum
    ring = [(0.5 * math.cos(math.pi * i / 4), 0.5 + 0.5 * math.sin(math.pi * i / 4)) for i in range(9)]
    a, b = np.array([2.2, 0, 25.0]), np.array([4.6, 0, 23.6])
    d = (b - a) / np.linalg.norm(b - a)
    e = np.cross(d, [0, 1, 0])
    for i in range(8):
        (u0, y0), (u1, y1) = ring[i], ring[i + 1]
        f = [a + e * u0 + [0, y0, 0], b + e * u0 + [0, y0, 0], b + e * u1 + [0, y1, 0], a + e * u1 + [0, y1, 0]]
        if np.dot(np.cross(f[1] - f[0], f[2] - f[0]), e * (u0 + u1) + [0, y0 + y1 - 1, 0]) < 0:
            f = [f[1], f[0], f[3], f[2]]
        r.face([tuple(x) for x in f], [shade(x, 1.0) for x in f])
        for end, way in ((a, -1), (b, 1)):                    # its two ends
            f = [end + [0, 0.5, 0], end + e * u0 + [0, y0, 0], end + e * u1 + [0, y1, 0]]
            if np.dot(np.cross(f[1] - f[0], f[2] - f[0]), d * way) < 0:
                f = [f[0], f[2], f[1]]
            r.face([tuple(x) for x in f], [shade(x, 0.9) for x in f])
    return r


def sky():
    """A dome of radius 1 round the eye, the sun's bearing at - z; its colours are all the light it has."""
    s = Part()
    rows = [-0.06, 0.05, 0.20, 0.45, 0.85, 1.5707]
    n = 14

    def colour(e, a):
        near = (0.5 + 0.5 * math.cos(a)) ** 1.6
        up = max(0.0, min(1.0, e / 1.1)) ** 0.6
        low = np.array([206, 132, 96]) * near + np.array([118, 104, 128]) * (1 - near)
        high = np.array([92, 112, 158]) * near + np.array([52, 66, 116]) * (1 - near)
        return rgb(low * (1 - up) + high * up)
    for r in range(len(rows) - 1):
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            p = [(a0, rows[r]), (a1, rows[r]), (a1, rows[r + 1]), (a0, rows[r + 1])]
            pts = [(math.sin(a) * math.cos(e), math.sin(e), -math.cos(a) * math.cos(e)) for a, e in p]
            if r == len(rows) - 2:
                pts, p = pts[:3], p[:3]
            s.face(pts, [colour(e, a) for a, e in p], uv=[(0, 0)] * len(pts))
    return s


def dust(n):
    """n specks in a box of 6 x 6 x 6, a small square each that looks along z; the program sets such boxes side by side."""
    d = Part()
    for _ in range(n):
        x, y, z = RNG.random(3) * 6
        r = 0.018 + 0.024 * RNG.random()
        d.face([(x - r, y - r, z), (x + r, y - r, z), (x + r, y + r, z), (x - r, y + r, z)], (255, 255, 255), uv=[(0, 16), (16, 16), (16, 0), (0, 0)])
    return d


def scene():
    """The parts, in the order they are drawn after the sky: what stands near and hides much first. The two of dust come last."""
    left, right = (6, 12, 18), (6, 12, 18)
    return [sky(), columns(-NAVE, (30, 36)), columns(-NAVE, (24,)), columns(NAVE, (24,), ((30, 1.8), (36, 1.2))),
            columns(-NAVE, left, edge=32.0), columns(NAVE, right, edge=32.0), columns(-NAVE, left, far=True, edge=32.0), columns(NAVE, right, far=True, edge=32.0),
            arcade(-1, 5, 6, 5), arcade(-1, 3, 5, 5), arcade(1, 2, 4, 3), arcade(-1, 0, 3, 5), arcade(1, 0, 2, 3),
            arcade(-1, 3, 6, 5, False), arcade(-1, 0, 3, 5, False), arcade(1, 2, 4, 3, False), arcade(1, 0, 2, 3, False),
            ribs(False), ribs(True), east_wall(), tracery(False), tracery(True), aisle_left(0, 3), aisle_left(3, 6), aisle_right(),
            rubble(0, 24), rubble(24, 50), floor(), ground(), dust(24), dust(24)]


def write_scene(path, parts):
    head, body = struct.pack(">ii", len(parts), 0), b""
    at = 8 + 32 * len(parts)
    for p in parts:
        assert 0 < len(p.v) <= 2048, len(p.v)
        v = b""
        for q, n, c, s, t in p.v:
            v += struct.pack(">hhh", *[int(round(x * 256)) for x in q])
            v += struct.pack(">hhh", *[int(round(x * 32767)) for x in n])
            v += struct.pack(">i", (c[0] << 16) | (c[1] << 8) | c[2])
            v += struct.pack(">hh", int(round(s * 32)), int(round(t * 32)))
        t = b"".join(struct.pack(">HHH", *q) for q in p.t)
        t += bytes(-len(t) % 8)
        v += bytes(-len(v) % 8)
        head += struct.pack(">8i", len(p.v), len(p.t), at, at + len(v), p.picture, p.when, int(round(p.edge * 256)), 0)
        body += v + t
        at += len(v) + len(t)
    with open(path, "wb") as f:
        f.write(head + body)
    return at


# ---------------------------------------------------------------------- the pictures
def noise(n, cells, seed):
    """Smooth noise that repeats, n x n, 0 to 1."""
    g = np.random.default_rng(seed).random((cells, cells))
    x = np.arange(n) * cells / n
    i, f = x.astype(int), x - x.astype(int)
    f = f * f * (3 - 2 * f)
    j = (i + 1) % cells
    top = g[np.ix_(i, i)] * (1 - f) + g[np.ix_(i, j)] * f
    bot = g[np.ix_(j, i)] * (1 - f) + g[np.ix_(j, j)] * f
    return top * (1 - f[:, None]) + bot * f[:, None]


def rough(seed):
    return 0.5 * noise(64, 8, seed) + 0.3 * noise(64, 16, seed + 1) + 0.2 * noise(64, 32, seed + 2)


def masonry():
    a = 0.70 + 0.30 * rough(1)
    r = np.random.default_rng(5)
    for course in range(4):
        y0, off = course * 16, (course % 2) * 16 + (course // 2) * 6
        for b in range(2):
            x = (np.arange(32) + off + b * 32) % 64
            a[y0:y0 + 16, x] *= 0.84 + 0.2 * r.random()
            a[y0:y0 + 16, x[0]] *= 0.62
            a[y0:y0 + 16, x[1]] *= 1.05
        a[y0, :] *= 0.62
        a[y0 + 1, :] *= 1.06
    return a


def drum():
    a = 0.76 + 0.24 * rough(21)
    a[0:2, :] *= 0.72
    a *= 0.94 + 0.06 * np.cos(np.arange(64) / 64 * 2 * math.pi * 4)[None, :]
    return a


def flags():
    a = 0.66 + 0.34 * rough(41)
    r = np.random.default_rng(9)
    for y0, x0, h, w in ((0, 0, 32, 40), (0, 40, 32, 24), (32, 0, 32, 24), (32, 24, 32, 40)):
        a[y0:y0 + h, x0:x0 + w] *= 0.82 + 0.2 * r.random()
        a[y0:y0 + h, x0] *= 0.6
        a[y0, x0:x0 + w] *= 0.6
    return a


def grey4(a):
    a = np.clip(np.round(a * 15), 0, 15).astype(int)
    return bytes(((a[:, 0::2] << 4) | a[:, 1::2]).astype(np.uint8).tobytes())


def ball(n, f):
    y, x = np.mgrid[0:n, 0:n] - (n - 1) / 2
    return np.clip(np.round(255 * f(np.sqrt(x * x + y * y) / (n / 2 - 1))), 0, 255).astype(np.uint8).tobytes()


def sun(d):
    core = np.clip((0.23 - d) / 0.05, 0, 1)
    glow = np.clip(1 - d, 0, 1) ** 2.6 * 0.8
    return np.maximum(core, glow)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = sys.argv[1]
    parts = scene()
    size = write_scene(os.path.join(out, "ls_scene.bin"), parts)
    pics = grey4(masonry()) + grey4(drum()) + grey4(flags()) + ball(64, sun) + ball(16, lambda d: np.clip(1 - d, 0, 1) ** 1.2)
    with open(os.path.join(out, "ls_tex.bin"), "wb") as f:
        f.write(pics)
    print("the scene: %d parts, %d vertices, %d triangles, %d bytes; the pictures: %d bytes"
          % (len(parts), sum(len(p.v) for p in parts), sum(len(p.t) for p in parts), size, len(pics)))


if __name__ == "__main__":
    main()

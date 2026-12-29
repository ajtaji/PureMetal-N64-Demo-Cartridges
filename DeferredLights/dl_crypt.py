#!/usr/bin/env python3
"""dl_crypt.py - the art of the deferred lights demo: the crypt, its stone, the lights' paths, the lights' picture.

    python -I dl_crypt.py OUT_FOLDER [--room]          (needs Pillow and numpy; reads nothing, downloads nothing)

--room makes a plain room with two columns in the crypt's place: the first test of the buffers.

IT WRITES
  dl_scene.bin   the stone as pieces of mesh, big endian:
                   the number of pieces of the colour buffer's scene, of the normals' scene, of the colour's far scene, of the normals' far
                            scene (32 bits each); the pieces come in this order
                   a piece: vertices, triangles, where its vertices are, where its triangles are, its stone (0 - 3),
                            its cell (3 x its slice of the hall, 0 - 4, + 0 the west aisle, 1 the nave, 2 the east), 0, 0 (32 bits each)
                   a vertex, 20 bytes: x y z in 256ths of a unit, the normal x y z (32,767 is 1), S T in 32nds of a texel
                            (16 bits each), its shade red green blue and 0 (8 bits each)
                   a triangle: three vertex numbers of its piece (16 bits each), counter-clockwise from the front
  dl_stone.bin   four pictures of 64 x 64 in 16 colours (2,048 bytes each), then their four palettes (32 bytes each)
  dl_orb.bin     a round glow, 16 x 16, 8 bits a texel (4 of light, 4 of cover)
  dl_paths.bin   64 lights' paths of 64 bytes; dl_lights.n64 lists the fields

THE CRYPT, 16 x 4.3 x 20 units: a nave 6 wide between two aisles 5 wide, 5 bays of 4 along them, a groin vault over each of the
15 bays, 8 free columns, half columns on the walls, a tomb in every second bay of the aisles. A unit is about a metre.
"""
import math
import struct
import sys

import numpy as np
from PIL import Image

FLOOR, WALL, VAULT, CARVED = 0, 1, 2, 3
TEXELS = 32.0                                   # texels a unit
SPRING, CROWN = 2.3, 4.3                        # where the vaults begin, and their top
BAYS = 5
BAY = 4.0
SHADE_MOST, STONE_MOST = 0.95, 0.755           # the brightest shade and texel. The last multiplication is stone x light x 2, and the RDP turns
                                                # 1.5 and more into 0: with full light the stone must stay under 0.75, its dither included
LINES_X = [-8.0, -3.0, 3.0, 8.0]                # wall, column line, column line, wall
Z0 = -BAY * BAYS / 2


class Piece:
    def __init__(self, stone, part):
        self.stone, self.part, self.v, self.t = stone, part, [], []

    def grid(self, pts, nrm, uv, shade):
        """A patch: pts[i][j], nrm[i][j], uv[i][j] (units), shade[i][j] (0 - 1). The winding follows the normals."""
        rows, cols = len(pts), len(pts[0])
        us = min(u for r in uv for u, _ in r)
        vs = min(v for r in uv for _, v in r)
        us, vs = math.floor(us / 2) * 2, math.floor(vs / 2) * 2         # 2 units are one repeat of the picture
        base = len(self.v)
        for i in range(rows):
            for j in range(cols):
                n = np.array(nrm[i][j], float)
                n = n / np.linalg.norm(n)
                u, v = uv[i][j]
                self.v.append((np.array(pts[i][j], float), n, (u - us) * TEXELS, (v - vs) * TEXELS, shade[i][j]))
        for i in range(rows - 1):
            for j in range(cols - 1):
                a, b = base + i * cols + j, base + i * cols + j + 1
                c, d = b + cols, a + cols
                self.tri(a, b, c)
                self.tri(a, c, d)

    def tri(self, a, b, c):
        pa, pb, pc = self.v[a][0], self.v[b][0], self.v[c][0]
        n = np.cross(pb - pa, pc - pa)
        if np.linalg.norm(n) < 1e-6:
            return
        if n @ (self.v[a][1] + self.v[b][1] + self.v[c][1]) < 0:
            b, c = c, b
        self.t.append((a, b, c))


class Scene:
    """The stone in cells: 5 slices along the hall x west aisle, nave, east aisle. A cell has a piece for each of its stones, or,
    in the plain scene (the normals' one, which needs no texture), one piece. Each of the two has a far scene, the same shapes in
    both, with fewer triangles for the cells where they are small (deferred_lights.n64, Cells, says which)."""
    def __init__(self, kind="near"):
        self.p, self.kind, self.plain, self.far = {}, kind, kind.startswith("plain"), kind.endswith("far")

    def at(self, stone, z, x):
        part = min(BAYS - 1, max(0, int((z - Z0) / BAY)))
        side = 0 if x < LINES_X[1] - 0.5 else 2 if x > LINES_X[2] + 0.5 else 1
        stone = 0 if self.plain else stone
        return self.p.setdefault((part * 3 + side, stone), Piece(stone, part * 3 + side))

    def pack(self):
        """The pieces' table without the places of their numbers, and the numbers."""
        keys = sorted(self.p)
        table, body = [], b""
        nv = nt = 0
        for k in keys:
            p = self.p[k]
            v = b""
            for pos, n, s, t, c in p.v:
                xyz = [int(round(q * 256)) for q in pos]
                nn = [int(round(q * 32767)) for q in n]
                s, t = int(round(s * 32)), int(round(t * 32))
                if max(abs(s), abs(t)) > 32767:
                    raise SystemExit("a texture coordinate is too large")
                g = max(0.0, min(SHADE_MOST, c))
                rgb = [int(255 * g), int(255 * g), int(255 * g)]
                v += struct.pack(">8h4B", *xyz, *nn, s, t, *rgb, 0)
            tr = b"".join(struct.pack(">3H", *q) for q in p.t)
            tr += b"\0" * (-len(tr) % 4)
            if len(p.v) > 2048:
                raise SystemExit("a piece has too many vertices")
            table.append((len(p.v), len(p.t), len(body), len(body) + len(v), p.stone, p.part))
            body += v + tr
            nv, nt = nv + len(p.v), nt + len(p.t)
        print("%s: %d pieces, %d vertices, %d triangles" % ({"near": "the scene", "plain": "the normals' scene", "far": "the far scene", "plain far": "the normals' far scene"}[self.kind], len(keys), nv, nt))
        return table, body


def write(path, scenes):
    parts = [s.pack() for s in scenes]
    data = struct.pack(">4i", len(parts[0][0]), len(parts[1][0]), len(parts[2][0]), len(parts[3][0]))
    at = 16 + 32 * sum(len(t) for t, _ in parts)
    for table, body in parts:
        data += b"".join(struct.pack(">8i", nv, nt, at + a, at + c, stone, cell, 0, 0) for nv, nt, a, c, stone, cell in table)
        at += len(body)
    data += b"".join(body for _, body in parts)
    open(path, "wb").write(data + b"\0" * (-len(data) % 8))


def flat(scene, stone, o, u, v, n, nu, nv, uo=(0, 0), shade=None, z=None):
    """A flat rectangle from corner o along u and v, cut nu x nv."""
    o, u, v = (np.array(q, float) for q in (o, u, v))
    lu, lv = np.linalg.norm(u), np.linalg.norm(v)
    pts = [[o + u * i / nu + v * j / nv for i in range(nu + 1)] for j in range(nv + 1)]
    uv = [[(uo[0] + lu * i / nu, uo[1] + lv * j / nv) for i in range(nu + 1)] for j in range(nv + 1)]
    sh = [[shade(p) if shade else 0.9 for p in r] for r in pts]
    zz = z if z is not None else float((o + u / 2 + v / 2)[2])
    scene.at(stone, zz, float((o + u / 2 + v / 2)[0])).grid(pts, [[n] * (nu + 1) for _ in range(nv + 1)], uv, sh)


def box(scene, stone, lo, hi, z, top=True, shade=0.95, low=0.55):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    sh = lambda p: low + (shade - low) * min(1.0, (p[1] - y0) / max(0.01, y1 - y0) + 0.2)
    h = (0, y1 - y0, 0)
    flat(scene, stone, (x0, y0, z1), (x1 - x0, 0, 0), h, (0, 0, 1), 1, 1, shade=sh, z=z)
    flat(scene, stone, (x1, y0, z0), (x0 - x1, 0, 0), h, (0, 0, -1), 1, 1, shade=sh, z=z)
    flat(scene, stone, (x1, y0, z1), (0, 0, z0 - z1), h, (1, 0, 0), 1, 1, shade=sh, z=z)
    flat(scene, stone, (x0, y0, z0), (0, 0, z1 - z0), h, (-1, 0, 0), 1, 1, shade=sh, z=z)
    if top:
        flat(scene, stone, (x0, y1, z0), (x1 - x0, 0, 0), (0, 0, z1 - z0), (0, 1, 0), 1, 1, shade=lambda p: shade, z=z)


def turned(scene, stone, cx, cz, prof, z, sides=8, a0=0.0, a1=2 * math.pi):
    """A round body: prof is [(radius, y, shade)]; each pair of neighbours is a band with its own normals."""
    n = max(2, int(round(sides * (a1 - a0) / (2 * math.pi))))
    for (r0, y0, s0), (r1, y1, s1) in zip(prof, prof[1:]):
        dy, dr = y1 - y0, r1 - r0
        ln = math.hypot(dy, dr)
        pts, nrm, uv, sh = [], [], [], []
        for r, y, s, v in ((r0, y0, s0, 0.0), (r1, y1, s1, ln)):
            row, nr, uu, ss = [], [], [], []
            for k in range(n + 1):
                a = a0 + (a1 - a0) * k / n
                c, si = math.cos(a), math.sin(a)
                row.append((cx + r * c, y, cz + r * si))
                nr.append((c * dy / ln, -dr / ln, si * dy / ln))
                uu.append((4.0 * k / sides, y0 + v))
                ss.append(s)
            pts.append(row), nrm.append(nr), uv.append(uu), sh.append(ss)
        scene.at(stone, z, cx).grid(pts, nrm, uv, sh)


def rise(t):
    """The vault's height over its springing at t = -1 .. 1 across it: half an ellipse."""
    return (CROWN - SPRING) * math.sqrt(max(0.0, 1.0 - t * t))


STEPS = [-1.0, -0.72, 0.0, 0.72, 1.0]           # where a vault's arc is cut: about even along it


def vault(scene, x0, x1, z0, z1):
    """A groin vault: two barrels through each other; four webs, each a part of one barrel, meeting on the diagonals."""
    cx, cz, hx, hz = (x0 + x1) / 2, (z0 + z1) / 2, (x1 - x0) / 2, (z1 - z0) / 2
    zz = (z0 + z1) / 2
    top = CROWN - SPRING
    for axis in (0, 1):
        # axis 0: the webs at the two x ends, parts of the barrel that runs along x: its arc goes across z
        for side in (-1, 1):
            rows, nrm, uv, sh = [], [], [], []
            for t in STEPS:
                y = SPRING + rise(t)
                # the web reaches from the bay's edge (1) to the diagonal (|t|)
                row, nr, uu, ss = [], [], [], []
                for e in (1.0, abs(t)):
                    if axis == 0:
                        p = (cx + side * e * hx, y, cz + t * hz)
                        n = (0.0, -math.sqrt(max(0.0, 1 - t * t)) / top - 1e-3, -t / hz)
                        q = (side * e * hx, math.asin(t) * 1.6)
                    else:
                        p = (cx + t * hx, y, cz + side * e * hz)
                        n = (-t / hx, -math.sqrt(max(0.0, 1 - t * t)) / top - 1e-3, 0.0)
                        q = (side * e * hz, math.asin(t) * 2.0)
                    row.append(p), nr.append(n), uu.append(q)
                    ss.append(0.62 + 0.3 * math.sqrt(max(0.0, 1 - t * t)))
                rows.append(row), nrm.append(nr), uv.append(uu), sh.append(ss)
            scene.at(VAULT, zz, cx).grid(rows, nrm, uv, sh)


def rib(scene, a, b, wide, deep, z):
    """An arch from a to b (x, z), under the vaults' edge: its under side and its two faces."""
    a, b = np.array(a, float), np.array(b, float)
    mid, half = (a + b) / 2, (b - a) / 2
    ln = np.linalg.norm(half)
    d = half / ln
    s = np.array([-d[1], d[0]])                 # across the arch
    rows = {k: ([], [], [], []) for k in ("under", "left", "right")}
    along = 0.0
    last = None
    for t in STEPS:
        c = math.sqrt(max(0.0, 1 - t * t))
        up = np.array([t / ln, c / (CROWN - SPRING)])
        up = up / np.linalg.norm(up)            # out of the arc: (along, y)
        o = np.array([t * ln, SPRING + rise(t)])
        i = o - up * deep
        if last is not None:
            along += float(np.linalg.norm(o - last))
        last = o
        P = lambda q, w: (mid[0] + d[0] * q[0] + s[0] * w, q[1], mid[1] + d[1] * q[0] + s[1] * w)
        o2 = o + up * 0.02
        n = (-up[0] * d[0], -up[1], -up[0] * d[1])
        shade = 0.7 + 0.25 * c
        rows["under"][0].append([P(i, -wide), P(i, wide)])
        rows["under"][1].append([n, n])
        rows["under"][2].append([(0.0, along), (2 * wide, along)])
        rows["under"][3].append([shade, shade])
        for name, w in (("left", -wide), ("right", wide)):
            k = 1.0 if w > 0 else -1.0
            m = (s[0] * k, 0.0, s[1] * k)
            rows[name][0].append([P(i, w), P(o2, w)])
            rows[name][1].append([m, m])
            rows[name][2].append([(0.0, along), (deep, along)])
            rows[name][3].append([shade, shade * 0.75])
    for r in rows.values():
        scene.at(WALL, z, mid[0]).grid(*r)


COLUMN = [(0.62, 0.0, 0.5), (0.62, 0.16, 0.8), (0.40, 0.34, 0.75), (0.36, 1.72, 0.95), (0.60, 2.14, 0.8), (0.60, 2.32, 0.75)]

FAR_COLUMN = [(0.62, 0.0, 0.7), (0.40, 0.34, 0.75), (0.36, 1.72, 0.95), (0.60, 2.32, 0.78)]


def crypt(kind="near"):
    """The crypt. Where two parts of its shell - floor, walls, vaults - meet, their corners meet: no hairline is left open. The
    floor is cut up only near the eye, for its shade round the columns; a normal is the same all over it, and far away it is too
    small to tell."""
    s = Scene(kind)
    cut = 2 if kind == "near" else 1
    sides, column = (6, FAR_COLUMN) if s.far else (8, COLUMN)
    foot = len(column) - 3 + s.far
    round_ = 6 if s.far else 8
    half = [(0.42, 0, 0.7), (0.36, 1.8, 0.9), (0.55, 2.32, 0.75)] if s.far else [(0.5, 0, 0.55), (0.38, 0.3, 0.8), (0.36, 1.8, 0.9), (0.55, 2.32, 0.75)]
    for b in range(BAYS):
        z0 = Z0 + b * BAY
        z1, zm = z0 + BAY, z0 + BAY / 2
        for k in range(3):
            x0, x1 = LINES_X[k], LINES_X[k + 1]
            near = lambda p: 0.84 if s.far else 0.95 - 0.35 * max(math.exp(-((p[0] - X) ** 2 + (p[2] - Z) ** 2) * 1.2) for X in LINES_X for Z in (z0, z1))
            flat(s, FLOOR, (x0, 0, z0), (x1 - x0, 0, 0), (0, 0, BAY), (0, 1, 0), cut, cut, uo=(x0, z0), shade=near, z=zm)
            vault(s, x0, x1, z0, z1)
        for x in (LINES_X[1], LINES_X[2]):      # the arcades along the hall
            rib(s, (x, z0), (x, z1), 0.26, 0.28, zm)
        for x, n in ((LINES_X[0], 1.0), (LINES_X[3], -1.0)):                 # the two long walls, up into the vault
            low = lambda p: 0.55 + 0.4 * min(1.0, p[1] / 1.5)
            flat(s, WALL, (x, 0, z0), (0, 0, BAY), (0, SPRING, 0), (n, 0, 0), 1, 1, uo=(z0, 0), shade=low, z=zm)
            lunette(s, x, n, z0, z1, zm)
        if b % 2 == 0:                          # tombs in the aisles
            for x in (-5.9, 5.9):
                tomb(s, x, zm)
    for b in range(1, BAYS):
        z = Z0 + b * BAY
        zz = z - 0.01
        for k in range(3):
            rib(s, (LINES_X[k], z), (LINES_X[k + 1], z), 0.24, 0.26, zz)
        for x in (LINES_X[1], LINES_X[2]):
            turned(s, CARVED, x, z, column[:foot], zz, sides)
            turned(s, WALL, x, z, column[foot - 1:foot + 1], zz, sides)
            turned(s, CARVED, x, z, column[foot:], zz, sides)
        for x, a in ((LINES_X[0], -math.pi / 2), (LINES_X[3], math.pi / 2)):  # half columns on the walls
            turned(s, WALL, x, z, half, zz, round_, a, a + math.pi)
    for z, n in ((Z0, 1.0), (-Z0, -1.0)):        # the two ends
        zz = z + n * 0.5
        low = lambda p: 0.5 + 0.45 * min(1.0, p[1] / 1.5)
        for k in range(3):
            x0, x1 = LINES_X[k], LINES_X[k + 1]
            flat(s, WALL, (x0, 0, z), (x1 - x0, 0, 0), (0, SPRING, 0), (0, 0, n), 1, 1, uo=(x0, 0), shade=low, z=zz)
            end_lunette(s, x0, x1, z, n, zz)
        for x in (LINES_X[1], LINES_X[2]):       # half columns at the arcades' ends
            a = 0.0 if n > 0 else math.pi
            turned(s, WALL, x, z, half, zz, round_, a, a + math.pi)
    # the altar at the north end, on two steps
    box(s, FLOOR, (-2.2, 0, Z0), (2.2, 0.18, Z0 + 2.4), Z0 + 1)
    box(s, FLOOR, (-1.6, 0.18, Z0), (1.6, 0.36, Z0 + 1.8), Z0 + 1)
    box(s, CARVED, (-0.9, 0.36, Z0 + 0.35), (0.9, 1.2, Z0 + 1.1), Z0 + 1)
    box(s, WALL, (-1.05, 1.2, Z0 + 0.25), (1.05, 1.34, Z0 + 1.2), Z0 + 1)
    return s


def under_arch(s, points, n, uv, x, z):
    """The wall under a vault's arc: a fan from a corner."""
    p = s.at(WALL, z, x)
    base = len(p.v)
    for q in points:
        u, v = uv(q)
        p.v.append((np.array(q, float), np.array(n, float), u * TEXELS, (v - 2) * TEXELS, 0.9 if q[1] == SPRING else 0.65))
    for a in range(1, len(points) - 1):
        p.tri(base, base + a, base + a + 1)


def lunette(s, x, n, z0, z1, zz):
    cz, hz = (z0 + z1) / 2, (z1 - z0) / 2
    under_arch(s, [(x, SPRING + rise(t), cz + t * hz) for t in STEPS], (n, 0, 0), lambda q: (q[2] - z0, q[1]), x, zz)


def end_lunette(s, x0, x1, z, n, zz):
    cx, hx = (x0 + x1) / 2, (x1 - x0) / 2
    under_arch(s, [(cx + t * hx, SPRING + rise(t), z) for t in STEPS], (0, 0, n), lambda q: (q[0] - x0, q[1]), cx, zz)


def tomb(s, x, z):
    box(s, FLOOR, (x - 0.75, 0, z - 1.25), (x + 0.75, 0.14, z + 1.25), z)
    box(s, CARVED, (x - 0.55, 0.14, z - 1.05), (x + 0.55, 0.78, z + 1.05), z, top=False)
    box(s, WALL, (x - 0.66, 0.78, z - 1.16), (x + 0.66, 0.92, z + 1.16), z)


def room(kind="near"):
    s = Scene(kind)
    lo, hi = (-5.0, 0.0, -6.0), (5.0, 4.0, 6.0)
    sx, sy, sz = (b - a for a, b in zip(lo, hi))
    for part in range(3):                        # three lengths, so that no piece is long
        z = lo[2] + part * 4
        flat(s, FLOOR, (lo[0], 0, z), (sx, 0, 0), (0, 0, 4), (0, 1, 0), 5, 2, uo=(lo[0], z))
        flat(s, VAULT, (lo[0], sy, z), (sx, 0, 0), (0, 0, 4), (0, -1, 0), 5, 2, uo=(lo[0], z))
        flat(s, WALL, (lo[0], 0, z), (0, 0, 4), (0, sy, 0), (1, 0, 0), 2, 2, uo=(z, 0))
        flat(s, WALL, (hi[0], 0, z), (0, 0, 4), (0, sy, 0), (-1, 0, 0), 2, 2, uo=(z, 0))
    flat(s, WALL, (lo[0], 0, lo[2]), (sx, 0, 0), (0, sy, 0), (0, 0, 1), 5, 2, uo=(lo[0], 0))
    flat(s, WALL, (lo[0], 0, hi[2]), (sx, 0, 0), (0, sy, 0), (0, 0, -1), 5, 2, uo=(lo[0], 0))
    for x in (-2.0, 2.0):
        turned(s, CARVED, x, -2.0, [(0.5, 0.0, 0.7), (0.5, 4.0, 0.9)], -2.0, sides=12)
    return s


# ---------------------------------------------------------------------- the stone
def noise(rng, size, cells):
    """Smooth noise that repeats: random values on cells x cells, joined by a cosine."""
    g = rng.random((cells, cells))
    x = np.arange(size) * cells / size
    i = x.astype(int)
    f = (1 - np.cos((x - i) * np.pi)) / 2
    j = (i + 1) % cells
    a = g[np.ix_(i, i)] * (1 - f)[None, :] + g[np.ix_(i, j)] * f[None, :]
    b = g[np.ix_(j, i)] * (1 - f)[None, :] + g[np.ix_(j, j)] * f[None, :]
    return a * (1 - f)[:, None] + b * f[:, None]


def grain(rng):
    return (0.45 * noise(rng, 64, 8) + 0.3 * noise(rng, 64, 16) + 0.25 * noise(rng, 64, 32)) - 0.5


def blocks(rng, rows, tone, spread, joint):
    """Courses of blocks: rows is a list of (height, [widths], shift). Light upper and left edges, dark joints."""
    lum = np.zeros((64, 64))
    tint = np.zeros((64, 64))
    y = 0
    for h, widths, shift in rows:
        x = shift
        for w in widths:
            v, c = tone + spread * (rng.random() - 0.5), rng.random() - 0.5
            for yy in range(h):
                for xx in range(w):
                    e = v
                    if yy == h - 1 or xx == w - 1:
                        e = joint
                    elif yy == 0 or xx == 0:
                        e = v * 1.12
                    elif yy == h - 2 or xx == w - 2:
                        e = v * 0.86
                    lum[(y + yy) % 64, (x + xx) % 64] = e
                    tint[(y + yy) % 64, (x + xx) % 64] = c
            x += w
        y += h
    return lum * (1 + 0.55 * grain(rng)), tint


def stones():
    rng = np.random.default_rng(20)
    out = []
    # 0 the floor: large worn flags    1 the walls: ashlar    2 the vaults: small rough stones    3 carved: a band of leaves
    sets = [(blocks(rng, [(32, [36, 28], 0), (32, [24, 40], 14)], 0.78, 0.16, 0.34), (1.00, 0.96, 0.90)),
            (blocks(rng, [(16, [32, 32], 0), (16, [28, 36], 16), (16, [34, 30], 2), (16, [32, 32], 18)], 0.82, 0.14, 0.42), (1.00, 0.97, 0.91)),
            (blocks(rng, [(8, [14, 18, 16, 16], 3 * k % 11) for k in range(8)], 0.74, 0.22, 0.44), (0.99, 0.95, 0.90))]
    yy, xx = np.mgrid[0:64, 0:64]
    u, v = (xx % 32) - 15.5, (yy % 32) - 15.5
    r, a = np.hypot(u, v), np.arctan2(v, u)
    leaf = np.cos(4 * a) * 5 + 8 - r
    lum = 0.72 + 0.16 * np.clip(leaf / 3, -1, 1) + 0.10 * np.sign(np.sin(a * 4 + 0.6)) * (leaf > 0) - 0.22 * (np.abs(leaf) < 0.8)
    lum = np.where((yy % 32 < 2) | (xx % 32 < 1), 0.42, lum) * (1 + 0.35 * grain(rng))
    sets.append(((lum, np.zeros((64, 64))), (1.00, 0.96, 0.88)))
    pics, pals = b"", b""
    for (lum, tint), rgb in sets:
        lum = np.where(lum > 0.6, 0.6 + (STONE_MOST - 0.6) * (1 - np.exp(-(lum - 0.6) / (STONE_MOST - 0.6))), lum)      # held below it, not cut
        pic = np.stack([lum * rgb[0] * (1 + 0.05 * tint), lum * rgb[1], lum * rgb[2] * (1 - 0.08 * tint)], 2)
        im = Image.fromarray((np.clip(pic, 0, STONE_MOST) * 255).astype("uint8")).quantize(16, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        pal = (im.getpalette() + [0] * 48)[:48]
        idx = np.asarray(im)
        pics += bytes((idx[:, 0::2] << 4 | idx[:, 1::2]).astype("uint8").tobytes())
        for k in range(16):
            r_, g_, b_ = pal[3 * k:3 * k + 3]
            pals += struct.pack(">H", (r_ >> 3) << 11 | (g_ >> 3) << 6 | (b_ >> 3) << 1 | 1)
    return pics + pals


def orb():
    out = bytearray()
    for y in range(16):
        for x in range(16):
            d = math.hypot(x - 7.5, y - 7.5) / 7.5
            cover = max(0.0, 1.0 - d) ** 1.4
            light = max(0.0, 1.0 - d * 1.9)
            out.append(int(15 * min(1, light * 1.6)) << 4 | int(15 * min(1, cover * 1.5)))
    return bytes(out)


def hue(h, s, v):
    k = [(n + h * 6) % 6 for n in (5, 3, 1)]
    return [v - v * s * max(0, min(q, 4 - q, 1)) for q in k]


STRENGTH = 0.17                                 # of the full 32,767: many lights are added up, and the RSP multiplies the sum by 4


def paths(small):
    """The lights' ways: along the nave or an aisle, swaying across it; the first ones spread over the whole hall."""
    rng = np.random.default_rng(7)
    out = b""
    for i in range(64):
        side = [0, -1, 1, 0][i % 4]
        if small:
            c, a = (0.0 if side == 0 else side * 3.3, 1.5, 0.0), (0.9, 1.0, 4.8)
        elif side == 0:
            c, a = (0.0, 1.45, 0.0), (rng.uniform(0.9, 2.0), rng.uniform(0.5, 1.0), rng.uniform(5.0, 9.2))
        else:
            c, a = (side * 5.4, 1.75, 0.0), (rng.uniform(0.6, 1.6), rng.uniform(0.3, 0.7), rng.uniform(5.0, 9.2))
        phase = [int(rng.integers(65536)), int(rng.integers(65536)), int(65536 * ((i * 0.61803) % 1))]
        speed = [int(65536 / 60 / rng.uniform(5, 10)), int(65536 / 60 / rng.uniform(4, 8)), int(65536 / 60 / rng.uniform(22, 40))]
        if i % 3 == 1:
            speed[2] = -speed[2]
        g = int(rng.integers(35, 53))                                        # reaches of 2.5 to 3.7 units
        c3 = hue((i * 0.381966) % 1, 0.72 + 0.28 * rng.random(), 1.0)
        even = (0.62 / max(0.32, 0.3 * c3[0] + 0.55 * c3[1] + 0.15 * c3[2])) ** 0.35        # blue looks dark, yellow bright: evened out a little
        rgb = [int(32767 * STRENGTH * min(1.0, q * even)) for q in c3]
        out += struct.pack(">6f6iHHf4H", *c, *a, *phase, *speed, g, 0, 128.0 / g, *rgb, 0)
    return out


def main():
    small = "--room" in sys.argv
    out = [a for a in sys.argv[1:] if not a.startswith("--")][0] + "/"
    make = room if small else crypt
    write(out + "dl_scene.bin", (make(), make("plain"), make("far"), make("plain far")))
    open(out + "dl_stone.bin", "wb").write(stones())
    open(out + "dl_orb.bin", "wb").write(orb())
    open(out + "dl_paths.bin", "wb").write(paths(small))


main()


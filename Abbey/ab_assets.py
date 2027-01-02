#!/usr/bin/env python3
"""ab_assets.py - the wet court of the demo: its meshes and its textures

    python -I ab_assets.py <folder>       writes ab_scene.bin, ab_art.bin and ab_lamps.bin there

Everything is made here from rules: no model and no picture is taken from anywhere. Needs Python with numpy and Pillow. No shadow and
no mirror image is drawn into a color or a texture: each one on the screen is the technique's.
The measure is a meter, x to the east, y up, z to the south. The court is 62 by 62 feet.

ab_scene.bin, big-endian: the number of meshes (32 bits), 12 bytes of zeros; then for each mesh
    16 bytes: its texture, vertices, triangles, kind (32 bits each). The kind, added up: 1 the camera draws it, 2 the lantern's map
        holds it, 8 it swings with the lantern, 16 the wet ground for the small buffer, 32 it gives light itself: its own colors, drawn
        again over the shade, 64 its unit is a 32nd of a meter, not a 128th, 128 the lamps' light falls on it
    a vertex, 16 bytes: x y z in the unit, S T in 32nds of a texel (16 bits each), red green blue, the normal in 127ths
    a triangle, 8 bytes: three vertex numbers, and 1 where a new batch should begin (16 bits each)
ab_art.bin: three textures of 64 x 64, a byte a texel: paving, blocks, plaster; the ground's water, 64 x 32 RGBA 5-5-5-1; the glow, 32 x 32,
    a byte a texel. 4,096 bytes each, the glow 1,024.
ab_lamps.bin: the ways of the 16 lamps (ab_lists.n64rsp says how eight of them lie in 320 bytes), then the 176 bytes of numbers the two
    commands of the lamps take, without what changes from picture to picture.
THE LAMPS' LIGHT IS AS FINE AS THE MESH. So the ground is made of cells of 5.5 feet and the walls of cells of 5.2 by 6.5: a lamp
    reaches 7 to 9 feet. The ground is 16 meshes and each wall four, so that only those near a lamp are lit.
WHY THE GROUND HAS A COARSER UNIT. The RSP multiplies the camera's matrix by the size of a mesh's unit and keeps 16 bits behind the point.
    The reflections know the ground by its depth, so its depth must be the calculated one: in 32nds of a meter a direction keeps 14 bits.
"""
import math
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageFilter

PAVING, BLOCKS, PLASTER, WATER = range(4)
NONE = 255
CAMERA, MAP, LANTERN, WET, SELF, COARSE, LIT = 1, 2, 8, 16, 32, 64, 128
STONE = (232, 222, 204)
PAVE = (206, 204, 206)
WALL = (222, 208, 186)
MARBLE = (250, 248, 242)
IRON = (62, 62, 74)
GLOW = (255, 236, 170)
TEXELS = 32.0                              # to a meter
EDGE = 10.0                                # the ground's edge
OUT = 9.5                                  # the walls
ARCADE = -7.0                              # the arcade's line
SPRING, TOP, THICK = 2.3, 3.75, 0.2        # where its arches begin, its upper edge, half its wall
PIVOT, CHAIN = (0.0, 6.3, -2.0), 2.9       # where the lantern's chain hangs, and the flame under it
LAP = .06                                  # what stands on or behind something reaches this far past its edge: no gap between them


class Mesh:
    """Triangles in parts of at most 32 vertices; the corners counter-clockwise from outside."""

    def __init__(self, name, texture, kind):
        self.unit = 32 if kind & COARSE else 128
        self.name, self.texture, self.kind, self.v, self.t = name, texture, kind, [], []

    def part(self, verts, tris):
        """verts: (position, normal, (s, t) in texels, colour)"""
        assert len(verts) <= 32, len(verts)
        base = len(self.v)
        lo = [64 * math.floor(min(v[2][k] for v in verts) / 64) for k in (0, 1)]     # whole pictures off, to keep S and T small
        for p, n, st, col in verts:
            n = np.array(n, float)
            n = n / (np.linalg.norm(n) or 1)
            self.v.append(([round(c * self.unit) for c in p], [round((st[i] - lo[i]) * 32) for i in (0, 1)], col, [round(c * 127) for c in n]))
        first = 1
        for t in tris:
            a, b, c = (np.array(verts[i][0], float) for i in t)
            if np.linalg.norm(np.cross(b - a, c - a)) < 1e-6:
                continue
            self.t.append((base + t[0], base + t[1], base + t[2], first))
            first = 0

    def only(self, wanted):
        """Leaves out the triangles that wanted(triangle) says no to, and the vertices nobody uses then."""
        keep, first = [], 0
        for t in self.t:
            first |= t[3]
            if wanted(t):
                keep.append(t[:3] + (first,))
                first = 0
        self.t = keep
        used = sorted({i for t in self.t for i in t[:3]})
        at = {i: k for k, i in enumerate(used)}
        self.v = [self.v[i] for i in used]
        self.t = [(at[a], at[b], at[c], f) for a, b, c, f in self.t]

    def grid(self, o, u, v, nu, nv, col, scale=TEXELS, offset=(0, 0)):
        """As face, with one vertex for all the pieces that meet there: at most 32 of them, 32 triangles, one batch."""
        o, u, v = (np.array(a, float) for a in (o, u, v))
        n, lu, lv, w = np.cross(u, v), np.linalg.norm(u), np.linalg.norm(v), nu + 1
        verts = [(o + u * i / nu + v * r / nv, n, (i / nu * lu * scale + offset[0], (1 - r / nv) * lv * scale + offset[1]), col)
                 for r in range(nv + 1) for i in range(w)]
        tris = []
        for r in range(nv):
            for i in range(nu):
                k = r * w + i
                tris += [(k, k + 1, k + w + 1), (k, k + w + 1, k + w)]
        self.part(verts, tris)

    def face(self, o, u, v, nu, nv, col, scale=TEXELS, fit=False, offset=(0, 0)):
        """The rectangle o, o + u, o + u + v, o + v, in nu x nv pieces, seen from the side u x v points to."""
        o, u, v = (np.array(a, float) for a in (o, u, v))
        n = np.cross(u, v)
        lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        for j in range(nv):
            i0 = 0
            while i0 < nu:
                i1 = min(nu, i0 + 15)
                verts = []
                for r in (j, j + 1):
                    for i in range(i0, i1 + 1):
                        s = i / nu * (64 if fit else lu * scale) + offset[0]
                        t = (1 - r / nv) * (64 if fit else lv * scale) + offset[1]
                        verts.append((o + u * i / nu + v * r / nv, n, (s, t), col))
                w = i1 - i0 + 1
                tris = []
                for i in range(w - 1):
                    tris += [(i, i + 1, w + i + 1), (i, w + i + 1, w + i)]
                self.part(verts, tris)
                i0 = i1

    def box(self, x0, y0, z0, x1, y1, z1, col, faces="tnsew", nx=1, ny=1, nz=1, turn=0.0, fit=False, scale=TEXELS):
        """faces: t top, b bottom, s (+z), n (-z), e (+x), w (-x). turn: degrees round its own middle."""
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))

        def at(x, y, z):
            x, z = x - cx, z - cz
            return np.array([cx + c * x + s * z, y, cz - s * x + c * z])

        def f(o, u, v, nu, nv):
            o, u, v = at(*o), at(*u), at(*v)
            self.face(o, u - o, v - o, nu, nv, col, scale, fit)
        if "t" in faces: f((x0, y1, z1), (x1, y1, z1), (x0, y1, z0), nx, nz)
        if "b" in faces: f((x0, y0, z0), (x1, y0, z0), (x0, y0, z1), nx, nz)
        if "s" in faces: f((x0, y0, z1), (x1, y0, z1), (x0, y1, z1), nx, ny)
        if "n" in faces: f((x1, y0, z0), (x0, y0, z0), (x1, y1, z0), nx, ny)
        if "e" in faces: f((x1, y0, z1), (x1, y0, z0), (x1, y1, z1), nz, ny)
        if "w" in faces: f((x0, y0, z0), (x0, y0, z1), (x0, y1, z0), nz, ny)

    def round(self, x, y, z, profile, sides, col, sx=1.0, sz=1.0, folds=0.0, nfolds=8, flat=False, turns=2, cap=True, phase=0.0):
        """A shape turned round the upright axis at (x, z): profile = (radius, height) from the foot up."""
        def ring(k, a):
            r, h = profile[k]
            q = 2 * math.pi * a / sides + phase
            fold = 1.0 + folds * math.cos(nfolds * q) * (1.0 if k < len(profile) * 0.6 else 0.3)
            return np.array([x + math.sin(q) * r * sx * fold, y + h, z + math.cos(q) * r * sz * fold])

        def normal(k0, k1, a):
            (r0, h0), (r1, h1) = profile[k0], profile[k1]
            q = 2 * math.pi * a / sides + phase
            dh, dr = h1 - h0, r1 - r0
            return np.array([math.sin(q) * dh / sx, -dr, math.cos(q) * dh / sz])
        up = 0.0
        for k in range(len(profile) - 1):
            step = math.hypot(profile[k + 1][0] - profile[k][0], profile[k + 1][1] - profile[k][1]) * TEXELS
            before, after = max(k - 1, 0), min(k + 2, len(profile) - 1)
            a0 = 0
            while a0 < sides:
                a1 = min(sides, a0 + (7 if flat else 14))
                verts, tris = [], []
                if flat:
                    for a in range(a0, a1):
                        m, b = normal(k, k + 1, a + 0.5), len(verts)
                        for q, l in ((a, k), (a + 1, k), (a + 1, k + 1), (a, k + 1)):
                            verts.append((ring(l, q), m, (q * 64 * turns / sides, -up - (step if l > k else 0)), col))
                        tris += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
                else:
                    for l, m0, m1 in ((k, before, k + 1), (k + 1, k, after)):
                        for a in range(a0, a1 + 1):
                            verts.append((ring(l, a), normal(m0, m1, a), (a * 64 * turns / sides, -up - (step if l > k else 0)), col))
                    w = a1 - a0 + 1
                    for i in range(w - 1):
                        tris += [(i, i + 1, w + i + 1), (i, w + i + 1, w + i)]
                self.part(verts, tris)
                a0 = a1
            up += step
        r, h = profile[-1]
        if cap and r > 0.01:
            verts = [(ring(len(profile) - 1, a), (0, 1, 0), (32 + 32 * math.sin(2 * math.pi * a / sides), 32 + 32 * math.cos(2 * math.pi * a / sides)), col) for a in range(sides)]
            self.part(verts, [(0, i, i + 1) for i in range(1, sides - 1)])

    def ball(self, x, y, z, r, sides, rings, col, sy=1.0):
        prof = [(max(0.0, r * math.sin(math.pi * k / rings)), -r * sy * math.cos(math.pi * k / rings)) for k in range(rings + 1)]
        self.round(x, y, z, prof, sides, col, cap=False)

    def tube(self, points, radii, sides, col):
        """A limb through points."""
        pts = [np.array(p, float) for p in points]
        rows = []
        for k, p in enumerate(pts):
            d = pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]
            d /= np.linalg.norm(d)
            a = np.cross(d, [0, 0, 1.0] if abs(d[2]) < 0.8 else [1.0, 0, 0])
            a /= np.linalg.norm(a)
            b = np.cross(d, a)
            rows.append([(p + (a * math.cos(q) + b * math.sin(q)) * radii[k], a * math.cos(q) + b * math.sin(q))
                         for q in (2 * math.pi * i / sides for i in range(sides + 1))])
        for k in range(len(pts) - 1):
            verts = [(p, n, (i * 64 / sides, 16 * (k + l)), col) for l in (0, 1) for i, (p, n) in enumerate(rows[k + l])]
            w = sides + 1
            tris = []
            for i in range(sides):
                tris += [(i, i + 1, w + i + 1), (i, w + i + 1, w + i)]
            self.part(verts, tris)


def lamps():
    """Places the lantern's flame comes to."""
    for a in (-.24, -.12, 0, .12, .24):
        for b in (-.13, 0, .13):
            yield np.array([math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), -math.sin(b)]) * CHAIN + PIVOT


def lit_side(m):
    """Leaves out of a mesh of the map what always turns its back on the lantern."""
    def wanted(t):
        a, b, c = (np.array(m.v[i][0], float) / m.unit for i in t[:3])
        n = np.cross(b - a, c - a)
        return any(np.dot(n, l - a) > 0 for l in lamps())
    m.only(wanted)


def arches(m, segs, z, back=False, inner=False):
    """The wall over the arcade's columns: five round arches, 3 m each, at z. back: seen from behind. inner: their undersides."""
    half = 1.22
    for b in range(5):
        mid = -6.0 + 3.0 * b
        if inner:
            vs = []
            for i in range(segs + 1):
                q = math.pi * i / segs
                for e in (ARCADE + THICK, ARCADE - THICK):
                    vs.append(((mid - half * math.cos(q), SPRING + half * math.sin(q), e), (math.cos(q), -math.sin(q), 0), (e * TEXELS, i * 14), STONE))
            m.part(vs, sum([[(2 * i, 2 * i + 2, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 1)] for i in range(segs)], []))
            continue
        pts = [(mid - 1.5, SPRING)] + [(mid - half * math.cos(math.pi * i / segs), SPRING + half * math.sin(math.pi * i / segs)) for i in range(segs + 1)]
        pts += [(mid + 1.5, SPRING), (mid - 1.5, TOP), (mid + 1.5, TOP)]
        w, top = segs + 3, (segs + 2) // 2                      # the arch's highest point
        t = [(i, w if i < top else w + 1, i + 1) for i in range(w - 1)] + [(top, w, w + 1)]
        t = [(a, c, b_) for a, b_, c in t]
        vs = [((x, y, z), (0, 0, -1 if back else 1), (x * TEXELS, -y * TEXELS), STONE) for x, y in pts]
        front = np.cross(np.array(vs[t[0][1]][0]) - vs[t[0][0]][0], np.array(vs[t[0][2]][0]) - vs[t[0][0]][0])[2] > 0
        m.part(vs, t if front != back else [(a, c, b_) for a, b_, c in t])


def column(m, x, z, tall, fine=True, broken=False):
    """A round column on a square foot. Coarse: for the map."""
    s = 8 if fine else 5
    m.box(x - .32, -LAP, z - .32, x + .32, .22, z + .32, STONE, "tnsew" if fine else "nsewt")
    up = tall - .22 - (0 if broken else .24) + LAP
    m.round(x, .22 - LAP / 2, z, [(.24, 0), (.22, up / 2), (.2, up)] if fine else [(.24, 0), (.2, up)], s, STONE, cap=broken, turns=2)      # the lamps' light wants the ring in the middle
    if not broken:
        m.box(x - .31, tall - .2, z - .31, x + .31, tall + LAP / 2, z + .31, STONE, "bnsew" + ("" if tall == SPRING else "t"))


def statue(m, pe, fine):
    """A robed figure that holds up a ball, on a pedestal."""
    X, Z, k = -2.9, -3.6, .84
    pe.box(X - .6, -LAP, Z - .6, X + .6, .16, Z + .6, STONE, "tnsew")
    pe.box(X - .36, .16 - LAP / 2, Z - .36, X + .36, .66, Z + .36, STONE, "nsew")
    pe.box(X - .45, .66, Z - .45, X + .45, .76, Z + .45, STONE, "tbnsew")
    y = .76 - LAP / 2
    prof = [(.38, 0), (.28, .4), (.2, .8), (.26, 1.1), (.24, 1.2), (.07, 1.33)] if fine else [(.38, 0), (.2, .8), (.26, 1.1), (.05, 1.35)]
    m.round(X, y, Z, [(r * k, h * k) for r, h in prof], 9 if fine else 6, MARBLE, sz=.76, cap=False)
    q = lambda *p: (X + p[0] * k, y + p[1] * k, Z + p[2] * k)
    m.ball(*q(0, 1.5, .02), .14 * k, 7 if fine else 5, 4 if fine else 3, MARBLE, sy=1.2)
    m.tube([q(.21, 1.14, 0), q(.36, 1.24, .04), q(.46, 1.5, .08), q(.43, 1.78, .12)], [.09 * k, .075 * k, .06 * k, .042 * k], 4 if fine else 3, MARBLE)
    m.ball(*q(.43, 1.93, .13), .15 * k, 7 if fine else 5, 4 if fine else 3, MARBLE)
    m.tube([q(-.21, 1.14, 0), q(-.38, .9, .02), q(-.4, .7, .08), q(-.23, .68, .2)], [.09 * k, .072 * k, .06 * k, .045 * k], 4 if fine else 3, MARBLE)


def window(m, x, colors):
    """A pointed window of colored glass in the north wall, lit from behind."""
    z, w = -OUT + .05, .8
    rows = [.9, 1.5, 2.1, 2.7]
    for j in range(3):
        for i in range(2):
            a, b, c = x - w + i * w, x + i * w, colors[(i + 2 * j) % len(colors)]
            m.part([(p, (0, 0, 1), (0, 0), tuple(int(v * f) for v in c)) for p, f in
                    (((a, rows[j], z), .75), ((b, rows[j], z), 1), ((b, rows[j + 1], z), .85), ((a, rows[j + 1], z), 1))], [(0, 1, 2), (0, 2, 3)])
    for s in (-1, 1):
        p = [(x, rows[3], z), (x + s * w, rows[3], z), (x + s * w * .62, 3.15, z), (x, 3.5, z)]
        m.part([(v, (0, 0, 1), (0, 0), colors[1 if s > 0 else 2]) for v in p], [(0, 1, 2), (0, 2, 3)] if s > 0 else [(0, 2, 1), (0, 3, 2)])


POSTS = ((6.4, -5.0, (96, 255, 226)), (-6.4, -5.0, (255, 120, 150)), (6.4, 4.6, (255, 196, 96)), (-6.4, 4.6, (132, 170, 255)))


def court():
    out = []

    def mesh(name, texture, kind):
        out.append(Mesh(name, texture, kind))
        return out[-1]
    # The ground and the walls are not in the map: nothing lies behind them that could be in their shadow.
    for i in range(16):
        x, z = -EDGE + EDGE / 2 * (i & 3), -EDGE / 2 + EDGE / 2 * (i >> 2)
        mesh("ground %d" % i, PAVING, CAMERA | COARSE | LIT).grid((x, 0, z), (EDGE / 2, 0, 0), (0, 0, -EDGE / 2), 3, 3, PAVE, scale=25.6)
    for i in range(2):
        m = mesh("water %d" % i, WATER, WET | COARSE)
        m.face((-EDGE + EDGE * i, 0, EDGE), (EDGE, 0, 0), (0, 0, -2 * EDGE), 5, 10, (255, 255, 255), scale=25.6)
        m.v = [(p, st, (round(255 * (.20 + .80 * hollow(p[0] / 32, p[2] / 32))), 255, 255), n) for p, st, c, n in m.v]
    G, H = OUT + .1, 3.9
    for k, (o, u) in enumerate((((-G, -LAP, -OUT), (2 * G, 0, 0)), ((OUT, -LAP, -G), (0, 0, 2 * G)), ((G, -LAP, OUT), (-2 * G, 0, 0)), ((-OUT, -LAP, G), (0, 0, -2 * G)))):
        for j in range(4):
            part = np.array(u) / 4.0
            mesh("wall %d %d" % (k, j), BLOCKS, CAMERA | LIT).grid(np.array(o) + part * j, part, (0, H + LAP, 0), 3, 2, WALL, offset=(j * G / 2 * TEXELS, 0))
    # the arcade in front of the north wall
    arches(mesh("arches", PLASTER, CAMERA), 8, ARCADE + THICK)
    arches(mesh("arches' undersides", PLASTER, CAMERA), 8, 0, inner=True)
    mesh("arcade's top", PLASTER, CAMERA).box(-7.5, TOP - .02, ARCADE - THICK, 7.5, TOP + .2, ARCADE + THICK + .08, STONE, "sb", nx=5)
    for h in (0, 1):
        c = mesh("columns map %d" % h, PLASTER, MAP)
        for i in range(3):
            x = -7.5 + 3.0 * (i + 3 * h)
            column(mesh("arcade's column %d" % (i + 3 * h), PLASTER, CAMERA | LIT), x, ARCADE, SPRING)
            column(c, x, ARCADE, SPRING, fine=False)
    # what stands in the court
    for kind in (CAMERA, MAP):
        fine = kind == CAMERA
        shape = kind
        if fine: kind |= LIT
        m = mesh("column", PLASTER, kind)
        column(m, 3.5, -3.4, 2.34, fine)
        column(mesh("broken column", PLASTER, kind), -5.0, .4, 1.35, fine, broken=True)
        statue(mesh("statue", PLASTER, shape), mesh("pedestal", PLASTER, kind), fine)
        for s in (-1, 1):
            lo = mesh("low wall %d" % (s > 0), BLOCKS, kind)
            lo.box(s * 6.4 - .2, -LAP, -3.6, s * 6.4 + .2, .55, 3.2, WALL, "tnsew", nz=3 if fine else 1)
        po = mesh("posts", PLASTER, shape)
        for x, z, c in POSTS:
            po.box(x - .16, -LAP, z - .16, x + .16, .3, z + .16, STONE, "tnsew" if fine else "nsew")
            po.round(x, .3 - LAP / 2, z, [(.06, 0), (.045, 1.42 + LAP / 2)], 5 if fine else 3, (120, 116, 124), cap=False)
            if not fine:
                po.ball(x, 1.86, z, .19, 5, 3, STONE)
    gl = mesh("globes", NONE, CAMERA | SELF)
    for x, z, c in POSTS:
        gl.ball(x, 1.86, z, .19, 8, 5, c)
    wi = mesh("windows", NONE, CAMERA | SELF)
    for x, cs in ((-3.0, ((60, 110, 255), (255, 190, 70), (230, 60, 90))), (0.0, ((240, 70, 60), (255, 210, 90), (80, 150, 255))), (3.0, ((40, 200, 150), (255, 170, 70), (150, 90, 240)))):
        window(wi, x, cs)
    la = mesh("lantern", NONE, CAMERA | SELF | LANTERN)         # its origin is where the chain hangs
    la.box(-.016, -CHAIN + .35, -.016, .016, 0, .016, IRON, "nsew")
    la.round(0, -CHAIN + .18, 0, [(.27, 0), (.04, .2)], 7, IRON, cap=False)
    la.round(0, -CHAIN - .2, 0, [(0, -.02), (.15, 0), (.19, .38)], 7, GLOW, cap=False)
    ro = mesh("ropes", NONE, CAMERA | SELF)                     # bands seen from below: the camera is always lower
    for sx, sz in ((1, 1), (1, -1), (-1, -1), (-1, 1)):
        p = [np.array((sx * OUT, 3.8, sz * OUT)), np.array((sx * 4.4, 5.25, -2 + sz * (OUT + 2 * sz) * .46)), np.array(PIVOT)]
        a = np.array((sz, 0, -sx)) * .018
        for q, r in zip(p, p[1:]):
            down = np.cross(a, r - q)
            v = [q - a, q + a, r + a, r - a] if down[1] < 0 else [q + a, q - a, r - a, r + a]
            ro.part([(c, (0, -1, 0), (0, 0), (30, 30, 42)) for c in v], [(0, 1, 2), (0, 2, 3)])
    for m in out:
        if m.kind & MAP: lit_side(m)
    return out


# ---------------------------------------------------------------------- the lamps

UNIT = 256                                 # a meter of theirs
FOCAL = 108 / math.tan(math.radians(25))   # the picture: pixels a meter at 1 meter
MARGIN = 2.6                               # meters: how far outside the picture a lamp is still listed: the longest edge of a lit triangle
FARTHEST = 20.0                            # meters ahead: from 16 on a lamp's light fades, here it is gone
GAIN = 4                                   # the light's sum x this is what is seen
GROW = .012                                # what a glow's width grows by, a meter of depth
ROUND = 1024                               # pictures after which every lamp is where it was


def small_lamps():
    """16 lamps: where the middle of each one's way is, how far it swings, how it goes round, its reach and its color.
    0 - 3 burn in the globes on the posts; the others fly: low over the ground, along the walls, in the arcade, round the two columns
    of the court. Their places are chosen so that none comes near the tour and no tile's list is ever full."""
    def hue(h, s): return [1 - s * max(0, min(q, 4 - q, 1)) for q in ((n + h * 6) % 6 for n in (5, 3, 1))]
    rng = np.random.default_rng(SEED)
    turn = lambda a, b: int(rng.choice([-1, 1]) * 65536 // ROUND * rng.integers(a, b + 1))
    pick = lambda a, b: float(rng.uniform(a, b))
    out = []
    for x, z, c in POSTS:
        out.append(dict(mid=(x, 1.86, z), swing=(0, 0, 0), phase=(0, 0, 0), speed=(0, 0, 0), g=48, rgb=[.9 * (q / 255) ** 1.6 for q in c], size=0))
    for i, (kind, x, y, z) in enumerate(PLACES):
        phase, speed = [int(q) for q in rng.integers(-32768, 32768, 3)], [turn(4, 7), turn(5, 9), turn(4, 7)]
        swing = {"ground": (pick(.8, 1.3), .15, pick(.8, 1.3)), "west, east": (.15, .35, pick(1.0, 1.7)), "north, south": (pick(1.0, 1.7), .35, .15),
                 "arcade": (.7, .3, .9), "round": (.85, .2, .85)}[kind]
        if kind == "round":
            speed[2] = speed[0]
            phase[2] = (phase[0] + 16384 + 32768) % 65536 - 32768
        c = hue((i * .381966 + .05) % 1, pick(.75, .95))
        even = (.62 / max(.32, .3 * c[0] + .55 * c[1] + .15 * c[2])) ** .35                # blue looks dark, yellow bright
        out.append(dict(mid=(x, y, z), swing=swing, phase=phase, speed=speed, g=int(rng.integers(48, 59)), rgb=[.95 * min(1, q * even) for q in c], size=.2))
    return out


PLACES = (("ground", -5.6, .7, -2.6), ("ground", 1.0, .7, -4.6), ("ground", 6.0, .7, -1.6), ("ground", -1.6, .7, -5.4), ("ground", 3.2, .7, -6.2),
          ("west, east", -8.75, 1.5, -3.4), ("west, east", 8.75, 1.5, -3.0), ("north, south", -2.6, 1.4, -8.75),
          ("arcade", -4.6, 1.3, -7.4), ("arcade", 5.9, 1.3, -7.4), ("round", 3.5, 1.0, -3.4), ("round", -5.0, 1.1, .4))
SEED = 11


def ways(every):
    """Eight lamps are 20 rows of eight halfwords (ab_lists.n64rsp)."""
    out = b""
    h = lambda q: int(round(q * UNIT))
    for k in range(0, len(every), 8):
        rows = [[] for _ in range(20)]
        for w in every[k:k + 8]:
            col = [h(q) for q in w["mid"]] + [h(q) for q in w["swing"]] + list(w["phase"]) + list(w["speed"])
            col += [0, 0, w["g"], math.ceil(32768 / w["g"]) + 2] + [int(32767 * q) for q in w["rgb"]] + [h(w["size"])]
            for r, q in zip(rows, col): r.append(q)
        out += b"".join(struct.pack(">8h", *r) for r in rows)
    return out


def lamp_numbers():
    """The 176 bytes, without the camera, the time, the glows' corners and the addresses."""
    k = int(round(FOCAL / 16 * 1024))
    a, u = math.atan(160 / FOCAL), math.radians(25)
    q = lambda v: int(round(v * 32768))
    rows = [[0] * 8, [0, 0, 0, 0, UNIT // 2, 0, 16, 8191],
            [k, -k, 10240, 6912, 64, 19, 13, 320],
            [32767, 13107, 6554, GAIN, 512, 0, 0, 0],
            [128, 2048, q(GROW), 0, 0, 0, 0, 0],
            [q(math.sin(a)), -q(math.cos(a)), q(math.sin(u)), -q(math.cos(u)), int(MARGIN * UNIT), int(FARTHEST * UNIT), -1, 63],
            [512, 2048, 255, 256, 32767, 4, 1, -32]] + [[0] * 8] * 4
    return b"".join(struct.pack(">8h", *r) for r in rows)


# ---------------------------------------------------------------------- the ground's water, and the textures

def clip(v):
    return max(0.0, min(1.0, v))


def hollow(x, z):
    """How high the ground lies, 0 to 1: water gathers where it is low. Sums of waves, never twice the same over the plaza."""
    a = math.sin(x * 0.83 + 1.7 * math.sin(z * 0.31)) + math.sin(z * 0.71 + 1.3 * math.sin(x * 0.47 + 0.6))
    b = math.sin(x * 1.9 - z * 1.3 + 0.9) * 0.6 + math.sin(z * 1.7 + x * 0.9) * 0.5
    return clip(0.52 + 0.24 * a + 0.13 * b)


def noise(seed, blur):
    n = np.random.default_rng(seed).random((64, 64))
    t = np.tile(n, (3, 3))
    im = Image.fromarray((t * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur))
    a = np.asarray(im, float)[64:128, 64:128]
    return (a - a.mean()) / (a.std() + 1e-6)


def noise2(w, h, seed, blur):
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


def water_art():
    """64 x 32 texels, 2.5 x 1.25 m: red the ground's height, green and blue its slope across and along, 16 is level."""
    joint, which = slabs(64, 32, 32, 32, 3)
    high = np.clip(0.90 + noise2(64, 32, 21, 3.0) * 0.045 - 0.10 * (1 - joint), 0, 1)
    f = 1.6 * noise2(64, 32, 23, 1.8) + 0.3 * noise2(64, 32, 24, 0.8)
    sx, sz = (np.roll(f, -1, 1) - np.roll(f, 1, 1)), (np.roll(f, -1, 0) - np.roll(f, 1, 0))
    g, b = np.clip(16 + sx * 5.0, 0, 31), np.clip(16 + sz * 5.0, 0, 31)
    return b"".join(struct.pack(">H", (round(r * 31) << 11) | (int(x) << 6) | (int(y) << 1) | 1)
                    for r, x, y in zip(high.flat, g.flat, b.flat))


def textures():
    """Paving, blocks, plaster: bytes, 255 white."""
    joint, which = slabs(64, 64, 32, 32, 3)
    tone = np.array([-10, 8, 0, 14, -16, 10, -4, 4])[which % 8]
    out = [(206 + tone + 7 * noise(21, .7) + 6 * noise(22, 3)) * (.62 + .38 * joint)]
    a = 216 + 7 * noise(23, .7) + 6 * noise(24, 3)              # blocks: four rows, every other one shifted
    lev = np.random.default_rng(25).integers(-12, 12, (4, 2))
    for r in range(4):
        for c in range(2):
            x = c * 32 + (16 if r & 1 else 0)
            for i in range(32): a[r * 16:r * 16 + 16, (x + i) % 64] += lev[r][c]
            a[r * 16:r * 16 + 16, x % 64] -= 40
        a[r * 16, :] -= 40; a[r * 16 + 1, :] += 9
    out.append(a)
    out.append(234 + 4 * noise(27, .8) + 5 * noise(28, 4))      # plaster
    return [np.clip(np.rint(a), 0, 255).astype(np.uint8) for a in out]


def glow():
    y, x = np.mgrid[0:32, 0:32] * 2 - 31
    r = np.clip(956 - x * x - y * y, 0, None)
    return (r * r * 180 // (956 * 956)).astype(np.uint8).tobytes()


def main():
    folder = sys.argv[1]
    order = [NONE, PLASTER, BLOCKS, PAVING, WATER]              # one load of a texture for all that wear it; what covers the most, last
    meshes = sorted(court(), key=lambda m: (order.index(m.texture), m.name.startswith("wall")))
    b = struct.pack(">4I", len(meshes), 0, 0, 0)
    for m in meshes:
        assert len(m.v) <= 2048 and m.v, m.name
        b += struct.pack(">4I", m.texture, len(m.v), len(m.t), m.kind)
        for p, st, c, n in m.v: b += struct.pack(">5h3B3b", *p, *st, *c, *n)
        for t in m.t: b += struct.pack(">4H", *t)
    open(os.path.join(folder, "ab_scene.bin"), "wb").write(b)
    open(os.path.join(folder, "ab_art.bin"), "wb").write(b"".join(t.tobytes() for t in textures()) + water_art() + glow())
    open(os.path.join(folder, "ab_lamps.bin"), "wb").write(ways(small_lamps()) + lamp_numbers())
    print("the court: %d meshes, %d vertices, %d triangles for the camera, %d for the map, %d that shine, %d bytes" % (
        len(meshes), sum(len(m.v) for m in meshes), *(sum(len(m.t) for m in meshes if m.kind & k) for k in (CAMERA, MAP, SELF)), len(b)))


if __name__ == "__main__":
    main()

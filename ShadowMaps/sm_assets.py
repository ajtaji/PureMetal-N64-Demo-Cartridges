#!/usr/bin/env python3
"""sm_assets.py - the cloister court of the shadow maps demo: its meshes and its textures

    python -I sm_assets.py <folder>       writes sm_scene.bin and sm_textures.bin there

Everything is made here from rules: no model and no picture is taken from anywhere. Needs Python with numpy and Pillow. No shadow is
drawn into a colour or a texture: every shadow on the screen is the technique's.

sm_scene.bin, big-endian: the number of meshes (32 bits), 12 bytes of zeros; then for each mesh
    16 bytes: its texture, vertices, triangles, kind (32 bits each). The kind: 1 the camera draws it, 2 the light's map holds it;
        + 4 it turns with the wheel, + 8 it swings with the lantern; + 16 only drawn near the camera, + 32 only far from it:
        nearer or farther than 4,096ths of the kind, in half units;
        + 64 only seen from the court's side of the arcade, + 128 only from the walk's, of side k: + 256 k; + 1024 drawn over the shade
    a vertex, 16 bytes: x y z in 256ths of a unit, S T in 32nds of a texel (16 bits each), red green blue, the normal in 127ths
    a triangle, 8 bytes: three vertex numbers, and 1 where a new batch should begin (16 bits each)
sm_textures.bin: five textures of 64 x 64, a byte a texel, 4,096 bytes each: paving, blocks, wood, plaster, roof tiles.
"""
import math
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PAVING, BLOCKS, WOOD, PLASTER, TILES = range(5)
SCALE = 256
CAMERA, MAP, WHEEL, LANTERN, NEAR, FAR, COURT, WALK, SIDE, LATE, AWAY = 1, 2, 4, 8, 16, 32, 64, 128, 256, 1024, 4096
STONE = (232, 222, 204)
PAVE = (214, 206, 192)
WALL = (222, 208, 186)
MARBLE = (250, 248, 242)
TIMBER = (206, 160, 104)
IRON = (96, 96, 108)
ROOF = (190, 112, 84)
GLOW = (255, 236, 170)
TEXELS = 32.0                              # to a unit
R = 5.0                                    # the arcade's line, from the middle
OUT = 7.6                                  # the outer walls
SPRING = 2.3                               # where the arches begin
TOP = 3.55
THICK = 0.17                               # half the arcade's wall


class Mesh:
    """Triangles in parts of at most 32 vertices; the corners counter-clockwise from outside."""

    def __init__(self, name, texture, kind):
        self.name, self.texture, self.kind, self.v, self.t = name, texture, kind, [], []

    def part(self, verts, tris):
        """verts: (position, normal, (s, t) in texels, colour)"""
        assert len(verts) <= 32, len(verts)
        base = len(self.v)
        lo = [64 * math.floor(min(v[2][k] for v in verts) / 64) for k in (0, 1)]     # whole pictures off, to keep S and T small
        for p, n, st, col in verts:
            n = np.array(n, float)
            n = n / (np.linalg.norm(n) or 1)
            self.v.append(([round(c * SCALE) for c in p], [round((st[i] - lo[i]) * 32) for i in (0, 1)], col, [round(c * 127) for c in n]))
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



def side(k, u, y, d):
    """A place on side k of the court (0 south, 1 east, 2 north, 3 west): u along it, d outwards from the middle."""
    return [(u, y, d), (d, y, -u), (-u, y, -d), (-d, y, u)][k]


def quad(m, k, a, b, c, d, col, shift=(0, 0)):
    """A face through four (u, y, d) places of side k, counter-clockwise from its front."""
    p = [np.array(side(k, *q), float) for q in (a, b, c, d)]
    n = np.cross(p[1] - p[0], p[3] - p[0])
    flat = abs(n[1]) > 0.8 * np.linalg.norm(n)
    vs = [(q, n, (w[0] * TEXELS, (w[2] if flat else -w[1]) * TEXELS), col) for q, w in zip(p, (a, b, c, d))]
    m.part(vs, [(0, 1, 2), (0, 2, 3)])


def arcade(m, k, segs, bays, d, out=False, inner=False):
    """Side k's wall over the columns, at d from the middle: round arches of two units each. The wall round an arch is a fan from each of
    its upper corners. out: seen from the walk, not from the court. inner: the arches' undersides too, from this wall to the other."""
    half = 0.82
    for b in bays:
        mid = -4.0 + 2.0 * b
        pts = [(mid - 1.0, SPRING)] + [(mid - half * math.cos(math.pi * i / segs), SPRING + half * math.sin(math.pi * i / segs)) for i in range(segs + 1)]
        pts += [(mid + 1.0, SPRING), (mid - 1.0, TOP), (mid + 1.0, TOP)]
        w, top = segs + 3, (segs + 2) // 2                      # the arch's highest point
        t = [(i, w if i < top else w + 1, i + 1) for i in range(w - 1)] + [(top, w, w + 1)]
        n = side(k, 0, 0, 1.0 if out else -1.0)
        m.part([(side(k, u, y, d), n, (u * TEXELS, -y * TEXELS), STONE) for u, y in pts], [(a, c, b_) for a, b_, c in t] if out else t)
        if inner:
            vs = []
            for i in range(segs + 1):
                q = math.pi * i / segs
                n = side(k, math.cos(q), -math.sin(q), 0)
                for e in (R - THICK, R + THICK):
                    vs.append((side(k, mid - half * math.cos(q), SPRING + half * math.sin(q), e), n, (e * TEXELS, i * 12), STONE))
            m.part(vs, sum([[(2 * i, 2 * i + 2, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 1)] for i in range(segs)], []))
    # the piers' undersides, seen from below beside the capitals, are left out: the capitals are wider


def lamps():
    """Places the lantern's flame comes to."""
    for a in (-.24, -.12, 0, .12, .24):
        for b in (-.13, 0, .13):
            yield np.array([math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), -math.sin(b)]) * 2.62 + (0, 6.4, 0)


def lit_side(m):
    """Leaves out of a mesh of the light's map what always turns its back on the lantern."""
    def wanted(t):
        a, b, c = (np.array(m.v[i][0], float) / SCALE for i in t[:3])
        n = np.cross(b - a, c - a)
        if m.kind & WHEEL:                                      # it turns; the lantern is always on its -x side
            return n[0] < .9 * np.linalg.norm(n)
        return any(np.dot(n, l - a) > 0 for l in lamps())
    m.only(wanted)


def court():
    out = []

    def mesh(name, texture, kind):
        out.append(Mesh(name, texture, kind))
        return out[-1]
    # The ground and the outer walls are not in the light's map: nothing lies behind them that could be in their shadow.
    # What stands behind something else reaches a little past its edge (LAP): no gap between them, neither for the camera nor in the map.
    G, LAP = OUT + .1, .06
    # the ground: four quarters, fine enough for the lamps' light on their corners
    for i in range(4):
        x, z = (-G, 0)[i & 1], (0, G)[i >> 1]
        mesh("ground %d" % i, PAVING, CAMERA).face((x, 0, z), (G, 0, 0), (0, 0, -G), 4, 4, PAVE)
    for k in range(4):
        w = mesh("wall %d" % k, BLOCKS, CAMERA)
        o, u = np.array(side(k, G, -LAP, OUT), float), np.array(side(k, -G, -LAP, OUT), float)
        w.face(o, u - o, (0, 3.62 + LAP, 0), 6, 1, WALL)
        # the walk's ceiling, and its roof
        c = mesh("ceiling %d" % k, WOOD, CAMERA)
        for i in range(4):
            a, b = -OUT + i * 3.8, -OUT + (i + 1) * 3.8
            la, lb = max(-R - THICK, min(R + THICK, a)), max(-R - THICK, min(R + THICK, b))
            quad(c, k, (la, TOP, R + THICK), (lb, TOP, R + THICK), (b, TOP, OUT), (a, TOP, OUT), TIMBER)
        f = mesh("roof %d" % k, TILES, CAMERA | COURT | k * SIDE)
        e = R - THICK - .22
        for i in range(3):
            a, b = i / 3, (i + 1) / 3
            quad(f, k, (-e + 2 * e * a, TOP + .05, e), (-e + 2 * e * b, TOP + .05, e), (-OUT + 2 * OUT * b, 4.7, OUT), (-OUT + 2 * OUT * a, 4.7, OUT), ROOF)
        g = mesh("eaves %d" % k, PLASTER, CAMERA | COURT | k * SIDE)
        quad(g, k, (-e, TOP - .12, e), (e, TOP - .12, e), (e, TOP + .05, e), (-e, TOP + .05, e), STONE)
        quad(g, k, (-e, TOP - .12, e), (-R - THICK, TOP - .12, R - THICK), (R + THICK, TOP - .12, R - THICK), (e, TOP - .12, e), STONE)
        # the arcade: the wall with its arches, a low wall with a way through in the middle, the columns
        for h, bays in enumerate(((0, 1, 2), (3, 4))):
            arcade(mesh("arches %d %d" % (k, h), PLASTER, CAMERA | COURT | k * SIDE), k, 6, bays, R - THICK)
            arcade(mesh("arches' backs %d %d" % (k, h), PLASTER, CAMERA | WALK | k * SIDE), k, 6, bays, R + THICK, out=True)
            un = mesh("arches' undersides %d %d" % (k, h), PLASTER, CAMERA | NEAR | 12 * AWAY)
            arcade(un, k, 6, bays, R - THICK, inner=True)
            un.only(lambda t: abs(np.dot(np.array(un.v[t[0]][3], float), side(k, 0, 0, 1.0))) < 64)
            arcade(mesh("arches map %d %d" % (k, h), PLASTER, MAP), k, 4, bays, R - THICK)
        lo, lb = mesh("low wall %d" % k, BLOCKS, CAMERA), mesh("low wall's back %d" % k, BLOCKS, CAMERA | WALK | k * SIDE)
        lm = mesh("low wall map %d" % k, BLOCKS, MAP)
        for a, b in ((-4.8, -1.0), (1.0, 4.8)):
            for m in (lo, lm):
                quad(m, k, (b, -LAP, R - .2), (a, -LAP, R - .2), (a, .4, R - .2), (b, .4, R - .2), WALL)
                quad(m, k, (b, .4, R - .2), (a, .4, R - .2), (a, .4, R + .2), (b, .4, R + .2), STONE)
            quad(lb, k, (a, -LAP, R + .2), (b, -LAP, R + .2), (b, .4, R + .2), (a, .4, R + .2), WALL)
        for a, s in ((-1.0, 1), (1.0, -1)):
            p, q = R - .2 * s, R + .2 * s
            quad(lo, k, (a, -LAP, q), (a, -LAP, p), (a, .4, p), (a, .4, q), WALL)
        for h, us in enumerate(((-3.0, -1.0), (1.0, 3.0))):
            near, far = mesh("columns %d %d" % (k, h), PLASTER, CAMERA | NEAR | 6 * AWAY), mesh("columns %d %d, far" % (k, h), PLASTER, CAMERA | FAR | 6 * AWAY)
            for u in us:
                x, _, z = side(k, u, 0, R)
                near.box(x - .23, .4 - LAP / 2, z - .23, x + .23, .52, z + .23, STONE, "tnsew")
                near.round(x, .52, z, [(.17, 0), (.145, 1.5), (.23, 1.66)], 8, STONE, cap=False)
                near.box(x - .25, 2.18, z - .25, x + .25, SPRING, z + .25, STONE, "bnsew")
                far.box(x - .23, .4 - LAP / 2, z - .23, x + .23, .52, z + .23, STONE, "nsew")
                far.round(x, .5, z, [(.17, 0), (.155, 1.7)], 5, STONE, cap=False, phase=math.atan2(-x, -z))
                far.box(x - .25, 2.18, z - .25, x + .25, SPRING, z + .25, STONE, "nsew")
        # In the map a column is a board through its axis that faces the middle of the court, where the lantern hangs: the same outline.
        cm = mesh("columns map %d" % k, PLASTER, MAP)
        for u in (-3.0, -1.0, 1.0, 3.0):
            x, _, z = side(k, u, 0, R)
            l = math.hypot(x, z)
            a = np.array((-z / l, 0, x / l))                    # to the right, seen from the middle
            for y0, w0, y1, w1 in ((.4, .165, 2.12, .15), (2.12, .27, SPRING + .05, .27)):
                o = np.array((x, 0, z))
                p = [o - a * w0 + (0, y0, 0), o + a * w0 + (0, y0, 0), o + a * w1 + (0, y1, 0), o - a * w1 + (0, y1, 0)]
                cm.part([(v, (-x, 0, -z), (0, 0), STONE) for v in p], [(0, 1, 2), (0, 2, 3)])
        x, _, z = side(k, R, 0, R)
        for kind in (CAMERA, MAP):
            mesh("corner %d" % k, PLASTER, kind).box(x - .3, -LAP, z - .3, x + .3, TOP, z + .3, STONE, "nsew", ny=2 if kind == CAMERA else 1)
    # the statue: a robed figure that holds up a ball, on a pedestal
    X, Z = -2.1, -1.7
    for kind in (CAMERA, MAP):
        fine = kind == CAMERA
        pe = mesh("pedestal", PLASTER, kind)
        pe.box(X - .62, -LAP, Z - .62, X + .62, .16, Z + .62, STONE, "tnsew")
        pe.box(X - .40, .16, Z - .40, X + .40, .78, Z + .40, STONE, "nsew")
        pe.box(X - .5, .78, Z - .5, X + .5, .9, Z + .5, STONE, "tbnsew")
        sa = mesh("statue", PLASTER, kind)
        y = .9
        if fine:
            sa.round(X, y, Z, [(.38, 0), (.28, .4), (.2, .8), (.26, 1.1), (.24, 1.2), (.07, 1.33)], 9, MARBLE, sz=.76, cap=False)
        else:
            sa.round(X, y, Z, [(.38, 0), (.2, .8), (.26, 1.1), (.05, 1.35)], 6, MARBLE, sz=.76, cap=False)
        sa.ball(X, y + 1.5, Z + .02, .14, 7 if fine else 5, 4 if fine else 3, MARBLE, sy=1.2)
        sa.tube([(X + .21, y + 1.14, Z), (X + .36, y + 1.24, Z + .04), (X + .46, y + 1.5, Z + .08), (X + .43, y + 1.78, Z + .12)], [.09, .075, .06, .042], 4 if fine else 3, MARBLE)
        sa.ball(X + .43, y + 1.93, Z + .13, .15, 7 if fine else 5, 4 if fine else 3, MARBLE)
        sa.tube([(X - .21, y + 1.14, Z), (X - .38, y + .9, Z + .02), (X - .4, y + .7, Z + .08), (X - .23, y + .68, Z + .2)], [.09, .072, .06, .045], 4 if fine else 3, MARBLE)
    # the wheel on its stand; the wheel's own middle is the origin of its mesh
    X, Y, Z = 2.3, 1.3, .9
    n = 14
    ro, ri, h = 1.12, .95, .1

    def rim(r, i, x):
        q = 2 * math.pi * i / n
        return np.array((x, r * math.cos(q), r * math.sin(q)))
    for kind in (CAMERA, MAP):
        fine = kind == CAMERA
        st = mesh("stand", WOOD, kind)
        for x in (X - .34, X + .34):
            for s in (-1, 1):
                a, b = np.array((x, -LAP, Z + s * .62)), np.array((x, Y + .06, Z + s * .02))
                st.tube([a, b], [.06, .05], 4 if fine else 3, TIMBER)
        st.box(X - .42, Y - .05, Z - .05, X + .42, Y + .05, Z + .05, IRON, "tbnsew")
        wh = mesh("wheel", WOOD, kind | WHEEL)
        for i in range(n):
            q = 2 * math.pi * (i + .5) / n
            o = np.array((0, math.cos(q), math.sin(q)))
            for (r0, x0), (r1, x1), nn in (((ro, h), (ro, -h), o), ((ri, -h), (ri, h), -o), ((ri, h), (ro, h), (1, 0, 0)), ((ro, -h), (ri, -h), (-1, 0, 0))):
                wh.part([(rim(r0, i, x0), nn, (0, 0), TIMBER), (rim(r1, i, x1), nn, (8, 0), TIMBER), (rim(r1, i + 1, x1), nn, (8, 16), TIMBER), (rim(r0, i + 1, x0), nn, (0, 16), TIMBER)],
                        [(0, 1, 2), (0, 2, 3)])
        for i in range(8):
            q = 2 * math.pi * i / 8
            o, a = np.array((0, math.cos(q), math.sin(q))), np.array((0, -math.sin(q), math.cos(q)))
            e = np.array((1.0, 0, 0))
            for p, d in ((a, e), (-e, a), (-a, -e), (e, -a)) if fine else ((-e, a),):       # the four sides: outward p, across d
                vs = [(o * r_ + p * .045 + d * s * .045, p, (16 + s * 4, r_ * 32), TIMBER) for r_, s in ((.1, -1), (.1, 1), (.96, 1), (.96, -1))]
                wh.part(vs, [(0, 1, 2), (0, 2, 3)] if np.dot(np.cross(d, o), p) > 0 else [(0, 2, 1), (0, 3, 2)])
        # the well
        we = mesh("well", BLOCKS, kind)
        we.round(-1.7, -LAP, 2.3, [(.66, 0), (.66, .62 + LAP)], 10, WALL, cap=False)
        we.round(-1.7, .62, 2.3, [(.74, 0), (.74, .12), (.5, .12)] if fine else [(.72, .12), (.5, .12)], 10, STONE, cap=False)
        wd = mesh("well frame", WOOD, kind)
        for x in (-2.36, -1.04):
            wd.box(x - .05, .74 - LAP, 2.25, x + .05, 1.78, 2.35, TIMBER, "nsew")
        wd.box(-2.5, 1.75, 2.23, -.9, 1.87, 2.37, TIMBER, "tbnsew")
    # the lantern: its mesh's origin is where the chain hangs, 2.6 over the flame
    la = mesh("lantern", PLASTER, CAMERA | LANTERN)
    la.box(-.012, -2.25, -.012, .012, 0, .012, IRON, "nsew")
    la.round(0, -2.42, 0, [(.24, 0), (.03, .2)], 6, IRON, cap=False)
    la.round(0, -2.8, 0, [(.13, 0), (.17, .38)], 6, GLOW, cap=False)
    ro = mesh("ropes", WOOD, CAMERA | LATE)                            # bands seen from below: the camera is always lower
    for sx, sz in ((1, 1), (1, -1), (-1, -1), (-1, 1)):
        p = [np.array((sx * 4.75, 4.0, sz * 4.75)), np.array((sx * 2.2, 5.65, sz * 2.2)), np.array((0, 6.4, 0))]
        a = np.array((sz, 0, -sx)) * .02
        for q, r in zip(p, p[1:]):
            down = np.cross(a, r - q)
            v = [q - a, q + a, r + a, r - a] if down[1] < 0 else [q + a, q - a, r - a, r + a]
            ro.part([(c, (0, -1, 0), (0, 0), (38, 38, 50)) for c in v], [(0, 1, 2), (0, 2, 3)])
    for m in out:
        if m.kind & MAP: lit_side(m)
    return out


# ---------------------------------------------------------------------- the textures, a byte a texel

def noise(seed, blur):
    n = np.random.default_rng(seed).random((64, 64))
    t = np.tile(n, (3, 3))
    im = Image.fromarray((t * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur))
    a = np.asarray(im, float)[64:128, 64:128]
    return (a - a.mean()) / (a.std() + 1e-6)


def textures():
    out = []
    a = 218 + 7 * noise(21, .7) + 6 * noise(22, 3)              # paving: slabs in two sizes
    for y0, y1, x0, x1, l in ((0, 32, 0, 32, 4), (0, 32, 32, 64, -8), (32, 64, 0, 16, -5), (32, 64, 16, 48, 7), (32, 64, 48, 64, -12)):
        a[y0:y1, x0:x1] += l
        a[y0, x0:x1] -= 48; a[y0:y1, x0] -= 48; a[y0 + 1, x0 + 1:x1] += 8
    out.append(a)
    a = 216 + 7 * noise(23, .7) + 6 * noise(24, 3)              # blocks: four rows, every other one shifted
    lev = np.random.default_rng(25).integers(-12, 12, (4, 2))
    for r in range(4):
        for c in range(2):
            x = c * 32 + (16 if r & 1 else 0)
            for i in range(32): a[r * 16:r * 16 + 16, (x + i) % 64] += lev[r][c]
            a[r * 16:r * 16 + 16, x % 64] -= 40
        a[r * 16, :] -= 40; a[r * 16 + 1, :] += 9
    out.append(a)
    g = noise(26, 1.0)                                          # planks
    g = np.asarray(Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((8, 64)).resize((64, 64)), float) - 128
    a = 214 + .18 * g
    for k in range(0, 64, 16): a[:, k] -= 60; a[:, k + 1] += 8
    out.append(a)
    out.append(234 + 4 * noise(27, .8) + 5 * noise(28, 4))      # plaster
    im = Image.new("L", (64, 64), 190); d = ImageDraw.Draw(im)  # roof tiles, laid like scales
    for r in range(-1, 5):
        for c in range(-1, 5):
            x, y = c * 16 + (8 if r & 1 else 0), r * 16
            d.rectangle((x, y - 16, x + 15, y + 6), fill=206 + (c * 7 + r * 13) % 24)
            d.pieslice((x, y - 2, x + 15, y + 15), 0, 180, fill=206 + (c * 7 + r * 13) % 24, outline=120)
    out.append(np.asarray(im, float) + 5 * noise(29, .8))
    return [np.clip(np.rint(a), 0, 255).astype(np.uint8) for a in out]


def main():
    folder = sys.argv[1]
    order = [PLASTER, WOOD, BLOCKS, TILES, PAVING]              # one load of a texture for all that wear it; what covers the most, last
    meshes = sorted(court(), key=lambda m: (order.index(m.texture), m.name.startswith("wall")))
    b = struct.pack(">4I", len(meshes), 0, 0, 0)
    for m in meshes:
        b += struct.pack(">4I", m.texture, len(m.v), len(m.t), m.kind)
        for p, st, c, n in m.v: b += struct.pack(">5h3B3b", *p, *st, *c, *n)
        for t in m.t: b += struct.pack(">4H", *t)
        assert len(m.v) <= 2048, m.name
    open(os.path.join(folder, "sm_scene.bin"), "wb").write(b)
    open(os.path.join(folder, "sm_textures.bin"), "wb").write(b"".join(t.tobytes() for t in textures()))
    print("the court: %d meshes, %d vertices, %d triangles for the camera, %d for the map, %d bytes" % (
        len(meshes), sum(len(m.v) for m in meshes), sum(len(m.t) for m in meshes if m.kind & CAMERA), sum(len(m.t) for m in meshes if m.kind & MAP), len(b)))


if __name__ == "__main__":
    main()

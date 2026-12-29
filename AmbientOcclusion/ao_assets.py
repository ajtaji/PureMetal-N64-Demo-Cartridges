#!/usr/bin/env python3
"""ao_assets.py - the courtyard of the ambient occlusion demo: its meshes and its textures

    python -I ao_assets.py <folder>       writes ao_scene.bin and ao_textures.bin there

Screen-space ambient occlusion: Martin Mittring, "Finding Next Gen: CryEngine 2" (Crytek), 2007. This program is an
independent implementation in PureMetal for the Nintendo 64, made from the public description of the idea.

Everything is made here from rules: no model and no picture is taken from anywhere. Needs Python with numpy and Pillow.

THE LIGHT is flat and even on purpose: a face has one brightness by the way it looks (up 1, north and south 0.92, east and west 0.86,
down 0.66), and no shadow of any kind is drawn into a colour or a texture. Every shadow on the screen is the technique's.

ao_scene.bin, big-endian: the number of meshes (32 bits), 12 bytes of zeros; then for each mesh
    16 bytes: its texture, vertices, triangles, 0 (32 bits each)
    a vertex, 16 bytes: x y z in 256ths of a unit, S T in 32nds of a texel (16 bits each), red green blue 0, 16 bits of 0
    a triangle, 8 bytes: three vertex numbers, and 1 where a new batch should begin (16 bits each)
ao_textures.bin: five textures of 64 x 64, a byte a texel, 4,096 bytes each: paving, blocks, wood, plaster, leaves.
"""
import math
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PAVING, BLOCKS, WOOD, PLASTER, LEAVES = range(5)
SAND = (226, 214, 190)
WALL = (232, 218, 196)
TRIM = (240, 232, 216)
MARBLE = (244, 243, 238)
TIMBER = (206, 160, 104)
DARKWOOD = (164, 116, 74)
IRON = (120, 122, 130)
CLAY = (208, 126, 88)
GREEN = (120, 168, 92)
TEXELS = 32.0                              # to a unit


def shade(n):
    n = np.array(n, float)
    n = n / (np.linalg.norm(n) or 1)
    up = 1.0 if n[1] > 0 else 0.66
    return n[1] * n[1] * up + n[2] * n[2] * 0.92 + n[0] * n[0] * 0.86


class Mesh:
    """Triangles in parts of at most 32 vertices; the corners counter-clockwise from outside."""

    def __init__(self, name, texture):
        self.name, self.texture, self.v, self.t = name, texture, [], []

    def part(self, verts, tris):
        """verts: (position, normal, (s, t) in texels, colour)"""
        assert len(verts) <= 32, len(verts)
        base = len(self.v)
        lo = [64 * math.floor(min(v[2][k] for v in verts) / 64) for k in (0, 1)]     # whole pictures off, to keep S and T small
        for p, n, st, col in verts:
            k = shade(n)
            self.v.append(([round(c * 256) for c in p], [round((st[i] - lo[i]) * 32) for i in (0, 1)],
                           [min(255, round(c * k)) for c in col]))
        first = 1
        for t in tris:
            a, b, c = (np.array(verts[i][0], float) for i in t)
            if np.linalg.norm(np.cross(b - a, c - a)) < 1e-6:
                continue
            self.t.append((base + t[0], base + t[1], base + t[2], first))
            first = 0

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


def courtyard():
    out = []

    def mesh(name, texture):
        out.append(Mesh(name, texture))
        return out[-1]
    A = 11.0                                                    # the walls' inner faces
    # the ground
    m = mesh("ground west", PAVING); m.face((-A, 0, A), (A, 0, 0), (0, 0, -2 * A), 3, 6, SAND)
    m = mesh("ground east", PAVING); m.face((0, 0, A), (A, 0, 0), (0, 0, -2 * A), 3, 6, SAND)
    # the four walls, each with a plinth and a cornice
    H = 4.6
    north = mesh("north wall", BLOCKS)
    # (the north wall has a niche behind the platform: x -1.4 to 1.4, y 1.2 to 4)
    north.face((-A, 0, -A), (A - 1.4, 0, 0), (0, H, 0), 2, 1, WALL)
    north.face((1.4, 0, -A), (A - 1.4, 0, 0), (0, H, 0), 2, 1, WALL, offset=(13, 0))
    north.face((-1.4, 4.0, -A), (2.8, 0, 0), (0, H - 4.0, 0), 1, 1, WALL)
    north.face((-1.4, 1.2, -A - 1.0), (2.8, 0, 0), (0, 2.8, 0), 1, 1, WALL)
    north.face((-1.4, 1.2, -A), (0, 0, -1.0), (0, 2.8, 0), 1, 1, WALL)
    north.face((1.4, 1.2, -A - 1.0), (0, 0, 1.0), (0, 2.8, 0), 1, 1, WALL)
    north.face((-1.4, 4.0, -A - 1.0), (2.8, 0, 0), (0, 0, 1.0), 1, 1, WALL)
    south = mesh("south wall", BLOCKS); south.face((A, 0, A), (-2 * A, 0, 0), (0, H, 0), 5, 1, WALL)
    west = mesh("west wall", BLOCKS); west.face((-A, 0, A), (0, 0, -2 * A), (0, H, 0), 5, 1, WALL)
    east = mesh("east wall", BLOCKS); east.face((A, 0, -A), (0, 0, 2 * A), (0, H, 0), 5, 1, WALL)
    trim = mesh("trim", PLASTER)
    trim.box(-A, 0, -A, -4.4, .45, -A + .25, TRIM, "ts", nx=3)
    trim.box(4.4, 0, -A, 6.6, .45, -A + .25, TRIM, "ts", nx=1)
    trim.box(-A, 0, A - .25, A, .45, A, TRIM, "tn", nx=4)
    trim.box(-A, 0, -A, -A + .25, .45, A, TRIM, "te", nz=4)
    trim.box(-A, H, -A - .1, A, H + .35, -A + .4, TRIM, "bst", nx=3)
    trim.box(-A, H, A - .4, A, H + .35, A + .1, TRIM, "bnt", nx=3)
    trim.box(-A - .1, H, -A, -A + .4, H + .35, A, TRIM, "bet", nz=3)
    trim.box(A - .4, H, -A, A + .1, H + .35, A, TRIM, "bwt", nz=3)
    # the platform before the niche and its steps, the niche's frame and an urn in it
    st = mesh("steps", PAVING)
    st.box(-4.4, 0, -A, 4.4, 1.2, -7.6, TRIM, "tsew", nx=5, nz=2)
    for k in range(3):
        st.box(-2.6, 0, -7.6, 2.6, .9 - .3 * k, -7.1 + .5 * k, TRIM, "tsew", nx=3)
    st.face((-1.4, 1.2, -A), (2.8, 0, 0), (0, 0, -1.0), 1, 1, TRIM)
    fr = mesh("frame", PLASTER)
    for x in (-1.75, 1.4):
        fr.box(x, 1.2, -A, x + .35, 4.0, -A + .25, TRIM, "sew")
        fr.box(x - .08, 1.2, -A, x + .43, 1.5, -A + .35, TRIM, "tsew")
    fr.box(-1.95, 4.0, -A, 1.95, 4.4, -A + .4, TRIM, "btsew")
    fr.box(-4.4, 1.2, -7.95, -2.6, 1.95, -7.65, TRIM, "tnsew")
    fr.box(2.6, 1.2, -7.95, 4.4, 1.95, -7.65, TRIM, "tnsew")
    fr.box(-.45, 1.2, -A - .85, .45, 1.8, -A - .15, TRIM, "tsew")
    fr.round(0, 1.8, -A - .5, [(.2, 0), (.1, .14), (.3, .5), (.33, .75), (.2, .95), (.26, 1.05)], 8, MARBLE)
    # the arcade on the east side: a kerb, five round pillars, a beam, a roof
    ar = mesh("arcade floor", PAVING)
    ar.box(6.6, 0, -A, A, .22, A, SAND, "tw", nx=1, nz=5)
    pi = [mesh("pillars north", PLASTER), mesh("pillars south", PLASTER)]
    for k, z in enumerate((-8.4, -4.2, 0.0, 4.2, 8.4)):
        p = pi[k > 1]
        p.box(6.75, .22, z - .55, 7.85, .5, z + .55, TRIM)
        p.round(7.3, .5, z, [(.5, 0), (.39, .2), (.33, 2.85), (.5, 3.1)], 8, TRIM, cap=False)
        p.box(6.75, 3.6, z - .55, 7.85, 3.85, z + .55, TRIM, "bnsew")
    be = mesh("arcade roof", BLOCKS)
    be.box(6.85, 3.85, -A, 7.75, 4.45, A, WALL, "bwe", nz=5)
    be.box(6.6, 4.45, -A, A, 4.7, A, TRIM, "tw", nz=5)
    be.face((6.6, 4.45, -A), (.25, 0, 0), (0, 0, 2 * A), 1, 5, TRIM)
    be.face((7.75, 4.4, -A), (A - 7.75, 0, 0), (0, 0, 2 * A), 1, 5, WALL)
    # crates by the west wall, and barrels
    cr = mesh("crates", WOOD)
    for x, y, z, s, t in ((-9.6, 0, -5.4, 1.5, 4), (-7.9, 0, -5.7, 1.4, -12), (-8.8, 1.5, -5.5, 1.2, 21), (-9.7, 0, -3.6, 1.3, -6), (-6.6, 0, -4.4, .9, 33),
                          (-9.5, 0, 6.4, 1.5, 8), (-9.6, 1.5, 6.3, 1.0, -20), (4.9, 0, 8.2, 1.2, 28)):
        cr.box(x - s / 2, y, z - s / 2, x + s / 2, y + s, z + s / 2, TIMBER, turn=t, fit=True)
    prof = [(.38, 0), (.5, .4), (.5, .8), (.38, 1.2)]
    halves = {}

    def half(name, texture, z):                                 # things in the north and in the south are not seen together
        k = name + (" north" if z < 0 else " south")
        if k not in halves: halves[k] = mesh(k, texture)
        return halves[k]
    for x, z in ((-7.9, 7.4), (-9.6, 4.6), (-7.6, -7.4), (-8.7, -8.3)):
        ba = half("barrels", WOOD, z)
        ba.round(x, 0, z, prof, 10, DARKWOOD, turns=3)
        for h, r in ((.22, .465), (.88, .495)):
            ba.round(x, h, z, [(r, 0), (r, .09)], 10, IRON, cap=False)
    # two benches by the south wall and one by the west
    bn = mesh("benches", PLASTER)
    for x0, z0, x1, z1 in ((-4.6, 9.3, -1.4, 10.1), (1.0, 9.3, 4.0, 10.1), (-10.1, -1.2, -9.3, 2.2)):
        bn.box(x0, .5, z0, x1, .68, z1, TRIM, "tbnsew")
        if x1 - x0 > z1 - z0:
            for x in (x0 + .25, x1 - .6): bn.box(x, 0, z0 + .12, x + .35, .5, z1 - .12, TRIM, "nsew")
        else:
            for z in (z0 + .25, z1 - .6): bn.box(x0 + .12, 0, z, x1 - .12, .5, z + .35, TRIM, "nsew")
    # four clay pots with round bushes
    for x, z in ((-4.7, -5.6), (4.7, -5.6), (-5.4, 5.2), (4.6, 4.9)):
        half("pots", PLASTER, z).round(x, 0, z, [(.42, 0), (.58, .62), (.66, .64), (.66, .8), (.5, .8)], 8, CLAY, cap=True)
        half("bushes", LEAVES, z).ball(x, 1.42, z, .74, 9, 6, GREEN)
    # the statue in the middle: three round steps, a pedestal, a robed figure that holds up a ball
    pe = mesh("pedestal", PLASTER)
    pe.round(0, 0, 0, [(2.3, 0), (2.3, .22)], 16, TRIM, flat=True, turns=7)
    pe.round(0, .22, 0, [(1.8, 0), (1.8, .22)], 16, TRIM, flat=True, turns=5)
    pe.round(0, .44, 0, [(1.3, 0), (1.3, .2)], 16, TRIM, flat=True, turns=4)
    pe.box(-.75, .64, -.75, .75, .86, .75, TRIM)
    pe.box(-.58, .86, -.58, .58, 1.85, .58, TRIM, "nsew")
    pe.box(-.74, 1.85, -.74, .74, 2.02, .74, TRIM, "tbnsew")
    sa = mesh("statue", PLASTER)
    sa.round(0, 2.02, 0, [(.50, 0), (.38, .5), (.27, 1.06), (.345, 1.45), (.33, 1.58), (.12, 1.70), (.09, 1.82)],
             14, MARBLE, sx=1.0, sz=.74, folds=.11, nfolds=7, cap=False)
    sa.ball(0, 4.0, .02, .185, 8, 6, MARBLE, sy=1.2)
    sa.ball(0, 4.06, -.10, .16, 7, 4, MARBLE)
    sa.tube([(-.28, 3.52, 0), (-.46, 3.62, .05), (-.60, 3.98, .10), (-.56, 4.36, .16)], [.115, .10, .08, .055], 6, MARBLE)
    sa.ball(-.56, 4.56, .18, .20, 9, 6, MARBLE)
    sa.tube([(.28, 3.52, 0), (.50, 3.22, .02), (.52, 2.98, .10), (.30, 2.95, .27)], [.115, .095, .08, .06], 6, MARBLE)
    sa.tube([(.33, 3.60, .02), (.10, 3.30, .27), (-.16, 2.95, .30), (-.30, 2.62, .24)], [.07, .075, .075, .05], 5, MARBLE)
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
    # paving: four slabs, each with a level of its own
    a = 226 + 5 * noise(1, .7) + 4 * noise(2, 3)
    for y in range(2):
        for x in range(2):
            a[y * 32:y * 32 + 32, x * 32:x * 32 + 32] += [[4, -6], [-9, 7]][y][x]
    for k in (0, 32):
        a[k, :] -= 42; a[:, k] -= 42; a[k + 1, :] += 9; a[:, k + 1] += 9
    out.append(a)
    # blocks: four rows, every other one shifted
    a = 224 + 6 * noise(3, .7) + 5 * noise(4, 3)
    lev = np.random.default_rng(5).integers(-11, 11, (4, 2))
    for r in range(4):
        for c in range(2):
            x = (c * 32 + (16 if r & 1 else 0))
            for i in range(32):
                a[r * 16:r * 16 + 16, (x + i) % 64] += lev[r][c]
            a[r * 16:r * 16 + 16, x % 64] -= 34
        a[r * 16, :] -= 34; a[r * 16 + 1, :] += 9
    out.append(a)
    # wood: the side of a crate, planks in a frame with a brace; on a barrel the planks are its staves
    g = noise(6, 1.0)
    g = np.asarray(Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((64, 8)).resize((64, 64)), float) - 128
    a = 214 + .16 * g
    for k in range(0, 64, 8):
        a[:, k] -= 46; a[:, k + 1] += 8
    im = Image.fromarray(a.clip(0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    d.line((8, 56, 56, 8), fill=150, width=11); d.line((8, 56, 56, 8), fill=236, width=9)
    a = np.asarray(im, float).copy()
    f = np.full((64, 64), 240.0) + 5 * noise(7, 1)
    edge = np.zeros((64, 64), bool); edge[:8] = edge[-8:] = True; edge[:, :8] = edge[:, -8:] = True
    a[edge] = f[edge]
    a[8, 8:56] -= 60; a[55, 8:56] -= 40; a[8:56, 8] -= 60; a[8:56, 55] -= 40
    for y, x in ((3, 3), (3, 60), (60, 3), (60, 60)): a[y:y + 2, x:x + 2] = 130
    out.append(a)
    out.append(238 + 3 * noise(8, .8) + 4 * noise(9, 4))        # plaster
    a = 205 + 26 * noise(10, 1.1) + 12 * noise(11, .5)          # leaves
    out.append(a)
    return [np.clip(np.rint(a), 0, 255).astype(np.uint8) for a in out]


def main():
    folder = sys.argv[1]
    meshes = sorted(courtyard(), key=lambda m: m.texture)       # one load of a texture for all that wear it
    b = struct.pack(">4I", len(meshes), 0, 0, 0)
    for m in meshes:
        b += struct.pack(">4I", m.texture, len(m.v), len(m.t), 0)
        for p, st, c in m.v: b += struct.pack(">5h4BH", *p, *st, *c, 0, 0)
        for t in m.t: b += struct.pack(">4H", *t)
        assert len(m.v) <= 2048 and all(-32768 <= x < 32768 for v in m.v for x in v[0] + v[1]), m.name
    open(os.path.join(folder, "ao_scene.bin"), "wb").write(b)
    open(os.path.join(folder, "ao_textures.bin"), "wb").write(b"".join(t.tobytes() for t in textures()))
    print("the courtyard: %d meshes, %d vertices, %d triangles, %d bytes" % (len(meshes), sum(len(m.v) for m in meshes), sum(len(m.t) for m in meshes), len(b)))


if __name__ == "__main__":
    main()

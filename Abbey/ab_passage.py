#!/usr/bin/env python3
"""ab_passage.py - the passage: its carvings as height fields, the normal maps made from them, the stone's colors, the meshes

  python -I ab_passage.py <folder> [sheet]     writes ab_pass_art.bin and ab_pass.bin there; sheet: ab_pass.png too, to look at

Pillow and numpy, nothing downloaded. Everything is drawn here or by nm_art.py, whose tools this uses: the height fields, the
slopes made from them, the stone's brightness, the ways a surface can face (FRAMES), its brick, cobbles and coffers, a lamp's glow.

THE PASSAGE is 3.6 m wide, 3.45 m high and 12 m long, from z = 6 (the south) to z = -6, its floor at y = 0. Its length is four slabs of 3 m.
A side wall has from the floor up: a band of leaves, an arcade, brick with a panel in each slab, a band of four-leaved flowers. An arch half a
meter deep stands in the middle, a door at each end; the bar of a curtain before the arch's south side.

ab_pass_art.bin: a lamp's glow, 1,024 bytes, then the texels: normals 16 bits (IA16: how much the surface leans across and down), the stone's
brightness 4 bits, each at full size and at half; the curtain's pattern, 4 bits, last.
ab_pass.bin, 32-bit numbers, big-endian:
  0 "PASS"   4 pictures   8 meshes   12 0
  16 a picture: 8 words: width, height, then where in ab_pass_art.bin: the normals, at half size, the stone, at half size; 0 0
  then a mesh: 8 words: vertices, triangles, where its vertices are in this file, where its triangles, its slot, 0 0 0
  a vertex: x y z (256ths of a meter, 16 bits), normal x y z (32,767 is 1), s t (32nds of a texel), its color (32 bits, RGBx)
A MESH'S SLOT is its kind x 16 + what (ab_passage.n64 looks it up there). what: a run of slabs, first x 4 + last, or the end, or the arch's side.
TWO MESHES THAT MEET have the same vertices along the edge they share, so that the RDP leaves no pixel between them open.
NO EDGE IS AS LONG AS 3.5 m. The 3D pipeline cuts a textured triangle that goes past the eye once more, 4 m (8 x the near plane) away, but not when a
corner of it is nearer than that. So of two triangles with one edge from behind the near plane (0.5 m) to beyond 4 m, one may get a vertex there and
the other none, and that leaves pixels open between them. An edge under 3.5 m cannot reach from the one to the other: nothing is cut there at all.
"""
import importlib.util
import math
import os
import struct
import sys

import numpy as np
from PIL import Image

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('nm_art', os.path.join(here, 'nm_art.py'))
nm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nm)

HALF = 1.8                                  # half the passage's width
HIGH = 3.45
SLAB = 3.0
LONG = 4 * SLAB
Y1, Y2, YM, Y3 = 0.375, 1.575, 2.325, 3.075 # the bands' edges: leaves, arcade, brick (the panels' middle), flowers
P0, P1 = 0.75, 2.25                         # a panel in its slab
DOOR, DOOR_HIGH = 0.65, 2.1                 # half a door's width, its height
LONGEST = 3.4                               # no edge of a triangle is longer (above)
OPEN, SPRING, APEX, DEEP = 1.4, 1.5, 3.2, 0.25      # the arch: half its opening, where it begins to bend, its top, half its depth

BRICK, LEAVES, ARCADE, FLOWERS, COBBLE, COFFER, DOORS, ROSE, CROSS = range(9)
NAMES = ['brick', 'leaves', 'arcade', 'flowers', 'cobbles', 'coffers', 'door', 'rose', 'cross']
# what a mesh is
K_LEAVES, K_ARCADE, K_BRICK, K_FLOWERS, K_UPPER, K_LOWER, K_PANEL = (0, 2, 4, 6, 8, 10, 12)       # + the side: 0 left (it faces east), 1 right
K_FLOOR, K_CEILING, S_LEAVES, S_ARCADE, S_BRICK, S_FLOWERS, K_END, K_ENDTOP, K_DOOR, K_ARCH, K_INSIDE = range(14, 25)
KINDS = 25


# ----------------------------------------------------------------------
#  the carvings
# ----------------------------------------------------------------------
def leaves():
    """A wavy stem with a leaf in every bend, between two rolls."""
    r = nm.Relief(64, 32, True)
    for y in (1.8, 30.2):
        r.add(lambda p: p.path([(-4, y), (68, y)], 1.6), 2.8, 1.6)
    wave = [(x, 16 + 6.5 * math.sin(x * math.pi / 16)) for x in range(-4, 69)]
    r.add(lambda p: p.path(wave, 1.5), 2.6, 1.5)
    for i in range(4):
        x, s = 8 + i * 16, 1 if i % 2 == 0 else -1           # the bend at x goes down (s 1) or up
        root = np.array((x + 7.0, 16.0))
        for a, n, w in ((0, 10.5, 2.6), (0.75, 7.5, 2.0), (-0.75, 7.5, 2.0)):
            d = np.array((math.sin(a) - 0.75 * math.cos(a), -s * math.cos(a)))
            d = d / np.hypot(*d)
            r.add(lambda p: p.path([tuple(root + d * 1.5), tuple(root + d * n * 0.55), tuple(root + d * n)], w, 0.6), 2.6, 2.2, mode=0.8)
            r.add(lambda p: p.path([tuple(root + d * 2), tuple(root + d * (n - 1))], 0.4), -0.9, 0.5)
        r.add(lambda p: p.blob(x - 0.5, 16 + s * 10.2, 1.9), 2.6, 1.8)
    return nm.done(r, 21, 0.25)


def arcade():
    """One bay of a blind arcade, 32 texels wide: round shafts with a foot and a head, a pointed arch, a trefoil in it."""
    r = nm.Relief(32, 64, True)
    half = 12.5
    rad = 21.0
    top = 20 - math.sqrt(rad * rad - (rad - half) ** 2)

    def opening(p, k):
        """The sunk field inside the arch, k texels smaller all round."""
        pts = [(16 - half + k, 57)]
        for i in range(13):
            y = 20 - (20 - top - k) * i / 12
            pts.append((16 - half + k + (rad - math.sqrt(max(rad * rad - (20 - y) ** 2, 0))), y))
        right = [(32 - x, y) for x, y in reversed(pts)]
        p.polygon(pts + right, fill=255)
    r.add(lambda p: opening(p, 0), -2.6, 1.8, True)
    r.add(lambda p: opening(p, 2.2), -1.6, 1.4, True)
    for x in (0,):                                            # (it repeats: one shaft in every 32)
        r.add(lambda p: p.path([(x, 23), (x, 53)], 2.5), 3.4, 2.5)
        r.add(lambda p: p.polygon([(x - 4, 19), (x + 4, 19), (x + 2.6, 23.5), (x - 2.6, 23.5)], fill=255), 3.6, 2.4)
        r.add(lambda p: p.rectangle([(x - 4.4, 17.4), (x + 4.4, 19)], fill=255), 2.0, 1.0)
        r.add(lambda p: p.rectangle([(x - 3.6, 53), (x + 3.6, 55)], fill=255), 2.6, 1.2)
        r.add(lambda p: p.rectangle([(x - 4.6, 55), (x + 4.6, 58)], fill=255), 2.6, 1.4)
    for a in (-math.pi / 2, math.pi / 6, math.pi * 5 / 6):    # the trefoil
        r.add(lambda p: p.path(nm.circle(16 + 3.6 * math.cos(a), 17.5 + 3.6 * math.sin(a), 3.3, 24), 1.0), 1.9, 1.0)
    r.add(lambda p: p.rectangle([(-2, 59.5), (34, 62)], fill=255), 2.2, 1.2)
    r.add(lambda p: p.rectangle([(-2, 0.6), (34, 1.8)], fill=255), 1.0, 0.6)
    return nm.done(r, 22, 0.3)


def flowers():
    """Four-leaved flowers in rings, between two rolls."""
    r = nm.Relief(64, 32, True)
    for y in (1.8, 30.2):
        r.add(lambda p: p.path([(-4, y), (68, y)], 1.7), 3.0, 1.7)
    for i in range(2):
        x = 16 + i * 32
        r.add(lambda p: p.blob(x, 16, 11.5), -1.8, 1.4, True)
        r.add(lambda p: p.path(nm.circle(x, 16, 11.5), 1.3), 2.2, 1.3)
        for k in range(4):
            a = k * math.pi / 2 + (math.pi / 4 if i else 0)
            d = np.array((math.cos(a), math.sin(a)))
            r.add(lambda p: p.blob(*(np.array((x, 16.0)) + d * 5.2), 3.5), 2.8, 3.0)
            r.add(lambda p: p.path([tuple(np.array((x, 16.0)) + d * 3), tuple(np.array((x, 16.0)) + d * 8)], 0.45), -1.0, 0.6)
        r.add(lambda p: p.blob(x, 16, 2.2), 2.6, 2.0)
        r.add(lambda p: p.polygon([(x + 16, 11), (x + 18.6, 16), (x + 16, 21), (x + 13.4, 16)], fill=255), 2.4, 2.0)
    return nm.done(r, 23, 0.25)


def frame(seed):
    r = nm.Relief(64, 64)

    def ring(a, b):
        def f(p):
            p.rectangle([(a, a), (64 - a, 64 - a)], fill=255)
            p.rectangle([(b, b), (64 - b, 64 - b)], fill=0)
        return f
    r.add(ring(0.8, 4.6), 2.8, 1.9)
    r.add(ring(5.6, 6.8), 0.9, 0.7)
    return r


def rose():
    """A round window in stone: twelve pointed lights about a flower."""
    r = frame(1)
    c = 32.0
    r.add(lambda p: p.blob(c, c, 24.5), -2.4, 1.6, True)
    r.add(lambda p: p.path(nm.circle(c, c, 24.0, 60), 1.5), 2.8, 1.5)
    for i in range(12):
        a = i * math.pi / 6
        d, n = np.array((math.cos(a), math.sin(a))), np.array((-math.sin(a), math.cos(a)))
        r.add(lambda p: p.path([tuple(c + d * 8.5), tuple(c + d * 17)], 0.9), 2.3, 0.9)
        b = a + math.pi / 12
        e = np.array((math.cos(b), math.sin(b)))
        r.add(lambda p: p.path(nm.circle(c + e[0] * 18.4, c + e[1] * 18.4, 3.9, 20), 0.85), 2.2, 0.9)
    r.add(lambda p: p.path(nm.circle(c, c, 8.0, 40), 1.1), 2.4, 1.1)
    nm.flower(r, c, c, 6.5, 8)
    for x, y in ((11, 11), (53, 11), (11, 53), (53, 53)):
        nm.flower(r, x, y, 4.2, 4)
    return nm.done(r, 24, 0.25)


def cross():
    """A cross with widening arms in a ring, a knot over it, leaves in the corners."""
    r = frame(2)
    c = 32.0
    for i in range(4):
        a = i * math.pi / 2
        d, n = np.array((math.cos(a), math.sin(a))), np.array((-math.sin(a), math.cos(a)))
        r.add(lambda p: p.polygon([tuple(c + n * 2.4), tuple(c + d * 23 + n * 7.5), tuple(c + d * 20.5), tuple(c + d * 23 - n * 7.5), tuple(c - n * 2.4)], fill=255), 3.6, 3.2, mode=1.0)
        r.add(lambda p: p.path([tuple(c + d * 5), tuple(c + d * 18)], 0.6), -1.1, 0.7)
    for rad in (14.5, 11.3):
        r.add(lambda p: p.path(nm.circle(c, c, rad, 50), 1.2), 2.6, 1.2, mode=2.6)
    r.add(lambda p: p.blob(c, c, 4.6), 3.2, 4.2, mode=2.4)
    r.add(lambda p: p.blob(c, c, 1.6), -1.5, 1.2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            q = np.array((c + sx * 13.0, c + sy * 13.0))
            d = np.array((sx, sy)) * R
            r.add(lambda p: p.path([tuple(q), tuple(q + d * 9)], 3.0, 0.8), 2.4, 2.4)
            r.add(lambda p: p.path([tuple(q), tuple(q + d * 8)], 0.45), -0.9, 0.5)
    return nm.done(r, 25, 0.25)


R = math.sqrt(0.5)


def door():
    """Four oak planks, three iron bands with nails, a ring."""
    r = nm.Relief(32, 64)
    for i in range(4):
        r.add(lambda p: p.rectangle([(i * 8 + 0.5, 0), (i * 8 + 7.5, 64)], fill=255), 1.5, 1.2)
    rng = np.random.default_rng(26)
    for _ in range(26):                                       # the grain
        x, y = rng.uniform(1, 31), rng.uniform(0, 64)
        r.add(lambda p: p.path([(x, y), (x + rng.uniform(-.6, .6), y + rng.uniform(6, 16))], 0.3), -0.5, 0.5)
    for y in (9, 32, 55):
        r.add(lambda p: p.rectangle([(1, y - 2.4), (31, y + 2.4)], fill=255), 1.4, 0.9, True, mode=1.6)
        for x in (4, 12, 20, 28):
            r.add(lambda p: p.blob(x, y, 1.4), 1.4, 1.3)
    r.add(lambda p: p.path(nm.circle(25, 40, 3.2, 20), 0.9), 2.0, 0.9)
    return nm.done(r, 26, 0.1)


def curtain():
    """The curtain's picture, 64 x 64, its pattern's strength 0 to 1: pointed lozenges of two waving lines, a flower in each; the weave under it."""
    r = nm.Relief(64, 64, True)
    for s in (-1, 1):
        line = [(16 + s * 14.5 * math.sin(y * math.pi / 64), y) for y in range(0, 65)]
        for dx, dy in ((0, 0), (32, 32)):
            r.add(lambda p: p.path([(x + dx, y + dy) for x, y in line], 1.1), 1.0, 0.7)
    for x, y in ((16, 32), (48, 0)):
        for a in range(8):
            d = np.array((math.sin(a * math.pi / 4), math.cos(a * math.pi / 4)))
            k = 11.0 if a % 4 == 0 else 6.5
            r.add(lambda p: p.path([tuple(np.array((x, y)) + d * k * 0.3), tuple(np.array((x, y)) + d * k)], 1.7, 0.5), 1.0, 0.7)
        r.add(lambda p: p.blob(x, y, 1.6), 1.0, 0.7)
    for x, y in ((16, 0), (48, 32)):
        r.add(lambda p: p.polygon([(x, y - 3), (x + 3, y), (x, y + 3), (x - 3, y)], fill=255), 1.0, 0.7)
    r.smooth(0.45)
    z = r.z
    z = z.reshape(64, z.shape[0] // 64, 64, z.shape[1] // 64).mean((1, 3))
    y, x = np.mgrid[0:64, 0:64]
    return np.clip(0.10 + 0.05 * ((x + y) % 2) + 0.85 * np.clip(z / 0.9, 0, 1), 0, 1)


def pictures():
    out = []
    for name, f in zip(NAMES, (nm.brick, leaves, arcade, flowers, nm.cobble, nm.coffer, door, rose, cross)):
        r = f()
        out.append((name, nm.slopes(r.z, r.wrap), nm.stone(r.z, r.wrap, np.random.default_rng(200 + len(out)))))
    return out


def art(pics):
    """The file of the texels, and the table: width, height, normals, at half size, stone, at half size."""
    data, table = bytearray(nm.orb()), []

    def put(b):
        while len(data) & 15:
            data.append(0)
        data.extend(b)
        return len(data) - len(b)
    for name, s, c in pics:
        h, w = c.shape
        table.append((w, h, put(nm.ia16(s).tobytes()), put(nm.ia16(nm.level(s, True)).tobytes()), put(nm.i4(c)), put(nm.i4(nm.half(c))), 0, 0))
    put(nm.i4(curtain()))                     # the last 2,048 bytes: ab_curtain.n64 has a record of its own for it
    return bytes(data), table


# ----------------------------------------------------------------------
#  the meshes
# ----------------------------------------------------------------------
class Mesh:
    def __init__(self, kind, what):
        self.slot, self.v, self.t, self.at = kind * 16 + what, [], [], {}

    def corner(self, p, n, s, t, color):
        """A vertex; the one that is there already if it is the same in everything."""
        v = (tuple(int(round(x * 256)) for x in p), tuple(int(round(x * 32767)) for x in n), int(round(s * 32)), int(round(t * 32)), tuple(color))
        if v not in self.at:
            self.at[v] = len(self.v)
            self.v.append(v)
        return self.at[v]

    def triangle(self, i, j, k, n):
        """Its front is the side the normal n points to: seen from there its corners go round against the clock."""
        a, b, c = (np.array(self.v[x][0], float) for x in (i, j, k))
        d = np.dot(np.cross(b - a, c - a), n)
        assert abs(d) > 1e-6
        assert max(math.dist(a, b), math.dist(b, c), math.dist(c, a)) < LONGEST * 256
        self.t.append((i, j, k) if d > 0 else (i, k, j))

    def flat(self, f, spot, ring, tex, start=(0.0, 0.0), off=(0.0, 0.0), fans=None):
        """A flat piece that faces as orientation f. ring: its outline in meters, right and down; spot: where its (0, 0) is; tex: texels a
        meter, across and down; start: where the texture begins. Vertices may stand on straight edges. fans: the triangles, when it is hollow."""
        n, t, b = (np.array(v, float) for v in nm.FRAMES[f])
        color = nm.frame_colours(f)[0]
        at = [self.corner(np.array(spot, float) + t * x + b * y, n, (x - start[0]) * tex[0] + off[0], (y - start[1]) * tex[1] + off[1], color) for x, y in ring]
        for i, j, k in (fans or nm.triangles(tuple(ring))):
            self.triangle(at[i], at[j], at[k], n)
        return self


def box(x0, x1, y0, y1, top=(), right=(), bottom=(), left=()):
    """An outline with more vertices on its edges: their places across, or down."""
    return [(x0, y0), *((x, y0) for x in sorted(top)), (x1, y0), *((x1, y) for y in sorted(right)), (x1, y1),
            *((x, y1) for x in sorted(bottom, reverse=True)), (x0, y1), *((x0, y) for y in sorted(left, reverse=True))]


def middle(texels):
    """The texture's coordinates are kept round 0, where they fit 16 bits; it repeats every 64 texels."""
    return -64.0 * round(texels / 128)


def passage():
    out = []

    def mesh(kind, what):
        out.append(Mesh(kind, what))
        return out[-1]
    runs = [(a, b) for a in range(4) for b in range(a, 4)]
    for a, b in runs:
        n = b - a + 1
        long = n * SLAB
        run = a * 4 + b
        stone = {k: mesh(k, run) for k in (S_LEAVES, S_ARCADE, S_BRICK, S_FLOWERS)}
        for side in (0, 1):
            # its upper corner where the run begins, going to the right as one looks at the wall
            spot = (-HALF, HIGH, LONG / 2 - a * SLAB) if side == 0 else (HALF, HIGH, LONG / 2 - (b + 1) * SLAB)
            edges = [v for k in range(n) for v in (k * SLAB + P0, k * SLAB + P1)]

            def down(y):
                return HIGH - y
            flowers_, arcade_, leaves_ = ((mesh(k + side, run), stone[s]) for k, s in ((K_FLOWERS, S_FLOWERS), (K_ARCADE, S_ARCADE), (K_LEAVES, S_LEAVES)))
            for k in range(n):                     # slab by slab
                u, v, cut = k * SLAB, (k + 1) * SLAB, edges[2 * k:2 * k + 2]
                for e in flowers_:
                    e.flat(side, spot, box(u, v, 0, down(Y3), bottom=cut), (64 / 0.75, 32 / (HIGH - Y3)), off=(middle(long * 64 / 0.75), 0))
                for e in arcade_:
                    e.flat(side, spot, box(u, v, down(Y2), down(Y1), top=cut), (32 / 0.6, 64 / (Y2 - Y1)), (0, down(Y2)), (middle(long * 32 / 0.6), 0))
                for e in leaves_:
                    e.flat(side, spot, box(u, v, down(Y1), down(0)), (64 / 0.75, 32 / Y1), (0, down(Y1)), (middle(long * 64 / 0.75), 0))
            for e in (mesh(K_BRICK + side, run), stone[S_BRICK]):
                for k in range(n):                 # beside the panel, on each side of it
                    for u, v, right, left in ((0, P0, (down(YM),), ()), (P1, SLAB, (), (down(YM),))):
                        e.flat(side, spot, box(k * SLAB + u, k * SLAB + v, down(Y3), down(Y2), right=right, left=left), (64, 64), (0, down(Y3)), (middle(long * 64), 0))
            upper, lower, both = mesh(K_UPPER + side, run), mesh(K_LOWER + side, run), mesh(K_PANEL + side, run)
            for u in edges[::2]:
                k = 64 / (P1 - P0)
                upper.flat(side, spot, box(u, u + P1 - P0, down(Y3), down(YM)), (k, k), (u, down(Y3)))
                lower.flat(side, spot, box(u, u + P1 - P0, down(YM), down(Y2)), (k, k), (u, down(YM)))
                both.flat(side, spot, box(u, u + P1 - P0, down(Y3), down(YM)), (k, k), (u, down(Y3)))
                both.flat(side, spot, box(u, u + P1 - P0, down(YM), down(Y2)), (k, k), (u, down(Y3)))
        # the floor goes south as its texture goes down, the ceiling north; each in three parts across, as wide as the doors and what is beside them
        floor, ceiling = mesh(K_FLOOR, run), mesh(K_CEILING, run)
        for k in range(n):
            for u, v in ((0, HALF - DOOR), (HALF - DOOR, HALF + DOOR), (HALF + DOOR, 2 * HALF)):
                part = box(u, v, k * SLAB, (k + 1) * SLAB)
                floor.flat(4, (-HALF, 0, LONG / 2 - (b + 1) * SLAB), part, (64, 64), (HALF, 0), (0, middle(long * 64)))
                ceiling.flat(5, (-HALF, HIGH, LONG / 2 - a * SLAB), part, (32 / 0.6, 32 / 0.6), off=(-64, middle(long * 32 / 0.6)))
    for end in (0, 1):                             # the south end faces north (orientation 3), the north end south (2)
        f = 3 - end
        spot = (HALF, HIGH, LONG / 2) if end == 0 else (-HALF, HIGH, -LONG / 2)
        l, r, w = HALF - DOOR, HALF + DOOR, 2 * HALF
        bands = (HIGH - Y2, HIGH - Y1)
        e = mesh(K_END, end)
        t = ((64, 64), (0, HIGH - Y3), (-128, 0))
        e.flat(f, spot, box(0, l, HIGH - Y3, HIGH, right=(HIGH - DOOR_HIGH,), left=bands), *t)
        e.flat(f, spot, box(r, w, HIGH - Y3, HIGH, right=bands, left=(HIGH - DOOR_HIGH,)), *t)
        e.flat(f, spot, box(l, r, HIGH - Y3, HIGH - DOOR_HIGH), *t)
        mesh(K_ENDTOP, end).flat(f, spot, box(0, w, 0, HIGH - Y3, top=(l, r), bottom=(l, r)), (64 / 0.75, 32 / (HIGH - Y3)), off=(-128, 0))
        mesh(K_DOOR, end).flat(f, spot, box(l, r, HIGH - DOOR_HIGH, HIGH), (32 / (r - l), 64 / DOOR_HIGH), (l, HIGH - DOOR_HIGH))
    # THE ARCH. Each half of its opening is a part of a circle about a point on the other side of the middle
    rise = APEX - SPRING
    rad = (rise * rise + OPEN * OPEN) / (2 * OPEN)
    last = math.asin(rise / rad)
    bow = [(rad - OPEN - rad * math.cos(last * i / 4), SPRING + rad * math.sin(last * i / 4)) for i in range(5)]
    bow[-1] = (0.0, APEX)
    for face in (0, 1):                            # its south side (orientation 2) and its north side (3)
        f, z = 2 + face, DEEP if face == 0 else -DEEP
        e = mesh(K_ARCH, face)
        for s in (-1, 1):
            q = [(s * HALF, 0), (s * OPEN, 0), (s * OPEN, SPRING), (s * HALF, SPRING)]
            g = [(s * HALF, HIGH), (s * HALF, SPRING)] + [(s * -x if s > 0 else x, y) for x, y in bow] + [(0, HIGH)]
            for ring, fan in ((q, [(0, 1, 2), (0, 2, 3)]), (g, [(0, i, i + 1) for i in range(1, len(g) - 1)])):
                right = 1 if face == 0 else -1
                e.flat(f, (-HALF * right, HIGH, z), [(HALF + x * right, HIGH - y) for x, y in ring], (64, 64), (0, HIGH - Y3), (-128, 0), fan)
    e = mesh(K_INSIDE, 0)                          # inside it, without a map: the normals run from corner to corner
    for s in (-1, 1):
        line = [((-OPEN, 0.0), (1.0, 0.0))] + [((x, y), (math.cos(last * i / 4), -math.sin(last * i / 4))) for i, (x, y) in enumerate(bow)]
        along, before = 0.0, None
        for (x, y), (nx, ny) in line:
            if before:
                along += math.hypot(x - before[2], y - before[3])
            at = [e.corner((-s * x, y, z), (-s * nx, ny, 0), (z + DEEP) * 64, along * 64, [int(round(127.5 + 89.25 * v)) for v in (-s * nx, ny, 0)]) for z in (-DEEP, DEEP)]
            if before:
                m = np.array((-s * (nx + before[4]), ny + before[5], 0))
                e.triangle(before[0], before[1], at[1], m)
                e.triangle(before[0], at[1], at[0], m)
            before = (*at, x, y, nx, ny)
    e = mesh(K_INSIDE, 1)                          # the curtain's bar, a stick of six sides from the left wall, and its end
    x0, x1, y, z, rad = -HALF, 0.06, 3.035, 0.38, 0.035

    def tint(n):
        return [int(round(127.5 + 89.25 * v)) for v in n]
    ring = []
    for i in range(7):
        n = (0.0, math.cos(i * math.pi / 3), math.sin(i * math.pi / 3))
        ring.append([e.corner((x, y + rad * n[1], z + rad * n[2]), n, 2 + i * 4.5, t, tint(n)) for x, t in ((x0, 1), (x1, 62))])
    for (a, b), (c, d) in zip(ring, ring[1:]):
        m = np.array(e.v[a][1], float) + np.array(e.v[c][1], float)
        e.triangle(a, b, d, m)
        e.triangle(a, d, c, m)
    n = (1.0, 0.0, 0.0)
    cap = [e.corner((x1, y + rad * math.cos(i * math.pi / 3), z + rad * math.sin(i * math.pi / 3)), n, 10 + i, 30, tint(n)) for i in range(6)]
    for i in range(1, 5):
        e.triangle(cap[0], cap[i], cap[i + 1], np.array(n))
    return out


def scene(meshes, table):
    size = 16 + 32 * (len(table) + len(meshes))
    head, body = bytearray(), bytearray()
    assert len({m.slot for m in meshes}) == len(meshes)
    for m in meshes:
        at = size + len(body)
        for p, n, s, t, c in m.v:
            assert max(abs(s), abs(t)) < 32768
            body += struct.pack('>8h4B', *p, *n, s, t, *c, 255)
        to = size + len(body)
        for t in m.t:
            body += struct.pack('>3H', *t)
        while len(body) & 3:
            body.append(0)
        head += struct.pack('>8i', len(m.v), len(m.t), at, to, m.slot, 0, 0, 0)
    out = b'PASS' + struct.pack('>3i', len(table), len(meshes), 0)
    for t in table:
        out += struct.pack('>8i', *t)
    return out + bytes(head) + bytes(body)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else '.'
    pics = pictures()
    texels, table = art(pics)
    meshes = passage()
    data = scene(meshes, table)
    open(os.path.join(out, 'ab_pass_art.bin'), 'wb').write(texels)
    open(os.path.join(out, 'ab_pass.bin'), 'wb').write(data)
    if len(sys.argv) > 2:
        sheet = Image.new('RGB', (3 * 276, 3 * 136), (30, 30, 40))
        for i, (name, s, c) in enumerate(pics):
            n = np.stack([s[0], s[1], np.ones_like(s[0])], -1)
            n /= np.linalg.norm(n, axis=-1, keepdims=True)
            lit = np.clip(n @ np.array((-0.55, -0.6, 0.58)), 0, 1) * c
            for k, a in enumerate((np.clip(lit * 1.3, 0, 1), np.clip(n * 0.5 + 0.5, 0, 1))):
                im = Image.fromarray((a * 255).astype(np.uint8)).convert('RGB')
                im = im.resize((im.width * 2, im.height * 2), Image.NEAREST)
                sheet.paste(im, ((i % 3) * 276 + k * 136, (i // 3) * 136))
        sheet.save(os.path.join(out, 'ab_pass.png'))
    print('ab_passage: %d pictures, %d bytes; %d meshes, %d vertices, %d triangles, %d bytes'
          % (len(table), len(texels), len(meshes), sum(len(m.v) for m in meshes), sum(len(m.t) for m in meshes), len(data)))


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""ab_carve.py - what the fourth act adds to the court: the carved slab, its normals and its stone, the banner's frame

  python -I ab_carve.py <folder>     writes ab_four.bin

The carving is the tree of nm_art.py: a height field drawn from rules with a fixed seed, 128 x 128 texels, and its half. Where everything stands: ab_four.py.
ab_four.bin, big-endian: "FOUR", the meshes, those of them that belong to the court's picture, 0 (32 bits each); the texels, 51,200 bytes:
    + 0 the normals, 16 bits (IA16), in eight pieces of 64 x 32, two across; + 32,768 the same at half size, in two pieces; + 40,960 the stone's brightness, 4 bits, 128 x 128; + 49,152 at half size
then the meshes as in ab_scene.bin (ab_assets.py). The court's first: the slab, its face, the frame, the two that only the lantern's map holds, and the four of the dark layer over the painted
wall. Two kinds more: 256, drawn black into the court; 512, a dark layer, which no pass of the court draws.
Then the window's: eight pieces of the normals, two at half size; two of the stone, one at half size; the face's plane, half a foot wider to each side. Their color is the normal's part that PaFaces explains.
Last, 640 bytes, the act's own lamps' ways, as in ab_lamps.bin.
THE FACE IS ONE GRID OF 2 x 4 in every one of them, with the same corners: so the black face in the court and the lit one in the window cover the same pixels.
"""
import importlib.util
import math
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


B = load("ab_four")
A, nm = B.A, load("nm_art")
WEST, EAST, FOOT, TOP, FACE, BACK = B.SLAB
BLACK, LAYER, COLS, ROWS = 256, 512, 2, 4


def grid(m, c0, c1, r0, r1, texels, col):
    """the face's squares c0 to c1, r0 to r1, in one part; texels(c, r): a corner's S and T"""
    at, verts, tris, w = {}, [], [], c1 - c0 + 1
    for r in range(r0, r1 + 1):
        for c in range(c0, c1 + 1):
            verts.append(((EAST + (WEST - EAST) * c / COLS, TOP + (FOOT - TOP) * r / ROWS, FACE), (0, 0, -1), texels(c, r), col))
    for r in range(r1 - r0):
        for c in range(c1 - c0):
            k = r * w + c
            tris += [(k, k + w, k + w + 1), (k, k + w + 1, k + 1)]
    m.part(verts, tris)
    return m


def face(name, kind):
    return grid(A.Mesh(name, A.PLASTER, kind), 0, COLS, 0, ROWS, lambda c, r: (c * .85 * 32, r * .425 * 32), A.STONE)


def casters():
    s, f = A.Mesh("slab in the map", A.PLASTER, 2), A.Mesh("frame in the map", A.PLASTER, 2)
    s.box(WEST - .2, -A.LAP, FACE - .2, EAST + .2, FOOT, BACK + .2, A.STONE, "tnsew")
    s.box(WEST, FOOT - .03, FACE, EAST, TOP, BACK, A.STONE, "tnsew")
    s.box(WEST - .04, TOP, FACE + .02, EAST + .04, TOP + .36, BACK, A.STONE, "tnsew")
    w, e, top, z = B.BANNER
    for x in (w - .12, e + .12):
        f.box(x - .05, -A.LAP, z - .05, x + .05, top + .12, z + .05, A.STONE, "nsew")
    f.box(w - .25, top, z - .05, e + .25, top + .1, z + .05, A.STONE, "tbnsew")
    for m in (s, f):
        A.lit_side(m)
    return [s, f]


def window_pieces():
    col, out = tuple(int(q) for q in nm.frame_colours(3)[0]), []
    for r in range(4):                                                                     # the normals, one square each
        for c in range(2):
            out.append(grid(A.Mesh("normals %d %d" % (c, r), 0, 1), c, c + 1, r, r + 1, lambda i, j: ((i - c) * 64, (j - r) * 32), col))
    for r in (0, 2):                                                                       # at half size: 64 x 32 texels are two squares across and two down
        out.append(grid(A.Mesh("normals, half, %d" % r, 0, 1), 0, 2, r, r + 2, lambda i, j: (i * 32, (j - r) * 16), col))
    for r in (0, 2):
        out.append(grid(A.Mesh("stone %d" % r, 0, 1), 0, 2, r, r + 2, lambda i, j: (i * 64, (j - r) * 32), (255, 255, 255)))
    out.append(grid(A.Mesh("stone, half", 0, 1), 0, 2, 0, 4, lambda i, j: (i * 32, j * 16), (255, 255, 255)))
    w, e, lo, hi = WEST - .15, EAST + .15, FOOT - .15, TOP + .15
    m = A.Mesh("the plane", 0, 1)
    m.part([((x, y, FACE), (0, 0, -1), (0, 0), (0, 0, 0)) for x, y in ((e, hi), (w, hi), (e, lo), (w, lo))], [(0, 2, 3), (0, 3, 1)])
    out.append(m)
    return out


def texels():
    r = nm.tree()
    s, c = nm.slopes(r.z, r.wrap), nm.stone(r.z, r.wrap, np.random.default_rng(240))
    full, half = nm.ia16(s), nm.ia16(nm.level(s, True))
    assert full.shape == (128, 128, 2) and half.shape == (64, 64, 2)
    out = b"".join(full[y:y + 32, x:x + 64].tobytes() for y in range(0, 128, 32) for x in (0, 64)) + half.tobytes() + nm.i4(c) + nm.i4(nm.half(c))
    assert len(out) == 51200
    return out


def packed():
    t = B.things()
    layer = [q[0] for q in B.dark_layer()]
    for q in layer:
        q.kind = 128 | LAYER
    court = [t[0][0], face("its face", 1 | 128 | BLACK), t[2][0]] + casters() + layer
    every = court + window_pieces()
    b = b"FOUR" + struct.pack(">3I", len(every), len(court), 0) + texels()
    for m in every:
        b += struct.pack(">4I", m.texture, len(m.v), len(m.t), m.kind)
        for p, st, c, n in m.v:
            b += struct.pack(">5h3B3b", *p, *st, *c, *n)
        for q in m.t:
            b += struct.pack(">4H", *q)
    return b + A.ways(B.own_lamps()), every


def main():
    b, every = packed()
    open(os.path.join(sys.argv[1], "ab_four.bin"), "wb").write(b)
    print("the fourth act: %d meshes, %d vertices, %d triangles, %d bytes" % (len(every), sum(len(m.v) for m in every), sum(len(m.t) for m in every), len(b)))


if __name__ == "__main__":
    main()

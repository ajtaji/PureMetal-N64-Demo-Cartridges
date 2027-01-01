# sm_order.py - the splats of so_order.py with what the ground can hide, as files for the cartridge; for the PureMetal Forge demo SplatGarden
#   main(folder)     writes sm_splats.bin, sm_recs.bin, sm_normals.bin, sm_groups.bin, sm_cells.bin and sm_mesh.bin
import math
import os
import struct
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import so_order as O                     # the groups, the records

S = O.S                                  # the garden, the mesh


# ---------------------------------------------------------------- what the ground can hide
LOW = np.array([[float(S.gh(np.float64(-27 + 3 * i), np.float64(-27 + 3 * j))) - .15 for j in range(19)] for i in range(19)])


def dark(x, z):
    """the height of the dark mesh's ground, or of its water"""
    i, j = np.clip(np.floor((x + 27) / 3), 0, 17), np.clip(np.floor((z + 27) / 3), 0, 17)
    u, v = (x + 27) / 3 - i, (z + 27) / 3 - j
    i, j = i.astype(int), j.astype(int)
    a, b, c, d = LOW[i, j], LOW[i + 1, j], LOW[i, j + 1], LOW[i + 1, j + 1]
    y = np.where(u + v <= 1, a + (b - a) * u + (c - a) * v, d + (c - d) * (1 - u) + (b - d) * (1 - v))
    return np.where((abs(x) < 8) & (abs(z) < 8), np.maximum(y, -.45), y)


def eyes(step=2.0):
    """where one can stand, each so many meters, 1.6 meters above the ground"""
    out = []
    for x in np.arange(-25.5, 26, step):
        for z in np.arange(-25.5, 26, step):
            e = .25
            slope = math.hypot(S.gh(x + e, z) - S.gh(x - e, z), S.gh(x, z + e) - S.gh(x, z - e)) / (2 * e)
            if slope < .62 and S.gh(x, z) > -.45:
                out.append((x, float(S.gh(x, z)) + 1.6, z))
    return np.array(out)


def sector(x, z):                        # the eighth of the round in which (x, z) lies
    return (x > 0) * 1 + (z > 0) * 2 + (abs(x) > abs(z)) * 4


def hides(p, groups):
    """which splats lie in the ground; for each group and eighth how far its farthest corner may be (squared, 32nds of a meter, / 128)"""
    q = p / 256.
    buried = q[:, 1] < dark(q[:, 0], q[:, 2])
    G = np.array(groups)
    of = np.repeat(np.arange(len(G)), G[:, 1])[~buried]
    q = (q[~buried] + [0, .05, 0]).astype(np.float32)
    near = np.full((len(G), 8), 999.)
    mid, half = G[:, 2:5] / 32, G[:, 5:8] / 32
    steps = [.1, .2, .3, .4, .5, .6, .68, .76, .83, .89, .93, .96, .98, .995]
    for e in eyes().astype(np.float32):
        h = np.zeros(len(q), bool)
        for t in steps:
            x = e + (q - e) * np.float32(t)
            h |= x[:, 1] < dark(x[:, 0], x[:, 2])
        g = np.unique(of[h])
        t = mid[g] - e
        far = np.hypot(abs(t[:, 0]) + half[g, 0], abs(t[:, 2]) + half[g, 2])
        s = sector(t[:, 0], t[:, 2])
        near[g, s] = np.minimum(near[g, s], far)
    far = np.where(near > 900, 65535, np.floor((np.maximum(near - 1, 0) * 32) ** 2 / 128)).astype(int)     # (a meter less: one stands between the places tried)
    return buried, far


def uprights(shapes):
    """what stands up of the mesh: x, z, radius, top, 256ths of a meter"""
    return [(round(s[1] * 256), round(s[3] * 256), round(s[4] * 256), round((s[5] if s[0] else s[2] + .8 + s[6][1] * .75) * 256)) for s in shapes]


def level():
    L = O.level()
    buried, far = hides(L[0], L[6])
    for c in L[7]:                       # the longest reach of a splat of the cell
        c[13] = max(g[12] for g in L[6][c[0]:c[0] + c[1]])
    return L + (buried, far, uprights(L[8]))


def main(out):
    L = level()
    p, a, n, c, fine, test, groups, cells, shapes, buried, far, ups = L
    k = len(p)
    splats = np.zeros((k + 1, 16), np.int16)             # the last one is empty
    splats[:k, 0:3] = p
    splats[:k, 3:12] = a.reshape(k, 9)
    raw = np.frombuffer(splats.astype(">i2").tobytes(), np.uint8).reshape(k + 1, 32).copy()
    raw[:k, 24:28] = c
    normals = np.zeros((k, 4), np.int8)
    normals[:, :3] = np.minimum(n >> 7, 127)
    head, body, first = b"", b"", 0
    for q in S.mesh(shapes):
        head += struct.pack(">2i", first, len(q))
        first += len(q)
        body += b"".join(q)
    recs = O.records(fine, c, groups) | buried.astype(np.uint64) << np.uint64(7)
    files = {"splats": raw.tobytes(), "recs": recs.astype(">u8").tobytes(), "normals": normals.tobytes(), "mesh": head + body,
             "groups": b"".join(struct.pack(">2H9hH4h8H", *g, *map(int, f)) for g, f in zip(groups, far)),
             "cells": b"".join(struct.pack(">16i", *x) for x in cells) + b"".join(struct.pack(">4i", *u) for u in ups)}
    for name, data in files.items():
        with open(os.path.join(out, "sm_%s.bin" % name), "wb") as f:
            f.write(data)
    print("splats %d, groups %d, cells %d, things %d, quads %d" % (k, len(groups), len(cells), len(ups), first))

# so_order.py - the splats of sl_cells.py as the cartridge has them: whole numbers, cell by cell, each cell cut into groups; for the PureMetal Forge demo SplatGarden
import math
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sl_cells as S                     # the garden, the mesh

ROOM = 2                                 # meters: a group's box
FINE = 32                                # the order counts places in 32nds of a meter


def level():
    """splats, normals, colors in the cartridge's order; groups; cells; shapes"""
    P, A, N, C, shapes = S.scene()
    rng = np.random.default_rng(8)
    cell = (np.floor((P[:, 0] + 28) / S.CELL) * 100 + np.floor((P[:, 2] + 28) / S.CELL)).astype(int)
    p = np.rint(P * 256).astype(np.int64)
    a = np.rint(A * 2048).astype(np.int64)
    n = np.rint(N * 16384).astype(np.int64)
    c = np.rint(C * 255).astype(np.int64)
    test = (np.abs(n).sum(1) > 0) & (n[:, 1] <= 13107)           # what can be seen from behind: the ground cannot
    weight = np.where(test, 141, 256)
    v = S.roots((a[:, :, 1] ** 2).sum(1))
    h = S.roots(((a[:, :, 0] ** 2).sum(1) + (a[:, :, 2] ** 2).sum(1)) >> 1)
    size = np.sqrt((a ** 2).sum(2).sum(1)) / 2048
    fine = np.floor(P * FINE + .5).astype(np.int64)
    order, groups, cells = [], [], []
    for one in np.unique(cell):
        m = np.where(cell == one)[0]
        m = m[rng.permutation(len(m))]
        q = p[m]
        mid = np.rint(q.mean(0)).astype(np.int64)
        far = int(np.sqrt(((q - mid) ** 2).sum(1).max())) + 77
        wide = max(int(1.7 * np.sqrt(((q - mid)[:, [0, 2]] ** 2).sum(1).mean() / 2)), 77)
        tall = max(int(1.7 * q[:, 1].std()), 77)
        w = weight[m] / 256
        W = w.sum()
        V, H, B = (v[m] * w).sum() / W / 2048, (h[m] * w).sum() / W / 2048, (v[m] * h[m] * w).sum() / W / 2048 ** 2
        first = len(groups)
        key = np.stack([np.floor((P[m, 0] + 28) / ROOM), np.floor((P[m, 2] + 28) / ROOM), np.floor((P[m, 1] + 6) / ROOM), test[m]], 1).astype(int)
        for i, g in enumerate(np.unique(key, axis=0)):
            k = m[(key == g).all(1)]
            faint = c[k, 3] < 128        # the few large faint ones come first and are always drawn
            k = np.concatenate([k[faint], k[~faint]])
            lo, hi = fine[k].min(0), fine[k].max(0)
            groups.append([len(order), len(k), *((lo + hi) >> 1), *(((hi - lo + 1) >> 1) + 1), *lo, int(((i + .5) * .618034 % 1) * 65536),
                           int(math.ceil(.72 * size[k].max() * FINE)), int(faint.sum()), int(g[3]), 0])
            order += list(k)
        cells.append([first, len(groups) - first, *map(int, mid), far, wide, tall, int(round(W * 256)), int(round(V * 65536)), int(round(H * 65536)),
                      int(round((B / (V * H) - 1) * 65536)) if V * H > 0 else 0, len(m), 0, 0, 0])
    return p[order], a[order], n[order], c[order], fine[order], test[order], groups, cells, shapes


def records(fine, c, groups):
    """8 bytes a splat: x, y, z in its group's box (6 bits each at bit 0, 22, 44), its alpha (8), x x + y y + z z (50)"""
    out = np.zeros(len(fine), np.uint64)
    for g in groups:
        k = slice(g[0], g[0] + g[1])
        q = np.minimum(fine[k] - np.array(g[8:11]), 63).astype(np.uint64)
        out[k] = q[:, 0] | q[:, 1] << np.uint64(22) | q[:, 2] << np.uint64(44) | c[k, 3].astype(np.uint64) << np.uint64(8) | (q * q).sum(1) << np.uint64(50)
    return out

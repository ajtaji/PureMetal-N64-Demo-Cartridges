#!/usr/bin/env python3
"""ab_four.py - where the fourth act's things stand, and what stands there more than in the court: the slab without its carved face, the banner's frame, the dark layer, the lamps' places
"""
import importlib.util
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


A = load("ab_assets")

# ---------------------------------------------------------------------- the act's own things
# The court from its other side, looking south. Meters. A carved slab on a foot faces the lantern; a banner hangs between the two, to one side, so that its shadow falls on the
# carving and the eye sees past it. The south wall is painted from end to end.
SLAB = (-2.1, -.4, .3, 2.0, 1.9, 2.15)                # west, east, foot, top, its carved face, its back
BANNER = (-2.45, -.95, 2.25, .9)                        # west, east, where it hangs, z
BROWS = 16                                              # its rows; the passage's has 24
PAINT = (-10., 10., 125 / 32 - 4, 125 / 32, 302 / 32, .25)     # west, east, foot, top, z, a tile's size: five surfaces of 16 x 16 tiles, 4 levels (ab_wall.py)
OWN = (("north, south", -6.0, 1.7, 8.75), ("north, south", -2.4, 1.9, 8.75), ("north, south", 1.6, 1.6, 8.75), ("north, south", 5.6, 1.8, 8.75), ("ground", -3.6, .7, 4.8),
       ("ground", 1.9, .7, 4.9), ("ground", -.9, .7, 6.2), ("ground", 4.3, .7, 2.6), ("west, east", -8.75, 1.5, 3.0), ("west, east", 8.75, 1.5, 3.4), ("round", -5.0, 1.1, .4), ("ground", -4.4, .7, 2.2))


def slab():
    """The stone without its face. NOTHING OF IT LIES UNDER THE FACE, and along each edge it has the face's own corners (2 x 4 squares, ab_carve.py). Then an edge has the same pixels for both
    sides, and no pixel of the stone gets the face's light."""
    a, b, y0, y1, z0, z1 = SLAB
    m = A.Mesh("slab", A.PLASTER, 129)

    def sheet(o, u, v, us, vs):
        """from o along u and v, with corners at us and vs meters; seen from the side u x v points to"""
        o, u, v, w = np.array(o, float), np.array(u, float), np.array(v, float), len(us)
        verts = [(o + u * i + v * j, np.cross(u, v), (i * A.TEXELS, (vs[-1] - j) * A.TEXELS), A.STONE) for j in vs for i in us]
        k = [r * w + c for r in range(len(vs) - 1) for c in range(w - 1)]
        m.part(verts, [t for q in k for t in ((q, q + 1, q + w + 1), (q, q + w + 1, q + w))])
    west, east, north, south, mid = a - .2, b + .2, z0 - .2, z1 + .2, (b - a) / 2
    xs, zs = [0, .2, .2 + mid, .2 + 2 * mid, .4 + 2 * mid], [0, .2, .2 + z1 - z0, .4 + z1 - z0]
    low, rows = y0 + A.LAP, [(y1 - y0) * k / 4 for k in range(5)]
    sheet((east, -A.LAP, north), (-1, 0, 0), (0, 1, 0), xs, [0, low])                      # the foot: its north side, its ends
    sheet((east, -A.LAP, south), (0, 0, -1), (0, 1, 0), [zs[3] - z for z in reversed(zs)], [0, low])
    sheet((west, -A.LAP, north), (0, 0, 1), (0, 1, 0), zs, [0, low])
    back = [0, zs[3] - zs[2], zs[3] - zs[1]]                                               # its top: before the face, beside the stone, behind it
    sheet((west, y0, z0), (1, 0, 0), (0, 0, -1), xs, [0, .2])
    sheet((west, y0, south), (1, 0, 0), (0, 0, -1), [0, .2], back)
    sheet((b, y0, south), (1, 0, 0), (0, 0, -1), [0, .2], back)
    sheet((a, y0, south), (1, 0, 0), (0, 0, -1), [0, mid, 2 * mid], [0, .2])
    sheet((b, y0, z1), (0, 0, -1), (0, 1, 0), [0, z1 - z0], rows)                          # the stone: its ends, its back, its top
    sheet((a, y0, z0), (0, 0, 1), (0, 1, 0), [0, z1 - z0], rows)
    sheet((a, y0, z1), (1, 0, 0), (0, 1, 0), [0, mid, 2 * mid], [0, y1 - y0])
    sheet((a, y1, z1), (1, 0, 0), (0, 0, -1), [0, mid, 2 * mid], [0, z1 - z0])
    # crowning stone lintel stepped 2 cm behind FACE (z0) and strictly above TOP (y1) in one batch (<= 16 batches for AbTris!)
    lx0, lx1, ly0, ly1, lz0, lz1 = a - .04, b + .04, y1, y1 + .36, z0 + .02, z1
    lv, lt = [], []
    for o, u, v in (
        ((lx1, ly0, lz0), (lx0 - lx1, 0, 0), (0, ly1 - ly0, 0)),   # north (front, flush with face at z0)
        ((lx0, ly0, lz1), (lx1 - lx0, 0, 0), (0, ly1 - ly0, 0)),   # south (back)
        ((lx1, ly0, lz1), (0, 0, lz0 - lz1), (0, ly1 - ly0, 0)),   # east
        ((lx0, ly0, lz0), (0, 0, lz1 - lz0), (0, ly1 - ly0, 0)),   # west
        ((lx0, ly1, lz1), (lx1 - lx0, 0, 0), (0, 0, lz0 - lz1)),   # top
    ):
        o, u, v = np.array(o, float), np.array(u, float), np.array(v, float)
        n = np.cross(u, v)
        ul, vl = np.linalg.norm(u) * A.TEXELS, np.linalg.norm(v) * A.TEXELS
        k = len(lv)
        lv += [(o, n, (0, vl), A.STONE), (o + u, n, (ul, vl), A.STONE), (o + u + v, n, (ul, 0), A.STONE), (o + v, n, (0, 0), A.STONE)]
        lt += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    m.part(lv, lt)
    return m


def things():
    """what stands there more than in the court: the camera's meshes and the map's"""
    a, b, y0, y1, z0, z1 = SLAB
    s = slab()
    n = A.Mesh("its face", A.PLASTER, 129)
    n.grid((b, y0, z0), (a - b, 0, 0), (0, y1 - y0, 0), 3, 2, A.STONE)
    f = A.Mesh("the banner's frame", A.PLASTER, 1)
    w, e, top, z = BANNER
    for x in (w - .12, e + .12):
        f.box(x - .05, -A.LAP, z - .05, x + .05, top + .12, z + .05, A.STONE, "nsew")
    f.box(w - .25, top, z - .05, e + .25, top + .1, z + .05, A.STONE, "tbnsew")
    return [(m, np.array([v[0] for v in m.v], float) / m.unit, np.array([t[:3] for t in m.t])) for m in (s, n, f)]


def dark_layer():
    out = []
    for j in range(4):
        m = A.Mesh("painted wall %d" % j, A.NONE, 129)
        m.grid((9.6 - 4.8 * j, -A.LAP, PAINT[4]), (-4.8, 0, 0), (0, PAINT[3] + A.LAP, 0), 4, 3, A.WALL)
        out.append((m, np.array([v[0] for v in m.v], float) / m.unit, np.array([t[:3] for t in m.t])))
    return out


def own_lamps():
    keep = A.PLACES
    A.PLACES = OWN
    try:
        return A.small_lamps()
    finally:
        A.PLACES = keep


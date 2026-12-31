"""oc_assets.py - everything Ocean needs that is made before it runs; draws, computes and downloads nothing from outside

    python -I oc_assets.py OUTPUT_FOLDER

writes oc_sea.bin (oc_sea.py's tables and the numbers of oc_paint.n64rsp and oc_mesh.n64rsp) and oc_mesh.bin (the grid's
quarters and the scenery, meshes of LibPureMetal64's version 4) and oc_art.bin (three pictures).
"""
import math
import os
import struct
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oc_scene as scene                                    # noqa: E402
import oc_sea as sea                                        # noqa: E402

CELL = 1.25                                                 # a cell of the long sea in units
# the grid's rings: cells of the sea a cell, the mesh's units a cell of the sea, the height's factor
RINGS = ((1, 160, 512), (2, 160, 512), (4, 160, 512), (8, 160, 512), (16, 40, 128), (96, 40, 128))
HOLES = (0, 6, 6, 6, 6, 2)                                     # cells of a quarter that the finer ring fills
WIDE = {4: (0, 1, 2, 3, 4, 5, 6, 9, 12), 5: (0, 1, 2, 4, 6, 8)}  # the far rings' columns: wider away from the finer ring, 3D bytes saved
SUN = np.array([0.12, 0.13, -1.0]) / np.linalg.norm([0.12, 0.13, -1.0])
ACROSS = SUN[[0, 2]] / np.hypot(SUN[0], SUN[2])
HORIZON = np.array([1.00, 0.60, 0.30])
MIDDLE = np.array([0.62, 0.40, 0.50])
TOP = np.array([0.18, 0.21, 0.42])
GOLD = np.array([1.00, 0.93, 0.66])
DEEP = np.array([0.03, 0.12, 0.20])


def q(v):
    return max(-32768, min(32767, int(round(v * 32768))))


def sky(d):
    """The sky's colour in direction d, as oc_mesh.n64rsp works it out for the mirrored ray."""
    el = min(max(d[1], 0.0), 1.0)
    az = (d[0] * ACROSS[0] + d[2] * ACROSS[1]) / max(math.hypot(d[0], d[2]), 1e-6)
    c = HORIZON + (MIDDLE - HORIZON) * min(3 * el, 1) + (TOP - MIDDLE) * 4 / 3 * max(el - 0.3125, 0)
    return c * (0.45 * (0.5 + 0.5 * az) ** 2 + 0.55)


def far_sea(d):
    """The colour the sea's last ring shows in the level direction d: oc_mesh.n64rsp's vertex colour at the horizon, by the far
    texture's mean colour. That mean is 0.52 to 0.57 from the least wind to the most; the middle is taken."""
    az = (d[0] * ACROSS[0] + d[2] * ACROSS[1]) / math.hypot(d[0], d[2])
    path = min(max(10 * (az - 0.90), 0), 1) ** 2 * 0.95
    shade = sky((d[0], 0.0, d[2])) * (1 - path) + GOLD * path
    return shade * 0.545 + DEEP * (1 - 0.545)


# ----------------------------------------------------------------------
#  a mesh
# ----------------------------------------------------------------------
def lpmm(lanes, batches, shift):
    """lanes: (x y z, nx ny nz, r g b a, s t), a multiple of 16 of them, as the mesh's integers; batches: (first lane, triangles)."""
    v = np.array(lanes, dtype=np.int64)
    assert len(v) % 16 == 0 and np.abs(v).max() < 32768
    body = b"".join(v[i:i + 8].T.astype(">i2").tobytes() for i in range(0, len(v), 8))
    table = 80 + len(body)
    idx, recs = b"", []
    at = table + 16 * len(batches)
    for first, tris in batches:
        first = min(first & ~3, len(v) - 32) if len(v) >= 32 else 0
        blocks = 2 if len(v) >= 32 else 1
        assert 0 < len(tris) <= 32 and all(first <= i < first + 16 * blocks for t in tris for i in t)
        recs.append((first, blocks, len(tris), at + len(idx)))
        for g in range(0, len(tris), 8):
            grp = list(tris[g:g + 8]) + [(first, first, first)] * (8 - len(tris[g:g + 8]))
            for k in range(3):
                idx += bytes(t[k] - first for t in grp)
    lo, hi = v[:, :3].min(0), v[:, :3].max(0)
    s = 1.0 / (1 << shift)
    out = b"LPMM" + struct.pack(">7i", 4, 7, len(batches), table, len(v), sum(len(b[1]) for b in batches), shift)
    out += struct.pack(">6f", *(lo * s), *(hi * s)) + struct.pack(">2I", 80, len(v))
    out += struct.pack(">8h", *lo, *hi, 0, 0) + body + b"".join(struct.pack(">4I", *r) for r in recs) + idx
    return out + bytes(-len(out) % 16)


class Mesh:
    """Triangles with their own vertices, light and colour worked in; put into batches in the order they come."""
    def __init__(self, shift):
        self.shift, self.lanes, self.batches, self.now, self.known = shift, [], [], [], {}

    def close(self):
        if self.now:
            self.batches.append((self.first, self.now))
        self.now, self.known = [], {}

    def add(self, *points):
        """A triangle or a quad, counter-clockwise from its front: (x y z), (r g b), (s t) each."""
        lanes = [tuple(int(round(c * (1 << self.shift))) for c in p) + (0, 32767, 0) +
                 tuple(max(0, min(255, int(round(c * 255)))) for c in col) + (255,) + tuple(int(round(c * 32)) for c in st)
                 for p, col, st in points]
        new = len({v for v in lanes if v not in self.known})
        tris = len(points) - 2
        if self.now and (len(self.now) + tris > 32 or len(self.lanes) + new - self.first > 32):
            self.close()
        if not self.now:
            while len(self.lanes) % 4:
                self.lanes.append(self.lanes[-1])
            self.first = len(self.lanes)
        for v in lanes:
            if v not in self.known:
                self.known[v] = len(self.lanes)
                self.lanes.append(v)
        i = [self.known[v] for v in lanes]
        self.now += [(i[0], i[k], i[k + 1]) for k in range(1, tris + 1)]

    def data(self):
        self.close()
        while len(self.lanes) % 16 or len(self.lanes) < 32:
            self.lanes.append(self.lanes[-1])
        return lpmm(self.lanes, self.batches, self.shift)


def quarter(ring, k, whole=False):
    """A quarter of a ring: 13 x 13 vertices, 16 lanes a row; k: 1 the right half, 2 the near half; whole: without the finer ring's hole."""
    cells, units, _ = RINGS[ring]
    x0, z0 = (0 if k & 1 else -12 * cells), (0 if k & 2 else -12 * cells)
    high = 4 * 128 if units == 160 else 4 * 32                 # four units up and down: no wave is higher
    lanes = []
    for r in range(13):
        for c in range(16):
            y = high if r == 0 else -high if r == 12 else 0
            x, z = (max(-32000, min(32000, p * units)) for p in (x0 + min(c, 12) * cells, z0 + r * cells))     # (the last ring uses 8 cells of 12)
            lanes.append((x, y, z, 0, 0, 0, 0, 0, 0, 255, 0, 0))
    batches, places = [], WIDE.get(ring, tuple(range(13)))
    for r in range(12):
        tris, rr = [], r if k & 2 else 11 - r                             # from the grid's middle outwards
        if rr >= places[-1]:
            continue
        for near, far in zip(places, places[1:]):
            if not whole and rr < HOLES[ring] and near < HOLES[ring]:
                continue
            a, b = (near, far) if k & 1 else (12 - far, 12 - near)
            a, b = r * 16 + a, r * 16 + b
            tris += [(a, a + 16, b + 16), (a, b + 16, b)]
        if tris:
            batches.append((r * 16, tris))
    return lpmm(lanes, batches, 7 if units == 160 else 5)


def heavens():
    """The sky round the eye, drawn without depth: its colours, and the place of the clouds' picture on it.

    It is only 8 units away: the 3D pipeline rounds a texture's place to 1 / 96 texel for every unit between the eye and the
    corner, and 800 units away the clouds fell to pieces of 8 texels.
    Its unit is 1 / 16: the pipeline works the mesh's unit into the matrix, whose numbers have 16 bits behind the point. With a unit
    of 1 / 2,048 so few of them were left that the horizon, which must be level, lay up to two rows aslant.
    """
    m = Mesh(4)
    n, up = 24, (-8.0, 0.0, 3.0, 8.0, 15.0, 26.0, 45.0, 90.0)

    def at(az, el):
        a, e = math.radians(az), math.radians(el)
        return np.array([math.sin(a) * math.cos(e), math.sin(e), -math.cos(a) * math.cos(e)])

    def corner(i, el):
        d = at(side + i * 360 / n, el)
        near = max(0.0, (float(d @ SUN) - 0.90) / 0.10)
        c = sky(d) * (1 - 0.55 * near ** 3) + GOLD * 0.55 * near ** 3
        return d * 8, c, (i * 16, 63 * (1 - min(el / 50, 1) ** 0.6))
    side = math.degrees(math.atan2(SUN[0], -SUN[2]))
    for j in range(len(up) - 1):
        for i in range(n):
            if j == 0:                                      # below the horizon: the sea beyond the last ring
                a, b = side + i * 360 / n, side + (i + 1) * 360 / n
                ca, cb = far_sea(at(a, 0)), far_sea(at(b, 0))
                m.add((at(a, -8) * 8, ca, (0, 63)), (at(b, -8) * 8, cb, (0, 63)), (at(b, 0) * 8, cb, (0, 63)), (at(a, 0) * 8, ca, (0, 63)))
                continue
            p = [corner(i, up[j]), corner(i + 1, up[j]), corner(i + 1, up[j + 1]), corner(i, up[j + 1])]      # its front to the eye
            m.add(*(p if j < len(up) - 2 else p[:3]))
    return m.data()


def sun():
    """The sun and the light round it, drawn over the sky."""
    m = Mesh(7)
    right = np.cross(SUN, [0, 1, 0])
    right /= np.linalg.norm(right)
    above = np.cross(right, SUN)
    white = np.array([1.0, 0.98, 0.86])

    def rim(t, r):
        return SUN * 7.9 + (right * math.cos(t) + above * math.sin(t)) * r
    for i in range(16):
        a, b = 2 * math.pi * i / 16, 2 * math.pi * (i + 1) / 16
        m.add((SUN * 7.9, white, (0, 0)), (rim(a, 0.27), white, (0, 0)), (rim(b, 0.27), white, (0, 0)))
    return m.data()


# ----------------------------------------------------------------------
#  the numbers of the RSP's commands; the program writes the camera's part of them
# ----------------------------------------------------------------------
def numbers():
    """64 bytes for the long sea's texture, 64 for the short one's, 128 for the vertices."""
    out = b""
    for foam, mirror, gain in ((0.36, (0.96, 0.01, 0.86, 0.05), 0.8), (None, (0.96, 0.01, 0.86, 0.05), 1.0)):
        k = [0, 0, 0, 0, 0, 7, 32767 if foam is None else q(foam), 8]
        k += [q(gain)] + [q(v) for v in mirror] + [q(0.95), q(0.95), q(0.999)]
        k += [0x7C00, 2, 0x1000, 0x80, 1, 8192, 0, 32767]
        out += bytes(16) + struct.pack(">24h", *k)
    k = [0, 0, 0, 0, 20, 64, 128, q(0.97), q(0.53), q(ACROSS[0]), q(ACROSS[1]), 16384, 3, 10240, 24576, q(0.62)]
    k += [q(0.45), q(0.55), q(0.90), 10, q(0.95), 255, 0, 0]
    k += [q(v) for v in HORIZON] + [q(v) for v in MIDDLE - HORIZON] + [0, 32767]
    k += [q(v * 4 / 3) for v in TOP - MIDDLE] + [q(v) for v in GOLD] + [0, 0]
    k += list(range(13)) + [12, 12, 12]
    return out + bytes(16) + struct.pack(">56h", *k)


def show(imaginary, spectrum, more, by, still):
    """oc_show.n64rsp's 128 bytes; the program writes from and to."""
    places = bytes((sea.digits(i) + 32) & 63 for i in range(64))
    k = [more] + [q(v) for v in by] + [q(v) for v in still] + [16384, 0x7C00, 2, 0x1000, 0x80, 1, 0, 0, 0]
    return struct.pack(">4I16h", 0, 0, spectrum, 16 * imaginary, *k) + places + bytes(16)


def shows():
    """The four pictures of the views: the heights, the slopes along; the long sea's waves, the short one's."""
    return (show(0, 0, 2, (0.45, 0.42, 0.30), (0.45, 0.48, 0.52)) + show(0, 0, 2, (0.45, 0.20, -0.40), (0.50, 0.45, 0.50)) +
            show(0, 1, 8, (0, 0, 0), (0, 0, 0)) + show(0, 1, 24, (0, 0, 0), (0, 0, 0)))


def main(out):
    with open(os.path.join(out, "oc_sea.bin"), "wb") as f:
        f.write(sea.sea_file() + numbers())
    meshes = [quarter(r, k) for r in range(len(RINGS)) for k in range(4)]
    meshes += [quarter(1, k, True) for k in range(4)] + [heavens(), sun()]
    for make, shift in ((scene.lighthouse, 9), (scene.boat, 11), (scene.buoy, 12)):
        m = Mesh(shift)
        make(m)
        meshes.append(m.data())
    at, head, body = 16 + 4 * len(meshes), [len(meshes)], b""
    at = (at + 15) & ~15
    for m in meshes:
        head.append(at + len(body))
        body += m
    head = struct.pack(">%dI" % len(head), *head)
    with open(os.path.join(out, "oc_mesh.bin"), "wb") as f:
        f.write(head.ljust(at, b"\0") + body)
    with open(os.path.join(out, "oc_art.bin"), "wb") as f:      # the clouds 4,096 bytes, the grid's lines 1,024, the light 1,024; the views' numbers 512
        f.write(scene.clouds() + scene.lines() + scene.glow() + shows())
    print("oc_sea.bin %d bytes, oc_mesh.bin %d bytes, %d meshes" % (os.path.getsize(os.path.join(out, "oc_sea.bin")), at + len(body), len(meshes)))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])

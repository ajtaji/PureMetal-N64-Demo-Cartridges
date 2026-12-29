#!/usr/bin/env python3
"""gh_assets.py - what the grand hall's cartridge needs besides the hall's own pack: the teapot, its reflection, the sparks.

The idea shown here - mega textures on the Nintendo 64: a picture far larger than the 4 KB texture memory, kept
as mipmap levels cut into pieces that fit it and loaded as the view needs them - was demonstrated on real
hardware by James Lambert in "megatextures", his entry for the 2023 N64brew game jam (video: "How I implemented
MegaTextures on real Nintendo 64 hardware"). This program is an independent implementation in PureMetal, made
from the public description of the idea. It contains none of his code, tools or art.

The teapot is Martin Newell's classic Utah Teapot: a body and lid turned from his Bezier profile, a handle and a spout.
Its generator is the one of the demo SphereUV; the sparks' pictures are those of the demo TexParticles.

    python -I gh_assets.py <mega.mtx> <output folder>        Python alone, a second or two

  gh_teapot.bin   nv, nt (32 bits), then nv x (x y z in 256ths, the normal in 32767ths), then nt x three numbers of 16
                  bits, filled up to 8 bytes. All big-endian
  gh_env.bin      64 x 32 texels RGBA 5-5-5-1, the hall as a mirror ball at its middle shows it - see environment()
  gh_sparks.bin   64 x 32 texels IA 8-8, eight sprites of 16 x 16
"""
import array
import math
import os
import struct
import sys


# ----------------------------------------------------------------------
#  THE TEAPOT (SphereUV's generator)
# ----------------------------------------------------------------------
def normalize(v):
    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if n < 1e-8:
        return (0.0, 1.0, 0.0)
    return (v[0] / n, v[1] / n, v[2] / n)


def cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def eval_cubic_bezier(p0, p1, p2, p3, t):
    m = 1.0 - t
    m2, t2 = m * m, t * t
    pos = tuple(m2 * m * p0[k] + 3 * m2 * t * p1[k] + 3 * m * t2 * p2[k] + t2 * t * p3[k] for k in range(len(p0)))
    tan = tuple(3 * m2 * (p1[k] - p0[k]) + 6 * m * t * (p2[k] - p1[k]) + 3 * t2 * (p3[k] - p2[k]) for k in range(len(p0)))
    return pos, tan


class MeshBuilder:
    """Collects smooth vertices (pos, normal) and CCW outward triangles with span < 28."""

    def __init__(self):
        self.verts = []
        self.tris = []
        self.apart = (0, 0)                   # the first vertex and triangle of the part that is a mesh of its own: the spout

    def add_grid(self, rows, cols, eval_fn, flip_winding=False, wrap_cols=False):
        """Add a (rows x cols) surface grid strip-by-strip.
        When wrap_cols=True (seam-free spherical UV!), column cols-1 wraps cleanly back to
        column 0 with ZERO duplicate seam vertices and exact 4-lane alignment for lpm_mesh!
        """
        # Pad base vertex index to a multiple of 4 so 4-aligned 32-lane RSP batch windows pack 100% full!
        while len(self.verts) & 3:
            self.verts.append(((0.0, 0.0, 0.0), (0.0, 1.0, 0.0)))
        base = len(self.verts)
        for r in range(rows):
            for c in range(cols):
                pos, nrm = eval_fn(r, c)
                self.verts.append((pos, normalize(nrm)))
        c_end = cols if wrap_cols else (cols - 1)
        for r in range(rows - 1):
            for c in range(c_end):
                c_next = (c + 1) % cols if wrap_cols else (c + 1)
                i0 = base + r * cols + c
                i1 = base + r * cols + c_next
                i2 = base + (r + 1) * cols + c_next
                i3 = base + (r + 1) * cols + c
                p0, p1, p2, p3 = self.verts[i0][0], self.verts[i1][0], self.verts[i2][0], self.verts[i3][0]
                if not flip_winding:
                    self._add_tri_checked(i0, i1, i2, p0, p1, p2)
                    self._add_tri_checked(i0, i2, i3, p0, p2, p3)
                else:
                    self._add_tri_checked(i0, i2, i1, p0, p2, p1)
                    self._add_tri_checked(i0, i3, i2, p0, p3, p2)

    def _add_tri_checked(self, a, b, c, pa, pb, pc):
        cr = cross(sub(pb, pa), sub(pc, pa))
        if dot(cr, cr) < 1e-10:
            return
        win_lo = min(a, b, c) & ~3
        win_span = max(a, b, c) - win_lo
        assert win_span < 32, f"triangle window span {win_span} >= 32 (a={a},b={b},c={c})!"
        self.tris.append((a, b, c))

    def add_revolve(self, profile_pts, n_slices=16):
        """Revolve a 2D (radius, y, nr, ny) profile around Y axis (CCW outward, seam-free!).
        Zero duplicate seam column -> 2 * 16 = 32 lanes = 100% peak RSP 32-tri batch packing!
        """
        rows = len(profile_pts)
        cols = n_slices

        def eval_fn(r, c):
            rad, y, nr, ny = profile_pts[r]
            th = c * (2.0 * math.pi / n_slices)
            ct, st = math.cos(th), math.sin(th)
            pos = (rad * ct, y, -rad * st)
            nrm = (nr * ct, ny, -nr * st)
            return pos, nrm

        self.add_grid(rows, cols, eval_fn, flip_winding=False, wrap_cols=True)

    def add_tube_along_curve(self, spine_pts, n_ring=8, closed_spine=False):
        """Sweep an elliptical/circular tube along spine_pts (seam-free ring wrap!)."""
        n_sp = len(spine_pts)
        cols = n_ring
        # Parallel-transport frame along spine for twist-free smooth normals
        frames = []
        prev_n = None
        for i, (p, t, rx, rz, up) in enumerate(spine_pts):
            t = normalize(t)
            if prev_n is None:
                b = cross(t, up)
                if dot(b, b) < 1e-6:
                    b = cross(t, (0.0, 0.0, 1.0))
                b = normalize(b)
                n = normalize(cross(b, t))
            else:
                d_nt = dot(prev_n, t)
                n = normalize((prev_n[0] - d_nt * t[0], prev_n[1] - d_nt * t[1], prev_n[2] - d_nt * t[2]))
                b = normalize(cross(t, n))
            prev_n = n
            frames.append((p, n, b, rx, rz))

        if closed_spine:
            n0 = frames[0][1]
            n_end = frames[-1][1]
            b_end = frames[-1][2]
            twist = math.atan2(dot(n0, b_end), dot(n0, n_end))
            fixed = []
            for i, (p, n, b, rx, rz) in enumerate(frames):
                ang = twist * (i / float(n_sp - 1))
                ca, sa = math.cos(ang), math.sin(ang)
                nn = (n[0] * ca + b[0] * sa, n[1] * ca + b[1] * sa, n[2] * ca + b[2] * sa)
                bb = (-n[0] * sa + b[0] * ca, -n[1] * sa + b[1] * ca, -n[2] * sa + b[2] * ca)
                fixed.append((p, nn, bb, rx, rz))
            frames = fixed

        def eval_fn(r, c):
            p, n, b, rx, rz = frames[r]
            th = c * (2.0 * math.pi / n_ring)
            ct, st = math.cos(th), math.sin(th)
            pos = (
                p[0] + rx * ct * n[0] + rz * st * b[0],
                p[1] + rx * ct * n[1] + rz * st * b[1],
                p[2] + rx * ct * n[2] + rz * st * b[2],
            )
            irx = 1.0 / max(1e-4, rx)
            irz = 1.0 / max(1e-4, rz)
            nrm = (
                ct * irx * n[0] + st * irz * b[0],
                ct * irx * n[1] + st * irz * b[1],
                ct * irx * n[2] + st * irz * b[2],
            )
            return pos, nrm

        p00, n00 = eval_fn(0, 0)
        p01, _ = eval_fn(0, 1)
        p10, _ = eval_fn(1, 0)
        face_n = cross(sub(p01, p00), sub(p10, p00))
        flip = dot(face_n, n00) < 0.0
        self.add_grid(n_sp, cols, eval_fn, flip_winding=flip, wrap_cols=True)

    def verify_and_save(self, path, scale=1.0):
        # Verify outward normal consistency on every triangle
        flipped = 0
        fixed_tris = []
        for a, b, c in self.tris:
            pa, pb, pc = self.verts[a][0], self.verts[b][0], self.verts[c][0]
            na, nb, nc = self.verts[a][1], self.verts[b][1], self.verts[c][1]
            fn = cross(sub(pb, pa), sub(pc, pa))
            avg_n = (na[0] + nb[0] + nc[0], na[1] + nb[1] + nc[1], na[2] + nb[2] + nc[2])
            if dot(fn, avg_n) < 0.0:
                fixed_tris.append((a, c, b))
                flipped += 1
            else:
                fixed_tris.append((a, b, c))
        self.tris = fixed_tris
        nv, nt = len(self.verts), len(self.tris)
        assert nv <= 2000, f"{path}: nv={nv} exceeds lpm_t3d 2048 limit!"

        # Write compact big-endian binary:
        #   [0..15]  nv, nt, the spout's first vertex, its first triangle (u32)
        #   [16..]   nv * (x, y, z in s7.8, nx, ny, nz in Q15) = 12 B/vert
        #   [...]    nt * (a, b, c u16) = 6 B/tri
        out = bytearray()
        out += struct.pack(">4I", nv, nt, *self.apart)
        for (px, py, pz), (nx, ny, nz) in self.verts:
            ix = max(-32767, min(32767, int(round(px * scale * 256.0))))
            iy = max(-32767, min(32767, int(round(py * scale * 256.0))))
            iz = max(-32767, min(32767, int(round(pz * scale * 256.0))))
            inx = max(-32767, min(32767, int(round(nx * 32767.0))))
            iny = max(-32767, min(32767, int(round(ny * 32767.0))))
            inz = max(-32767, min(32767, int(round(nz * 32767.0))))
            out += struct.pack(">6h", ix, iy, iz, inx, iny, inz)
        for a, b, c in self.tris:
            out += struct.pack(">3H", a, b, c)
        # Pad to 8-byte boundary for PI DMA!
        while len(out) & 7:
            out.append(0)
        with open(path, "wb") as f:
            f.write(out)
        print(f"generated {os.path.basename(path)}: {nv} verts, {nt} tris, {len(out)} B (auto-fixed {flipped} tris)")


def build_utah_teapot(lod=0):
    """Classic Martin Newell Utah Teapot: exact Bezier body + domed lid + finial knob
    + graceful sweeping C-handle + iconic S-curved tapered spout!
    lod=0: full hero detail (~1,528 tris); lod=1: sleek reflection LOD (~700 tris)."""
    mb = MeshBuilder()

    if lod == 0:
        b_st = (3, 6, 6, 3, 2, 5, 4, 4)
        n_sl, h_st, h_rg, s_st, s_rg = 16, 6, 8, 6, 10
    else:
        b_st = (2, 4, 4, 2, 1, 3, 2, 2)
        n_sl, h_st, h_rg, s_st, s_rg = 10, 4, 6, 4, 6

    # 1. Teapot Body + Bottom + Lid + Knob (Newell's exact cubic Bezier revolution profile!)
    body_segs = [
        ((0.001, -0.78), (0.35, -0.78), (0.65, -0.78), (0.78, -0.76), b_st[0]),
        ((0.78, -0.76), (0.98, -0.72), (1.16, -0.46), (1.18, -0.14), b_st[1]),
        ((1.18, -0.14), (1.20,  0.18), (0.94,  0.46), (0.74,  0.64), b_st[2]),
        ((0.74,  0.64), (0.82,  0.70), (0.84,  0.76), (0.78,  0.79), b_st[3]),
        ((0.78,  0.79), (0.70,  0.79), (0.68,  0.76), (0.66,  0.76), b_st[4]),
        ((0.66,  0.76), (0.58,  0.88), (0.30,  0.93), (0.14,  0.96), b_st[5]),
        ((0.14,  0.96), (0.08,  1.00), (0.24,  1.08), (0.22,  1.16), b_st[6]),
        ((0.22,  1.16), (0.20,  1.25), (0.09,  1.28), (0.001, 1.28), b_st[7]),
    ]
    prof = []
    for si, (p0, p1, p2, p3, steps) in enumerate(body_segs):
        start_k = 0 if si == 0 else 1
        for k in range(start_k, steps + 1):
            t = k / float(steps)
            (rad, y), (dr, dy) = eval_cubic_bezier(p0, p1, p2, p3, t)
            nr, ny = dy, -dr
            if rad < 0.01:
                nr, ny = (0.0, -1.0) if y < 0 else (0.0, 1.0)
            nl = math.hypot(nr, ny)
            if nl > 1e-6:
                nr, ny = nr / nl, ny / nl
            prof.append((rad, y, nr, ny))
    mb.add_revolve(prof, n_slices=n_sl)

    # 2. Classic Sweeping C-Handle on the -X side (2 cubic Bezier arcs)
    handle_segs = [
        ((-0.72,  0.54, 0.0), (-1.45,  0.64, 0.0), (-1.88,  0.34, 0.0), (-1.78, -0.02, 0.0), h_st),
        ((-1.78, -0.02, 0.0), (-1.68, -0.38, 0.0), (-1.38, -0.58, 0.0), (-0.86, -0.52, 0.0), h_st),
    ]
    h_spine = []
    for si, (p0, p1, p2, p3, steps) in enumerate(handle_segs):
        for k in range(0 if si == 0 else 1, steps + 1):
            t = k / float(steps)
            pos, tan = eval_cubic_bezier(p0, p1, p2, p3, t)
            u = (si + t) * 0.5
            rx = 0.095 + 0.03 * math.sin(u * math.pi)
            rz = 0.145 + 0.025 * math.sin(u * math.pi)
            h_spine.append((pos, tan, rx, rz, (0.0, 0.0, 1.0)))
    mb.add_tube_along_curve(h_spine, n_ring=h_rg, closed_spine=False)

    while len(mb.verts) & 7:                  # the spout starts a group of eight of its own
        mb.verts.append(((0.0, 0.0, 0.0), (0.0, 1.0, 0.0)))
    mb.apart = (len(mb.verts), len(mb.tris))

    # 3. Iconic S-Curved Tapered Spout on the +X side (2 cubic Bezier arcs + flared tip!)
    spout_segs = [
        ((0.88, -0.34, 0.0), (1.42, -0.30, 0.0), (1.58,  0.04, 0.0), (1.66,  0.34, 0.0), s_st),
        ((1.66,  0.34, 0.0), (1.74,  0.62, 0.0), (1.84,  0.76, 0.0), (2.06,  0.78, 0.0), s_st),
    ]
    s_spine = []
    for si, (p0, p1, p2, p3, steps) in enumerate(spout_segs):
        for k in range(0 if si == 0 else 1, steps + 1):
            t = k / float(steps)
            pos, tan = eval_cubic_bezier(p0, p1, p2, p3, t)
            u = (si + t) * 0.5
            rad = 0.34 * ((1.0 - u) ** 1.25) + 0.125 + (0.022 if u > 0.88 else 0.0)
            s_spine.append((pos, tan, rad, rad * 0.92, (0.0, 0.0, 1.0)))
    tip_p, tip_t, tip_rx, tip_rz, _ = s_spine[-1]
    s_spine.append((tip_p, tip_t, tip_rx * 0.65, tip_rz * 0.65, (0.0, 0.0, 1.0)))
    s_spine.append(((tip_p[0] - 0.10, tip_p[1] - 0.04, 0.0), tip_t, 0.01, 0.01, (0.0, 0.0, 1.0)))
    mb.add_tube_along_curve(s_spine, n_ring=s_rg, closed_spine=False)

    return mb


# ----------------------------------------------------------------------
#  THE REFLECTION
# ----------------------------------------------------------------------
# SphereUV's map: 64 x 32 texels, the ball seen from +Z. The texel (x, y) stands for the normal
#     nx = (x - 31.5) / (64 x 0.47)    ny = -(y - 15.5) / (32 x 0.47)    nz = what is left to 1
# and beyond the ball's rim for the rim's. The ray that comes back along +Z from there is
#     R = (2 nz nx, 2 nz ny, 2 nz nz - 1)
# Here R goes out from the teapot's middle until it meets a surface of the hall, and the texel is the picture's colour there,
# out of the pack: 64 rays a texel, the level that has 4 texels a unit (one ray never sees finer than that).
# The surfaces stand as the program's Hall() puts them.
W, H = 64, 32
ACROSS = 8                                    # rays across and down a texel
EYE = (32.0, 2.0, 32.0)                       # the teapot's middle
PLACES = [                                    # the corner of tile (0, 0), one unit along U, one along V
    ((0, 0, 0), (1, 0, 0), (0, 0, 1)),        # the floor
    ((0, 16, 64), (1, 0, 0), (0, 0, -1)),     # the ceiling
    ((0, 16, 0), (1, 0, 0), (0, -1, 0)),      # north, z = 0
    ((64, 16, 0), (0, 0, 1), (0, -1, 0)),     # east, x = 64
    ((64, 16, 64), (-1, 0, 0), (0, -1, 0)),   # south, z = 64
    ((0, 16, 64), (0, 0, -1), (0, -1, 0)),    # west, x = 0
]
DAIS_TOP, DAIS_WIDE, DAIS_COLOUR = 0.5, 2.3, (150, 142, 128)
GAIN = 1.15                                   # chrome is darker than what it shows, and the program's lights multiply it again


class Surface:
    """One level of one surface of the pack, a texel at a time."""

    def __init__(self, f, k):
        f.seek(32 + k * 64)
        rec = struct.unpack(">12I", f.read(48))
        w, h, levels, self.unit = rec[:4]
        lv = min(levels - 1, 3 if self.unit == 1 else 2)
        self.w, self.h, self.tile = w >> lv, h >> lv, self.unit << lv      # tiles across, down; units a tile
        f.seek(rec[4 + lv])
        self.px = array.array("H")
        self.px.frombytes(f.read(self.w * self.h * 2048))
        if sys.byteorder == "little":
            self.px.byteswap()

    def at(self, u, v):
        i = min(self.w - 1, max(0, int(u / self.tile)))
        j = min(self.h - 1, max(0, int(v / self.tile)))
        s = min(31, max(0, int((u / self.tile - i) * 31.0 + 0.5)))         # neighbours share their edge texels: 31 steps
        t = min(31, max(0, int((v / self.tile - j) * 31.0 + 0.5)))
        c = self.px[(j * self.w + i) * 1024 + t * 32 + s]
        return ((c >> 11) * 255 // 31, ((c >> 6) & 31) * 255 // 31, ((c >> 1) & 31) * 255 // 31)


def seen(surfaces, r):
    """The hall's colour along the ray r from EYE."""
    if r[1] < -1e-6:                                                       # the dais the teapot stands on
        t = (DAIS_TOP - EYE[1]) / r[1]
        if math.hypot(t * r[0], t * r[2]) < DAIS_WIDE:
            return DAIS_COLOUR
    best, hit = 1e9, None
    for s, (o, u, v) in zip(surfaces, PLACES):
        n = cross(u, v)
        d = dot(n, r)
        if abs(d) < 1e-9:
            continue
        t = dot(n, sub(o, EYE)) / d
        if 1e-6 < t < best:
            best, hit = t, (s, o, u, v)
    s, o, u, v = hit
    p = sub(tuple(EYE[k] + best * r[k] for k in range(3)), o)
    return s.at(dot(p, u), dot(p, v))


def environment(pack, path):
    with open(pack, "rb") as f:
        head = struct.unpack(">4sIIIIIII", f.read(32))
        if head[0] != b"PMMT" or head[4] != len(PLACES):
            raise SystemExit("gh_assets: %s is not the hall's pack" % pack)
        surfaces = [Surface(f, k) for k in range(len(PLACES))]
    out = bytearray()
    for y in range(H):
        for x in range(W):
            acc = [0, 0, 0]
            for k in range(ACROSS * ACROSS):
                sx = x + ((k % ACROSS) + 0.5) / ACROSS - 0.5
                sy = y + ((k // ACROSS) + 0.5) / ACROSS - 0.5
                nx = (sx - (W - 1) / 2.0) / (W * 0.47)
                ny = -(sy - (H - 1) / 2.0) / (H * 0.47)
                q = math.hypot(nx, ny)
                if q > 0.999:
                    nx, ny = nx * 0.999 / q, ny * 0.999 / q
                nz = math.sqrt(1.0 - nx * nx - ny * ny)
                c = seen(surfaces, (2 * nz * nx, 2 * nz * ny, 2 * nz * nz - 1))
                for i in range(3):
                    acc[i] += c[i]
            r, g, b = (min(255, int(a * GAIN / (ACROSS * ACROSS))) for a in acc)
            out += struct.pack(">H", ((r >> 3) << 11) | ((g >> 3) << 6) | ((b >> 3) << 1) | 1)
    with open(path, "wb") as f:
        f.write(out)


# ----------------------------------------------------------------------
#  THE SPARKS' PICTURES
# ----------------------------------------------------------------------
# TexParticles' sheet: 0 - 3 four steps of a flame, 4 a star with four points, 5 a puff, 6 a glowing ball, 7 a ring. Each
# fills the inner 14 x 14 texels of its 16 x 16; the border is clear, so the filter never shows a neighbour's texel.
def clip(v):
    return 0.0 if v < 0.0 else 1.0 if v > 1.0 else v


def sprite(k, x, y):
    """Brightness and alpha, 0 - 1, of texel (x, y) of sprite k."""
    nx, ny = (x - 7.5) / 6.4, (y - 7.5) / 6.4
    r, ang = math.hypot(nx, ny), math.atan2(ny, nx)
    e = math.exp
    if k < 4:
        phase = k * math.pi * 0.5
        wobble = 0.20 * math.sin(ny * 3.8 + phase) + 0.12 * math.cos(ang * 3.0 - phase)
        fr = math.hypot((nx - wobble * (0.6 - ny * 0.5)) * (1.02 + 0.42 * clip(-ny)), (ny - 0.08) * 0.94)
        rough = 0.85 + 0.25 * math.sin(nx * 5.0 + phase) * math.cos(ny * 4.0 - phase)
        return clip(0.58 + 0.52 * clip(1.0 - fr * 1.12) + 0.15 * rough), clip((1.0 - fr) * 1.38 * rough) ** 1.30
    if k == 4:
        star = e(-abs(nx) * 7.2) * e(-abs(ny) * 1.9) + e(-abs(ny) * 7.2) * e(-abs(nx) * 1.9)
        diag = 0.48 * e(-abs(nx - ny) * 6.2) * e(-r * 2.2) + 0.48 * e(-abs(nx + ny) * 6.2) * e(-r * 2.2)
        halo = clip(1.0 - r) ** 1.85
        return clip(0.72 + 0.38 * (star + halo)), clip(star * 0.98 + diag + halo * 0.88)
    if k == 5:
        puffs = (clip(1.0 - math.hypot(nx + 0.18, ny + 0.12) * 1.08) + clip(1.0 - math.hypot(nx - 0.22, ny - 0.08) * 1.15)
                 + clip(1.0 - math.hypot(nx - 0.04, ny + 0.22) * 1.20))
        return clip(0.62 + 0.44 * clip(1.0 - r * 0.85)), clip(puffs * 0.68 * (0.82 + 0.20 * math.sin(ang * 2.0 + r * 4.5))) ** 1.15
    if k == 6:
        return clip(0.54 + 0.62 * e(-r * r * 3.5)), clip(1.0 - r) ** 1.65
    ring, core = e(-((r - 0.68) * 6.2) ** 2), e(-(r * 4.0) ** 2) * 0.78
    return clip(0.76 + 0.34 * (ring + core)), clip(ring + core)


def sparks(path):
    out = bytearray(64 * 32 * 2)
    for k in range(8):
        for y in range(16):
            for x in range(16):
                i, a = sprite(k, x, y)
                if not (1 <= x <= 14 and 1 <= y <= 14):
                    a = 0.0
                at = (((k >> 2) * 16 + y) * 64 + (k & 3) * 16 + x) * 2
                out[at], out[at + 1] = int(i * 255), int(a * 255)
    with open(path, "wb") as f:
        f.write(out)


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: python -I gh_assets.py <mega.mtx> <output folder>")
    pack, folder = sys.argv[1:]
    os.makedirs(folder, exist_ok=True)
    build_utah_teapot().verify_and_save(os.path.join(folder, "gh_teapot.bin"))
    environment(pack, os.path.join(folder, "gh_env.bin"))
    sparks(os.path.join(folder, "gh_sparks.bin"))


if __name__ == "__main__":
    main()

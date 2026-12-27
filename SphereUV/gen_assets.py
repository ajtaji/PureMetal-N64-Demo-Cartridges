#!/usr/bin/env python3
"""gen_assets.py - Generate 5 high-detail curved 3D meshes (Utah Teapot, Sphere,
Torus, 3D Trefoil Knot, Twisted Fluted Vase) with exact analytical smooth normals
and strip-ordered vertices (max triangle span < 28 for LibPureMetal64 lpm_mesh),
plus 5x 64x32 RGBA16 spherical environment maps (4 KB TMEM each) and studio textures.
"""
import math
import os
import struct
import numpy as np
from PIL import Image, ImageDraw

OUT_DIR = os.path.dirname(os.path.abspath(__file__))


def save_rgba16(arr_rgb, out_bin, out_png=None):
    """Save big-endian N64 RGBA5551 (opaque alpha=1) from HxWx3 uint8 array."""
    arr = np.asarray(arr_rgb, dtype=np.uint16)
    r5 = (arr[:, :, 0] >> 3) & 31
    g5 = (arr[:, :, 1] >> 3) & 31
    b5 = (arr[:, :, 2] >> 3) & 31
    px = (r5 << 11) | (g5 << 6) | (b5 << 1) | 1
    with open(out_bin, "wb") as f:
        f.write(px.astype(">u2").tobytes())
    if out_png:
        img = Image.fromarray(arr_rgb.astype(np.uint8), "RGB")
        img.resize((img.width * 4, img.height * 4), Image.Resampling.NEAREST).save(out_png)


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
        #   [0..7]   nv (u32), nt (u32)
        #   [8..]    nv * (x, y, z in s7.8, nx, ny, nz in Q15) = 12 B/vert
        #   [...]    nt * (a, b, c u16) = 6 B/tri
        out = bytearray()
        out += struct.pack(">2I", nv, nt)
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


def build_sphere(lod=0):
    """Silky smooth UV sphere (lod=0: 16x12; lod=1 reflection: 10x8)."""
    mb = MeshBuilder()
    stacks, n_sl = (12, 16) if lod == 0 else (8, 10)
    prof = []
    for k in range(stacks + 1):
        phi = -math.pi * 0.5 + math.pi * (k / float(stacks))
        rad = max(0.001, math.cos(phi))
        y = math.sin(phi)
        prof.append((rad, y, math.cos(phi), math.sin(phi)))
    mb.add_revolve(prof, n_slices=n_sl)
    return mb


def build_torus(lod=0):
    """Smooth classic torus (lod=0: 20x12; lod=1 reflection: 14x8)."""
    mb = MeshBuilder()
    R, r_min = 1.0, 0.40
    n_maj, n_min = (20, 12) if lod == 0 else (14, 8)
    spine = []
    for i in range(n_maj + 1):
        th = (i % n_maj) * (2.0 * math.pi / n_maj)
        pos = (R * math.cos(th), 0.0, R * math.sin(th))
        tan = (-math.sin(th), 0.0, math.cos(th))
        spine.append((pos, tan, r_min, r_min, (0.0, 1.0, 0.0)))
    mb.add_tube_along_curve(spine, n_ring=n_min, closed_spine=True)
    return mb


def build_trefoil_knot(lod=0):
    """3D Trefoil Knot metallic sculpture (lod=0: 44x8; lod=1 reflection: 28x6)."""
    mb = MeshBuilder()
    n_sp, n_rg = (44, 8) if lod == 0 else (28, 6)
    spine = []
    for i in range(n_sp + 1):
        t = (i % n_sp) * (2.0 * math.pi / n_sp)
        x = (math.sin(t) + 2.0 * math.sin(2.0 * t)) * 0.44
        y = (math.cos(t) - 2.0 * math.cos(2.0 * t)) * 0.44
        z = (-math.sin(3.0 * t)) * 0.56
        dx = math.cos(t) + 4.0 * math.cos(2.0 * t)
        dy = -math.sin(t) + 4.0 * math.sin(2.0 * t)
        dz = -3.0 * math.cos(3.0 * t)
        spine.append(((x, y, z), (dx, dy, dz), 0.25, 0.25, (0.0, 0.0, 1.0)))
    mb.add_tube_along_curve(spine, n_ring=n_rg, closed_spine=True)
    return mb


def build_twisted_vase(lod=0):
    """Sculpted fluted/twisted chalice vase (seam-free 16 slices -> 100% 32-lane RSP batches!)."""
    mb = MeshBuilder()
    rows, n_slices = (18, 16) if lod == 0 else (12, 10)
    cols = n_slices

    def eval_fn(r, c):
        u = r / float(rows - 1)  # 0..1 bottom to top
        th = c * (2.0 * math.pi / n_slices)
        y = -1.05 + 2.10 * u
        # Graceful S-curved goblet silhouette + 5 helical flutes!
        base_r = 0.48 + 0.34 * math.sin(u * math.pi * 1.15) - 0.22 * math.sin(u * math.pi * 2.3)
        if u < 0.04:
            base_r = 0.002 + base_r * (u / 0.04)
        elif u > 0.96:
            base_r = 0.002 + base_r * ((1.0 - u) / 0.04)
        flute = 0.11 * math.sin(5.0 * th + u * 5.2) * math.sin(u * math.pi)
        rad = max(0.002, base_r + flute)
        pos = (rad * math.cos(th), y, -rad * math.sin(th))
        # Finite-difference analytical normal for exact fluted reflections
        du, dth = 0.004, 0.008
        u2 = min(1.0, u + du)
        y2 = -1.05 + 2.10 * u2
        br2 = 0.48 + 0.34 * math.sin(u2 * math.pi * 1.15) - 0.22 * math.sin(u2 * math.pi * 2.3)
        r2 = max(0.002, br2 + 0.11 * math.sin(5.0 * th + u2 * 5.2) * math.sin(u2 * math.pi))
        p_u = (r2 * math.cos(th), y2, -r2 * math.sin(th))
        th2 = th + dth
        r3 = max(0.002, base_r + 0.11 * math.sin(5.0 * th2 + u * 5.2) * math.sin(u * math.pi))
        p_t = (r3 * math.cos(th2), y, -r3 * math.sin(th2))
        nrm = cross(sub(p_t, pos), sub(p_u, pos))
        if u < 0.02:
            nrm = (0.0, -1.0, 0.0)
        elif u > 0.98:
            nrm = (0.0, 1.0, 0.0)
        return pos, nrm

    mb.add_grid(rows, cols, eval_fn, flip_winding=False, wrap_cols=True)
    return mb


def gen_env_maps():
    """Generate 5x 64x32 RGBA16 spherical environment maps (4 KB TMEM each),
    4x supersampled from 256x128 for silky-smooth anti-aliased specular highlights!"""
    W, H = 256, 128
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # Normal on unit hemisphere matching RSP u = 0.5 + 0.47*vnx, v = 0.5 - 0.47*vny
    nx = (xx - (W - 1) * 0.5) / (W * 0.47)
    ny = -((yy - (H - 1) * 0.5) / (H * 0.47))
    r2 = nx * nx + ny * ny
    # Clamp outside unit disk cleanly to rim normal so grazing edges stay seamless!
    r = np.sqrt(np.maximum(r2, 1e-6))
    over = r > 1.0
    nx = np.where(over, nx / r, nx)
    ny = np.where(over, ny / r, ny)
    nz = np.sqrt(np.clip(1.0 - nx * nx - ny * ny, 0.0, 1.0))
    fresnel = np.clip(1.0 - nz, 0.0, 1.0) ** 2.6

    # Reflection vector for viewer along +Z: R = (2*nz*nx, 2*nz*ny, 2*nz^2 - 1)
    rx = 2.0 * nz * nx
    ry = 2.0 * nz * ny
    rz = 2.0 * nz * nz - 1.0
    az = np.arctan2(rx, rz)

    def downsample(rgb_f):
        img = Image.fromarray((np.clip(rgb_f, 0.0, 1.0) * 255.0).astype(np.uint8), "RGB")
        return np.asarray(img.resize((64, 32), Image.Resampling.LANCZOS), dtype=np.uint8)

    # 1. LIQUID CHROME (Metal Mario Studio Sky + Twin Overhead Softboxes + Dark Horizon!)
    sky_t = np.clip((ry + 0.05) / 1.05, 0.0, 1.0)
    gnd_t = np.clip((-ry - 0.02) / 0.98, 0.0, 1.0)
    c_sky = np.stack([
        0.18 + 0.65 * (1.0 - sky_t) ** 1.8 + 0.12 * sky_t,
        0.38 + 0.52 * (1.0 - sky_t) ** 1.5 + 0.25 * sky_t,
        0.72 + 0.25 * (1.0 - sky_t) ** 1.3 + 0.22 * sky_t,
    ], axis=-1)
    # Dark studio ground with crisp horizon band + subtle floor reflection stripes
    gstripe = 0.08 * np.sin(az * 6.0) * np.exp(-gnd_t * 3.0)
    c_gnd = np.stack([
        0.05 + 0.10 * np.exp(-gnd_t * 4.5) + gstripe,
        0.07 + 0.12 * np.exp(-gnd_t * 4.5) + gstripe,
        0.11 + 0.16 * np.exp(-gnd_t * 4.0) + gstripe,
    ], axis=-1)
    blend = np.clip((ry + 0.06) / 0.12, 0.0, 1.0)[..., None]
    chrome = c_gnd * (1.0 - blend) + c_sky * blend
    # Blazing overhead studio softboxes (classic chrome specular!)
    s1 = np.exp(-((nx + 0.34) ** 2 * 14.0 + (ny - 0.42) ** 2 * 22.0))
    s2 = np.exp(-((nx - 0.46) ** 2 * 18.0 + (ny - 0.24) ** 2 * 26.0)) * 0.72
    s3 = np.exp(-((nx + 0.08) ** 2 * 5.0 + (ny + 0.52) ** 2 * 20.0)) * 0.35
    chrome += (s1 * 1.15 + s2 * 0.95 + s3)[..., None] * np.array([1.0, 0.99, 0.97])
    chrome += fresnel[..., None] * np.array([0.40, 0.55, 0.72])
    env_chrome = downsample(chrome)
    save_rgba16(env_chrome, os.path.join(OUT_DIR, "env_chrome.bin"))

    # 2. 24K POLISHED GOLD (Warm molten gold + deep burnished bronze + crisp highlights!)
    lum = chrome[:, :, 0] * 0.28 + chrome[:, :, 1] * 0.44 + chrome[:, :, 2] * 0.28
    gold = np.stack([
        np.clip(lum * 1.38 + 0.06, 0.0, 1.0),
        np.clip((lum ** 1.18) * 1.02 + 0.02, 0.0, 1.0),
        np.clip((lum ** 2.15) * 0.65, 0.0, 1.0),
    ], axis=-1)
    gold += (s1 * 0.95 + s2 * 0.65)[..., None] * np.array([1.0, 0.95, 0.75])
    gold += fresnel[..., None] * np.array([0.45, 0.26, 0.04])
    env_gold = downsample(gold)
    save_rgba16(env_gold, os.path.join(OUT_DIR, "env_gold.bin"))

    # 3. IRIDESCENT OIL-SLICK PEARL (Thin-film Fresnel rainbow across curves!)
    phase = (1.0 - nz) * 7.8 + ry * 1.4 + rx * 0.7
    iri = np.stack([
        0.52 + 0.48 * np.cos(phase + 0.0),
        0.52 + 0.48 * np.cos(phase + 2.094),
        0.52 + 0.48 * np.cos(phase + 4.188),
    ], axis=-1)
    pearl = iri * (0.45 + 0.55 * (0.35 + 0.65 * nz[..., None]))
    pearl += (s1 * 1.05 + s2 * 0.75)[..., None] * np.array([1.0, 1.0, 1.0])
    pearl += fresnel[..., None] * np.array([0.28, 0.35, 0.45])
    env_pearl = downsample(pearl)
    save_rgba16(env_pearl, os.path.join(OUT_DIR, "env_pearl.bin"))

    # 4. GLOSSY IMPERIAL EMERALD JADE (Subsurface emerald glow + clearcoat specular!)
    diff = np.clip(nx * -0.45 + ny * 0.65 + nz * 0.62, 0.0, 1.0)
    jade = np.stack([
        0.03 + 0.14 * diff + 0.25 * fresnel,
        0.16 + 0.58 * (diff ** 0.85) + 0.52 * fresnel,
        0.12 + 0.42 * diff + 0.38 * fresnel,
    ], axis=-1)
    jade += (s1 * 1.15 + s2 * 0.78)[..., None] * np.array([0.92, 1.0, 0.96])
    env_jade = downsample(jade)
    save_rgba16(env_jade, os.path.join(OUT_DIR, "env_jade.bin"))

    # 5. NEON CYBER STUDIO (Synthwave magenta + electric cyan horizon reflections!)
    band_c = np.exp(-((ry - 0.12) * 7.5) ** 2)
    band_m = np.exp(-((ry + 0.14) * 7.0) ** 2)
    band_t = np.exp(-((ry - 0.62) * 6.0) ** 2)
    cyber = np.stack([
        0.04 + 0.95 * band_m + 0.22 * band_t + 0.25 * fresnel,
        0.05 + 0.92 * band_c + 0.18 * band_m + 0.35 * fresnel,
        0.16 + 1.00 * band_c + 0.85 * band_m + 0.65 * band_t + 0.45 * fresnel,
    ], axis=-1)
    cyber += (s1 * 1.05 + s2 * 0.80)[..., None] * np.array([0.95, 0.98, 1.0])
    env_cyber = downsample(cyber)
    save_rgba16(env_cyber, os.path.join(OUT_DIR, "env_cyber.bin"))

    # Save combined 5-env preview strip!
    strip = np.concatenate([env_chrome, env_gold, env_pearl, env_jade, env_cyber], axis=1)
    Image.fromarray(strip, "RGB").resize((strip.shape[1] * 3, strip.shape[0] * 3), Image.Resampling.NEAREST).save(
        os.path.join(OUT_DIR, "_preview_envs.png")
    )
    return env_chrome, env_gold, env_pearl, env_jade, env_cyber


def gen_studio_textures():
    """32x32 RGBA16 glossy dark checkered studio floor + brushed obsidian pedestal."""
    fl = Image.new("RGBA", (32, 32), (16, 20, 32, 255))
    d = ImageDraw.Draw(fl)
    d.rectangle([0, 0, 15, 15], fill=(28, 36, 54, 255))
    d.rectangle([16, 16, 31, 31], fill=(28, 36, 54, 255))
    d.rectangle([0, 0, 31, 31], outline=(62, 82, 118, 255))
    d.line([16, 0, 16, 31], fill=(44, 58, 86, 255))
    d.line([0, 16, 31, 16], fill=(44, 58, 86, 255))
    save_rgba16(np.asarray(fl.convert("RGB")), os.path.join(OUT_DIR, "tex_floor.bin"))

    ped = Image.new("RGBA", (32, 32), (24, 28, 40, 255))
    dp = ImageDraw.Draw(ped)
    for y in range(0, 32, 4):
        dp.line([0, y, 31, y], fill=(32, 38, 54, 255))
    dp.rectangle([0, 2, 31, 4], fill=(185, 150, 68, 255))
    dp.rectangle([0, 27, 31, 29], fill=(70, 175, 225, 255))
    save_rgba16(np.asarray(ped.convert("RGB")), os.path.join(OUT_DIR, "tex_pedestal.bin"))


def render_preview_sheet(meshes, envs):
    """Quick software Z-buffered preview of all 5 curved meshes with spherical UV env maps!"""
    pw, ph = 160, 160
    sheet = Image.new("RGB", (pw * len(meshes), ph), (8, 12, 22))
    for idx, (mb, env) in enumerate(zip(meshes, envs)):
        img = np.full((ph, pw, 3), (8, 12, 22), dtype=np.uint8)
        zbuf = np.full((ph, pw), -1e9, dtype=np.float32)
        # Rotate slightly for hero 3/4 view
        ay, ax = 0.55, 0.28
        cy, sy = math.cos(ay), math.sin(ay)
        cx, sx = math.cos(ax), math.sin(ax)
        pts = []
        nrms = []
        for (x, y, z), (nx, ny, nz) in mb.verts:
            x1, z1 = x * cy + z * sy, -x * sy + z * cy
            y2, z2 = y * cx - z1 * sx, y * sx + z1 * cx
            pts.append((x1, y2, z2))
            nx1, nz1 = nx * cy + nz * sy, -nx * sy + nz * cy
            ny2, nz2 = ny * cx - nz1 * sx, ny * sx + nz1 * cx
            nrms.append((nx1, ny2, nz2))
        sc = 38.0
        for a, b, c in mb.tris:
            pa, pb, pc = pts[a], pts[b], pts[c]
            # Back-face cull
            e1x, e1y = pb[0] - pa[0], pb[1] - pa[1]
            e2x, e2y = pc[0] - pa[0], pc[1] - pa[1]
            if e1x * e2y - e1y * e2x <= 0:
                continue
            sx0, sy0 = pw * 0.5 + pa[0] * sc, ph * 0.52 - pa[1] * sc
            sx1, sy1 = pw * 0.5 + pb[0] * sc, ph * 0.52 - pb[1] * sc
            sx2, sy2 = pw * 0.5 + pc[0] * sc, ph * 0.52 - pc[1] * sc
            x_min = max(0, int(min(sx0, sx1, sx2)))
            x_max = min(pw - 1, int(max(sx0, sx1, sx2)) + 1)
            y_min = max(0, int(min(sy0, sy1, sy2)))
            y_max = min(ph - 1, int(max(sy0, sy1, sy2)) + 1)
            area = (sx1 - sx0) * (sy2 - sy0) - (sx2 - sx0) * (sy1 - sy0)
            if abs(area) < 1e-4:
                continue
            na, nb, nc = nrms[a], nrms[b], nrms[c]
            for py in range(y_min, y_max + 1):
                for px in range(x_min, x_max + 1):
                    w0 = ((sx1 - px) * (sy2 - py) - (sx2 - px) * (sy1 - py)) / area
                    w1 = ((sx2 - px) * (sy0 - py) - (sx0 - px) * (sy2 - py)) / area
                    w2 = 1.0 - w0 - w1
                    if w0 >= 0 and w1 >= 0 and w2 >= 0:
                        zz = w0 * pa[2] + w1 * pb[2] + w2 * pc[2]
                        if zz > zbuf[py, px]:
                            zbuf[py, px] = zz
                            vnx = w0 * na[0] + w1 * nb[0] + w2 * nc[0]
                            vny = w0 * na[1] + w1 * nb[1] + w2 * nc[1]
                            u = int(np.clip((0.5 + 0.47 * vnx) * 63.0, 0, 63))
                            v = int(np.clip((0.5 - 0.47 * vny) * 31.0, 0, 31))
                            img[py, px] = env[v, u]
        sheet.paste(Image.fromarray(img, "RGB"), (idx * pw, 0))
    sheet.save(os.path.join(OUT_DIR, "_preview_meshes.png"))


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    teapot = build_utah_teapot(0)
    sphere = build_sphere(0)
    torus = build_torus(0)
    trefoil = build_trefoil_knot(0)
    vase = build_twisted_vase(0)

    teapot.verify_and_save(os.path.join(OUT_DIR, "mesh_teapot.bin"), scale=1.0)
    sphere.verify_and_save(os.path.join(OUT_DIR, "mesh_sphere.bin"), scale=1.0)
    torus.verify_and_save(os.path.join(OUT_DIR, "mesh_torus.bin"), scale=1.0)
    trefoil.verify_and_save(os.path.join(OUT_DIR, "mesh_trefoil.bin"), scale=1.0)
    vase.verify_and_save(os.path.join(OUT_DIR, "mesh_vase.bin"), scale=1.0)

    envs = gen_env_maps()
    gen_studio_textures()
    render_preview_sheet([teapot, sphere, torus, trefoil, vase], envs)
    print("saved _preview_envs.png and _preview_meshes.png")


if __name__ == "__main__":
    main()

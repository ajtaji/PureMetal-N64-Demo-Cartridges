#!/usr/bin/env python3
"""sf_assets.py - Generates procedural textures, cone-SDF shell heightmaps, LUTs, and meshes for ShellFur."""
import math
import os
import struct
import sys
import numpy as np


def clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def pack_i4(arr_0_15):
    """Packs 64x64 uint8 (0..15) into 2048 B N64 I4."""
    flat = np.clip(arr_0_15, 0, 15).astype(np.uint8).reshape(-1)
    hi = flat[0::2] << 4
    lo = flat[1::2]
    return bytes((hi | lo).tolist())


def make_cone_sdf_i8(size, cells, seed, min_h=0.38, radius=0.58, taper=0.92, clump=0.14):
    """Generates a tileable 64x64 I8 cone-SDF strand heightmap (4096 B).
    Each pixel stores H(u,v) in [0..255] = max over jittered strands of H_rand * (1 - (d/r)^taper).
    Hardware bilinear filtering + RDP alpha compare (G_AC_THRESHOLD) carves smooth 3D tapered
    grass blades and plush fur strands across all shells with ZERO TMEM reloads!"""
    rng = np.random.default_rng(seed)
    # Jittered grid of strands with random peak heights and slight radius variation
    cx = np.zeros((cells, cells), dtype=np.float32)
    cy = np.zeros((cells, cells), dtype=np.float32)
    ch = np.zeros((cells, cells), dtype=np.float32)
    cr = np.zeros((cells, cells), dtype=np.float32)
    # Smooth macro-clump noise (tileable low-frequency variation so strands group naturally!)
    yy, xx = np.mgrid[0:size, 0:size]
    u = (xx + 0.5) / size
    v = (yy + 0.5) / size
    macro = (
        0.5
        + 0.25 * np.sin(2.0 * math.pi * (u * 2.0 + v * 1.0) + seed * 0.1)
        + 0.25 * np.cos(2.0 * math.pi * (u * 1.0 - v * 3.0) + seed * 0.3)
    )
    for j in range(cells):
        for i in range(cells):
            cx[j, i] = (i + 0.20 + 0.60 * rng.random()) / cells
            cy[j, i] = (j + 0.20 + 0.60 * rng.random()) / cells
            h_val = min_h + (1.0 - min_h) * (rng.random() ** 0.78)
            ch[j, i] = h_val
            cr[j, i] = (radius * (0.85 + 0.30 * rng.random())) / cells

    field = np.zeros((size, size), dtype=np.float32)
    # Evaluate exact periodic cone height from all 3x3 neighboring strand cells
    for j in range(cells):
        for i in range(cells):
            dx = u - cx[j, i]
            dy = v - cy[j, i]
            dx -= np.round(dx)
            dy -= np.round(dy)
            dist = np.sqrt(dx * dx + dy * dy)
            r = cr[j, i]
            cone = np.maximum(0.0, 1.0 - (dist / r) ** taper)
            val = ch[j, i] * cone
            field = np.maximum(field, val)

    # Blend subtle macro-clump variation so tall tufts & short under-strands read organically
    field = field * (1.0 - clump + clump * (0.55 + 0.90 * macro))
    # Ensure at least full 255 peaks exist so the highest shell tips appear crisply
    mx = float(field.max())
    if mx > 1e-5:
        field = field / mx
    out = np.clip(np.round(field * 255.0), 0, 255).astype(np.uint8)
    return bytes(out.reshape(-1).tolist())


def make_textures():
    """Returns 14,336 B of packed procedural textures:
      +0     : 4096 B grass_sdf (64x64 I8) - dense slender tapered meadow grass blades
      +4096  : 4096 B fur_sdf   (64x64 I8) - ultra-fluffy velvety plush fur tufts
      +8192  : 2048 B stone_i4  (64x64 I4) - carved weathered mossy garden stone
      +10240 : 4096 B sky_rgba  (64x32 RGBA16) - warm golden-hour meadow sky dome
    """
    grass_sdf = make_cone_sdf_i8(64, cells=14, seed=4201, min_h=0.34, radius=0.56, taper=0.94, clump=0.16)
    fur_sdf   = make_cone_sdf_i8(64, cells=16, seed=7719, min_h=0.45, radius=0.64, taper=0.72, clump=0.10)

    # Weathered garden stone (64x64 I4)
    rng = np.random.default_rng(9001)
    st = np.full((64, 64), 10.5, dtype=np.float32) + rng.normal(0, 1.1, (64, 64))
    yy, xx = np.mgrid[0:64, 0:64]
    st += 1.4 * np.sin(xx * math.pi / 16.0) * np.cos(yy * math.pi / 16.0)
    for y in range(64):
        if y % 32 in (0, 31):
            st[y, :] -= 3.2
        shift = 16 if ((y // 32) & 1) else 0
        for x in range(64):
            if (x + shift) % 32 in (0, 31):
                st[y, x] -= 2.8
    stone_i4 = pack_i4(np.clip(np.round(st), 3, 15))

    # Golden-hour meadow sky (64x32 RGBA16): cerulean zenith -> sunlit azure -> warm golden horizon + sun disc!
    sky = bytearray()
    sun_u, sun_v = 0.28, 0.52
    for y in range(32):
        v = (y + 0.5) / 32.0  # 0 = zenith, 1 = horizon
        for x in range(64):
            u = (x + 0.5) / 64.0
            # Base sky gradient
            if v < 0.65:
                t = v / 0.65
                r = 38.0 * (1 - t) + 128.0 * t
                g = 112.0 * (1 - t) + 195.0 * t
                b = 218.0 * (1 - t) + 242.0 * t
            else:
                t = (v - 0.65) / 0.35
                r = 128.0 * (1 - t) + 248.0 * t
                g = 195.0 * (1 - t) + 206.0 * t
                b = 242.0 * (1 - t) + 150.0 * t
            # Soft cumulus wisps
            wisp = (
                0.5
                + 0.30 * math.sin(u * 4.0 * math.pi + v * 6.0)
                + 0.20 * math.cos(u * 10.0 * math.pi - v * 9.0)
            )
            band = math.exp(-((v - 0.56) ** 2) / 0.032) * max(0.0, wisp - 0.42) * 1.4
            r += 115.0 * band
            g += 108.0 * band
            b += 92.0 * band
            # Warm sunlit glow near sun azimuth
            du = u - sun_u
            if du > 0.5:
                du -= 1.0
            elif du < -0.5:
                du += 1.0
            dv = (v - sun_v) * 0.65
            d2 = du * du + dv * dv
            halo = math.exp(-d2 / 0.025)
            core = math.exp(-d2 / 0.0022)
            r += 95.0 * halo + 170.0 * core
            g += 72.0 * halo + 155.0 * core
            b += 26.0 * halo + 95.0 * core
            ri = int(clamp(round(r * 31.0 / 255.0), 0, 31))
            gi = int(clamp(round(g * 31.0 / 255.0), 0, 31))
            bi = int(clamp(round(b * 31.0 / 255.0), 0, 31))
            sky += struct.pack(">H", (ri << 11) | (gi << 6) | (bi << 1) | 1)
    return grass_sdf + fur_sdf + stone_i4 + bytes(sky)


class RawMesh:
    """Packs vertices and triangles for A-side LpmMeshBegin/Vertex/Triangle construction."""

    def __init__(self, shift=9, tex_id=0):
        # shift = total power-of-2 scale from meters; LpmMesh shift = shift - 5 (32 = 1 m -> shift=9 gives LPM shift=4!)
        self.shift = shift
        self.scale = float(1 << shift)
        self.tex_id = tex_id
        self.verts = []
        self.tris = []

    def v(self, x, y, z, nx, ny, nz, r, g, b, a, s_tex, t_tex):
        nlen = math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9
        nx, ny, nz = nx / nlen, ny / nlen, nz / nlen
        idx = len(self.verts)
        self.verts.append((
            int(clamp(round(x * self.scale), -32767, 32767)),
            int(clamp(round(y * self.scale), -32767, 32767)),
            int(clamp(round(z * self.scale), -32767, 32767)),
            int(clamp(round(nx * 32767.0), -32767, 32767)),
            int(clamp(round(ny * 32767.0), -32767, 32767)),
            int(clamp(round(nz * 32767.0), -32767, 32767)),
            int(clamp(r, 0, 255)),
            int(clamp(g, 0, 255)),
            int(clamp(b, 0, 255)),
            int(clamp(a, 0, 255)),
            int(clamp(round(s_tex * 32.0), -32767, 32767)),
            int(clamp(round(t_tex * 32.0), -32767, 32767)),
        ))
        return idx

    def tri(self, a, b, c):
        self.tris.append((a, b, c))

    def quad(self, a, b, c, d):
        self.tris.append((a, b, c))
        self.tris.append((a, c, d))

    def pack(self):
        out = bytearray(struct.pack(">4I", len(self.verts), len(self.tris), self.tex_id, self.shift))
        for vt in self.verts:
            out += struct.pack(
                ">6h4B2h",
                vt[0], vt[1], vt[2], vt[3], vt[4], vt[5],
                vt[6], vt[7], vt[8], vt[9], vt[10], vt[11],
            )
        for a, b, c in self.tris:
            out += struct.pack(">3H", a, b, c)
        while len(out) & 15:
            out.append(0)
        return bytes(out)


def hill_height(x, z):
    """Gentle rolling sunlit clearing: slightly recessed under the stone plinth so grass hugs its base cleanly."""
    r = math.sqrt(x * x + z * z)
    if r < 1.12:
        t = r / 1.12
        return -0.14 * (1.0 - t * t)
    flat = clamp((r - 1.12) / 1.25, 0.0, 1.0)
    flat = flat * flat * (3.0 - 2.0 * flat)
    h = 0.28 * math.sin(x * 0.58 + 0.3) * math.cos(z * 0.52 - 0.2) + 0.16 * math.cos((x + z) * 0.42)
    bowl = 0.018 * (r * r)
    return flat * (h + bowl)


def build_meadow_mesh():
    """8x8 vertex rolling meadow clearing (98 tris, 64 verts, 8 groups, LPM shift=4 -> 512 = 1 m)."""
    m = RawMesh(shift=9, tex_id=0)
    n = 7
    half = 4.1
    uv_tiles = 24.0  # -12..+12 tiles across 8.2 m -> ultra-fine lush turf (~112,800 individual blades!)
    eps = 0.08
    sun = (0.54, 0.66, 0.52)
    for iz in range(n + 1):
        vz = iz / n
        z = -half + vz * (2.0 * half)
        for ix in range(n + 1):
            ux = ix / n
            x = -half + ux * (2.0 * half)
            y = hill_height(x, z)
            hx = (hill_height(x + eps, z) - hill_height(x - eps, z)) / (2.0 * eps)
            hz = (hill_height(x, z + eps) - hill_height(x, z - eps)) / (2.0 * eps)
            nx, ny, nz = -hx, 1.0, -hz
            nlen = math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9
            hl = 0.5 * ((nx * sun[0] + ny * sun[1] + nz * sun[2]) / nlen) + 0.5
            hl2 = hl * hl
            # Rich warm mossy meadow earth undercoat for static Shell 0
            r = int(clamp(20 + 48 * hl2, 14, 90))
            g = int(clamp(44 + 78 * hl2, 26, 138))
            b = int(clamp(14 + 26 * hl2, 8, 52))
            s_tex = (ux - 0.5) * uv_tiles * 64.0
            t_tex = (vz - 0.5) * uv_tiles * 64.0
            m.v(x, y, z, nx, ny, nz, r, g, b, 255, s_tex, t_tex)
    # CCW seen from above (+Y): (x0,z1) -> (x1,z1) -> (x1,z0) -> (x0,z0)
    for iz in range(n):
        for ix in range(n):
            v00 = iz * (n + 1) + ix
            v10 = v00 + 1
            v01 = v00 + (n + 1)
            v11 = v01 + 1
            m.quad(v01, v11, v10, v00)
    return m


def add_uv_sphere(m, cx, cy, cz, rx, ry, rz, n_lon, n_lat, u_tiles, v_tiles, col=(180, 130, 80), flip=False):
    """Adds a cleanly UV-mapped ellipsoid in strips so every triangle vertex span < 32."""
    # Emit each latitude band with its own top/bottom ring if needed? Actually n_lon+1 <= 13,
    # so consecutive rows are only 13 verts apart (max span = 14 < 32!) -> shared rings work!
    base = len(m.verts)
    for j in range(n_lat + 1):
        vf = j / n_lat
        # Keep poles slightly away from 0/pi so normals and tangents stay crisp
        phi = 0.06 + vf * (math.pi - 0.12)
        sp, cp = math.sin(phi), math.cos(phi)
        for i in range(n_lon + 1):
            uf = i / n_lon
            theta = uf * 2.0 * math.pi
            st, ct = math.sin(theta), math.cos(theta)
            nx, ny, nz = sp * st, cp, sp * ct
            x = cx + rx * nx
            y = cy + ry * ny
            z = cz + rz * nz
            # Scale normal for ellipsoid shape
            enx, eny, enz = nx / rx, ny / ry, nz / rz
            if flip:
                enx, eny, enz = -enx, -eny, -enz
            s_tex = (uf - 0.5) * u_tiles * 64.0
            t_tex = (vf - 0.5) * v_tiles * 64.0
            m.v(x, y, z, enx, eny, enz, col[0], col[1], col[2], 255, s_tex, t_tex)
    stride = n_lon + 1
    for j in range(n_lat):
        for i in range(n_lon):
            a = base + j * stride + i
            b = a + 1
            c = a + stride + 1
            d = a + stride
            # Check outward CCW: at theta=0 (front +Z), increasing theta goes +X (right), increasing phi goes -Y (down)
            # So (a -> d -> c -> b) is CCW from outside!
            if not flip:
                m.quad(a, d, c, b)
            else:
                m.quad(a, b, c, d)


def build_fur_sculpture():
    """Plush 3D Bear/Fox Spirit Bust: fine velvety head + 2 rounded plush ears (192 tris, 133 verts, 17 groups)."""
    m = RawMesh(shift=9, tex_id=1)
    # High-density UV tiling (10x6 on head, 4.5x3.0 on ears) -> silky fine plush teddy-bear fur!
    add_uv_sphere(m, 0.0, 0.0, 0.0, 0.84, 0.78, 0.80, n_lon=10, n_lat=6, u_tiles=10.0, v_tiles=6.0)
    add_uv_sphere(m, -0.56, 0.64, -0.02, 0.30, 0.32, 0.24, n_lon=6, n_lat=3, u_tiles=4.5, v_tiles=3.0)
    add_uv_sphere(m,  0.56, 0.64, -0.02, 0.30, 0.32, 0.24, n_lon=6, n_lat=3, u_tiles=4.5, v_tiles=3.0)
    return m


def build_eyes_and_nose():
    """Glossy dark button eyes + bright white glint highlights + cozy plush snout & button nose.
    Anchored deep inside the head ellipsoid surface so they NEVER detach or float at grazing angles!"""
    m = RawMesh(shift=9, tex_id=2)
    # Soft warm cream plush muzzle anchored firmly into front face (z = 0.70..0.90)
    add_uv_sphere(m,  0.00, -0.10, 0.74, 0.26, 0.20, 0.18, n_lon=8, n_lat=4, u_tiles=1.0, v_tiles=1.0, col=(212, 168, 122))
    # Left & right glossy dark button eyes embedded directly on the head surface (z_surf ~ 0.73)
    add_uv_sphere(m, -0.30, 0.15, 0.76, 0.105, 0.115, 0.10, n_lon=8, n_lat=4, u_tiles=1.0, v_tiles=1.0, col=(22, 18, 24))
    add_uv_sphere(m,  0.30, 0.15, 0.76, 0.105, 0.115, 0.10, n_lon=8, n_lat=4, u_tiles=1.0, v_tiles=1.0, col=(22, 18, 24))
    # Crisp white specular glint dots seated snugly on upper-right of each eye
    add_uv_sphere(m, -0.265, 0.19, 0.85, 0.032, 0.032, 0.022, n_lon=6, n_lat=3, u_tiles=1.0, v_tiles=1.0, col=(255, 252, 244))
    add_uv_sphere(m,  0.335, 0.19, 0.85, 0.032, 0.032, 0.022, n_lon=6, n_lat=3, u_tiles=1.0, v_tiles=1.0, col=(255, 252, 244))
    # Plump glossy dark chocolate button nose anchored onto the muzzle
    add_uv_sphere(m,  0.00, -0.04, 0.89, 0.115, 0.085, 0.085, n_lon=8, n_lat=4, u_tiles=1.0, v_tiles=1.0, col=(48, 30, 22))
    return m


def add_octagonal_prism(m, cx, y0, y1, cz, r_bot, r_top, sides=8, sun=(0.55, 0.72, 0.42)):
    """Adds a shaded carved stone octagonal tier with outward CCW faces."""
    ring_b, ring_t = [], []
    # Side faces (each quad gets its own outward flat-ish normal + smooth lighting)
    for i in range(sides):
        a0 = (i / sides) * 2.0 * math.pi
        a1 = ((i + 1) / sides) * 2.0 * math.pi
        am = 0.5 * (a0 + a1)
        nx, ny, nz = math.sin(am), 0.12, math.cos(am)
        nl = max(0.0, nx * sun[0] + ny * sun[1] + nz * sun[2])
        lit = 0.42 + 0.58 * nl
        # Mossy warm tint near bottom, pale sun-warmed stone on top
        rb = int(clamp(138 * lit, 30, 245))
        gb = int(clamp(144 * lit, 32, 245))
        bb = int(clamp(124 * lit, 28, 240))
        rt = int(clamp(186 * lit, 40, 255))
        gt = int(clamp(182 * lit, 40, 255))
        bt = int(clamp(164 * lit, 38, 245))
        x0b, z0b = cx + r_bot * math.sin(a0), cz + r_bot * math.cos(a0)
        x1b, z1b = cx + r_bot * math.sin(a1), cz + r_bot * math.cos(a1)
        x0t, z0t = cx + r_top * math.sin(a0), cz + r_top * math.cos(a0)
        x1t, z1t = cx + r_top * math.sin(a1), cz + r_top * math.cos(a1)
        v0 = m.v(x0b, y0, z0b, nx, ny, nz, rb, gb, bb, 255, 0.0, 64.0)
        v1 = m.v(x1b, y0, z1b, nx, ny, nz, rb, gb, bb, 255, 64.0, 64.0)
        v2 = m.v(x1t, y1, z1t, nx, ny, nz, rt, gt, bt, 255, 64.0, 0.0)
        v3 = m.v(x0t, y1, z0t, nx, ny, nz, rt, gt, bt, 255, 0.0, 0.0)
        m.quad(v0, v1, v2, v3)
    # Top cap (CCW seen from +Y)
    vc = m.v(cx, y1, cz, 0.0, 1.0, 0.0, 195, 190, 174, 255, 32.0, 32.0)
    cap = []
    for i in range(sides):
        a = (i / sides) * 2.0 * math.pi
        cap.append(m.v(
            cx + r_top * math.sin(a), y1, cz + r_top * math.cos(a),
            0.0, 1.0, 0.0, 185, 180, 165, 255,
            32.0 + 32.0 * math.sin(a), 32.0 + 32.0 * math.cos(a),
        ))
    for i in range(sides):
        # Going a0 -> a1 in (sin, cos) is CCW from +Y!
        m.tri(vc, cap[i], cap[(i + 1) % sides])


def build_stone_props():
    """Carved two-tier mossy stone plinth under the fur sculpture + 3 sunlit meadow boulders."""
    m = RawMesh(shift=9, tex_id=2)
    # Central stone plinth at (0, -0.18..0.52, 0)
    add_octagonal_prism(m, 0.0, -0.18, 0.28, 0.0, 1.18, 1.08, sides=8)
    add_octagonal_prism(m, 0.0, 0.28, 0.52, 0.0, 0.94, 0.86, sides=8)
    # 3 weathered mossy garden boulders nestled into the grass so blades grow right around them!
    boulders = [
        (-2.35, -1.65, 0.56, 0.36, 0.46),
        ( 2.45, -1.35, 0.48, 0.32, 0.44),
        ( 1.95,  2.10, 0.42, 0.26, 0.38),
    ]
    sun = (0.55, 0.72, 0.42)
    for bx, bz, rx, ry, rz in boulders:
        by = hill_height(bx, bz) + ry * 0.35
        base = len(m.verts)
        n_lon, n_lat = 6, 3
        for j in range(n_lat + 1):
            vf = j / n_lat
            phi = 0.08 + vf * (math.pi - 0.16)
            sp, cp = math.sin(phi), math.cos(phi)
            for i in range(n_lon + 1):
                uf = i / n_lon
                th = uf * 2.0 * math.pi
                st, ct = math.sin(th), math.cos(th)
                wob = 1.0 + 0.12 * math.sin(th * 3.0 + bx) * math.cos(phi * 2.0)
                nx, ny, nz = sp * st, cp, sp * ct
                nl = max(0.0, nx * sun[0] + ny * sun[1] + nz * sun[2])
                lit = 0.38 + 0.62 * nl
                # Mossy green tint on upper slopes
                moss = max(0.0, ny) * 0.28
                r = int(clamp((155 * (1 - moss) + 92 * moss) * lit, 28, 240))
                g = int(clamp((152 * (1 - moss) + 145 * moss) * lit, 32, 245))
                b = int(clamp((138 * (1 - moss) + 78 * moss) * lit, 26, 230))
                m.v(bx + rx * wob * nx, by + ry * wob * ny, bz + rz * wob * nz,
                    nx, ny, nz, r, g, b, 255, uf * 128.0, vf * 64.0)
        stride = n_lon + 1
        for j in range(n_lat):
            for i in range(n_lon):
                a = base + j * stride + i
                m.quad(a, a + stride, a + stride + 1, a + 1)
    return m


def build_sky_dome():
    """Large golden-hour sunlit sky dome (shift=5 -> LPM shift=0, 32 = 1 m, radius 20 m)."""
    m = RawMesh(shift=5, tex_id=3)
    n_lon, n_lat = 14, 5
    R = 19.0
    base = 0
    for j in range(n_lat + 1):
        vf = j / n_lat
        # From near zenith (0.04) down below horizon (0.58 * pi) so no black seam ever peeks!
        phi = 0.04 + vf * (0.58 * math.pi)
        sp, cp = math.sin(phi), math.cos(phi)
        for i in range(n_lon + 1):
            uf = i / n_lon
            th = uf * 2.0 * math.pi
            x = R * sp * math.sin(th)
            y = R * cp - 1.5
            z = R * sp * math.cos(th)
            m.v(x, y, z, 0.0, 1.0, 0.0, 255, 255, 255, 255, uf * 64.0, vf * 31.0)
    stride = n_lon + 1
    for j in range(n_lat):
        for i in range(n_lon):
            a = base + j * stride + i
            # Inward facing CCW seen from inside dome!
            m.quad(a, a + 1, a + stride + 1, a + stride)
    return m


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    os.makedirs(out_dir, exist_ok=True)

    tex = make_textures()
    cos_lut = struct.pack(">256h", *[int(clamp(round(math.cos(i * 2.0 * math.pi / 256.0) * 32767.0), -32767, 32767)) for i in range(256)])

    meadow = build_meadow_mesh()
    fur    = build_fur_sculpture()
    eyes   = build_eyes_and_nose()
    stone  = build_stone_props()
    sky    = build_sky_dome()

    blobs = [tex, cos_lut, meadow.pack(), fur.pack(), eyes.pack(), stone.pack(), sky.pack()]
    # Header: 16 words = 64 bytes: magic "SFUR", texOff, texLen, cosOff, meadowOff, furOff, eyesOff, stoneOff, skyOff, ...
    hdr_size = 64
    offs = []
    cur = hdr_size
    for b in blobs:
        offs.append(cur)
        cur += len(b)
    hdr = struct.pack(
        ">16I",
        0x53465552,  # "SFUR"
        offs[0], len(tex),
        offs[1],
        offs[2], offs[3], offs[4], offs[5], offs[6],
        0, 0, 0, 0, 0, 0, 0,
    )
    data = hdr + b"".join(blobs)
    out_path = os.path.join(out_dir, "sf_assets.bin")
    with open(out_path, "wb") as f:
        f.write(data)
    print(
        f"sf_assets: meadow {len(meadow.verts)}v/{len(meadow.tris)}t, "
        f"fur {len(fur.verts)}v/{len(fur.tris)}t, eyes {len(eyes.verts)}v/{len(eyes.tris)}t, "
        f"stone {len(stone.verts)}v/{len(stone.tris)}t, sky {len(sky.verts)}v/{len(sky.tris)}t, "
        f"tex {len(tex)}B -> {out_path} ({len(data)} bytes)"
    )


if __name__ == "__main__":
    main()

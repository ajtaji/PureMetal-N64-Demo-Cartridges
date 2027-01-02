#!/usr/bin/env python3
"""ab_nave.py - the fifth act's Ruined Sanctuary: gothic nave, rose window, chrome Utah Teapot and textures

    python -I ab_nave.py <folder>       writes ab_nave.bin there

Combines procedural ruined gothic masonry & tracery (after LightShafts/ls_assets.py), Martin Newell's classic
Utah Teapot and spark sprites (via GrandHall/gh_assets.py), and a moonlit sanctuary spherical environment map
into one compact big-endian binary file:

  +0   "NAVE", tex_off, tex_len, teapot_off, teapot_len, scene_off, scene_len, 0  (8 x uint32)
  textures (18,432 bytes):
    +0      64 x 64 I4 masonry (2,048 B)
    +2048   64 x 64 I4 column drum (2,048 B)
    +4096   64 x 64 I4 flagstones (2,048 B)
    +6144   64 x 64 I8 harvest moon & halo (4,096 B)
    +10240  64 x 32 RGBA16 sanctuary sphere reflection map (4,096 B)
    +14336  64 x 32 IA16 spark sprite sheet, 8 sprites of 16 x 16 (4,096 B)
  teapot: gh_teapot.bin format (nv, nt, body_v, body_t; verts 12 B each; tris 6 B each)
  scene:  ls_scene.bin format (parts count, 0; part headers 32 B; verts 20 B; tris 6 B)
"""
import importlib.util
import math
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, where=HERE):
    spec = importlib.util.spec_from_file_location(name, os.path.join(where, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


LS = load("ls_assets", HERE)
GH = load("gh_assets", HERE)

STONE = (176, 174, 186)   # cool moonlit limestone
TEXELS = 24.0
NAVE = 5.2                # colonnade x = -5.2 and +5.2
OUTER = 8.4               # outer ruined aisle walls
APSE_Z = -12.0            # north wall with the grand gothic rose/lancet window
ENTRY_Z = 11.0            # south ruined entry arch


def shade_moon(p, k=1.0):
    """Cool moonlit limestone gradient: darker near floor crevices, brighter toward open ruined sky."""
    chance = math.sin(p[0] * 12.99 + p[1] * 78.23 + p[2] * 37.72) * 43758.5453
    v = k * (0.48 + 0.032 * min(max(p[1], 0.0), 12.0)) * (0.93 + 0.14 * (chance - math.floor(chance)))
    return LS.rgb(STONE, v)


def sky_dome():
    """Night twilight sky dome with a warm moonlit horizon glow toward north (-Z), drawn without Z write."""
    p = LS.Part(0)
    rings = [
        (-0.08, (22, 26, 44), (42, 40, 56)),
        (0.06,  (24, 30, 54), (58, 52, 74)),
        (0.24,  (18, 24, 48), (44, 42, 68)),
        (0.55,  (11, 15, 34), (20, 24, 46)),
        (0.92,  (7, 10, 24),  (9, 12, 28)),
    ]
    segs = 16
    for r0, r1 in zip(rings, rings[1:]):
        y0, c0a, c0b = r0
        y1, c1a, c1b = r1
        rad0 = math.sqrt(max(0.01, 1.0 - y0 * y0))
        rad1 = math.sqrt(max(0.01, 1.0 - y1 * y1))
        for i in range(segs):
            a0 = 2.0 * math.pi * i / segs
            a1 = 2.0 * math.pi * (i + 1) / segs
            q = [
                (math.sin(a0) * rad0, y0, -math.cos(a0) * rad0),
                (math.sin(a1) * rad0, y0, -math.cos(a1) * rad0),
                (math.sin(a1) * rad1, y1, -math.cos(a1) * rad1),
                (math.sin(a0) * rad1, y1, -math.cos(a0) * rad1),
            ]
            cols = []
            for x, y, z in q:
                # Moonward glow toward -Z
                t = max(0.0, -z) ** 2.2
                ca, cb = (c0a, c0b) if abs(y - y0) < 1e-4 else (c1a, c1b)
                cols.append(tuple(int(round(ca[k] * (1 - t) + cb[k] * t)) for k in range(3)))
            p.face([q[0], q[3], q[2], q[1]], [cols[0], cols[3], cols[2], cols[1]])
    return p


def nave_floor():
    f = LS.Part(2)
    rng = np.random.default_rng(505)
    for zi in range(-3, 3):
        for xi in range(-2, 2):
            x0, z0, w, d = xi * 4.2, zi * 4.2, 4.2, 4.2
            q = [(x0, 0.0, z0 + d), (x0 + w, 0.0, z0 + d), (x0 + w, 0.0, z0), (x0, 0.0, z0)]
            f.face(q, [LS.rgb(STONE, 0.46 + 0.14 * rng.random()) for _ in q])
    return f


def north_apse_wall():
    """Grand north sanctuary wall (z = APSE_Z) with a tall pointed gothic window and two lancets."""
    w = LS.Part(0)
    tops = {-OUTER: 6.2, -NAVE: 8.6, -2.8: 11.4, 0.0: 12.6, 2.8: 11.2, NAVE: 8.2, OUTER: 5.4}
    ks = sorted(tops)
    top = lambda u: float(np.interp(u, ks, [tops[k] for k in ks]))
    LS.wall(w, (0.0, 0.0, APSE_Z), (1.0, 0.0, 0.0), -OUTER, OUTER, 0.0, top,
            [(-6.8, 0.55, 2.2, 4.0, 1.0), (0.0, 2.55, 2.2, 6.2, 4.4), (6.8, 0.55, 2.0, 3.6, 0.9)],
            0.9, n=5)
    return w


def window_tracery():
    """Delicate stone mullions & rose wheel inside the north gothic window: carves dramatic light shafts."""
    t = LS.Part(1)
    z = APSE_Z - 0.30

    def put(pts, wide, shut=False):
        LS.bar(t, pts, wide, 0.36, z, shut, False)

    for x in (-0.88, 0.88):
        put([(x, 2.2), (x, 6.4)], 0.30)
    for m in (-1.72, 0.0, 1.72):
        put([(m + x, y) for x, y in LS.arch(0.82, 5.7, 1.15, 2)], 0.22)
    # Rose wheel centered at (0, 8.25)
    put([(1.12 * math.cos(math.pi * i / 6), 8.25 + 1.12 * math.sin(math.pi * i / 6)) for i in range(12)], 0.28, True)
    put([(0.32 * math.cos(math.pi * i / 3), 8.25 + 0.32 * math.sin(math.pi * i / 3)) for i in range(6)], 0.18, True)
    for i in range(6):
        c, s = math.cos(math.pi * i / 3), math.sin(math.pi * i / 3)
        put([(0.36 * c, 8.25 + 0.36 * s), (1.06 * c, 8.25 + 1.06 * s)], 0.18)
    put([(-0.88, 6.6), (-1.50, 7.4), (-1.68, 8.5)], 0.20)
    put([(1.68, 8.5), (1.50, 7.4), (0.88, 6.6)], 0.20)
    return t


def chancel_beam():
    """Carved stone lintel / triumphal beam across the sanctuary arch (z = -10.8) holding 'IN LUMINE TUO'."""
    p = LS.Part(0)
    x0, x1, y0, y1, z0, z1 = -3.4, 3.4, 4.78, 5.58, -10.80, -11.35
    # Front (south, +Z), bottom, top, ends — supports on left/right piers to the apse wall
    for q, k in (
        ([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], 0.92),  # south face (+Z)
        ([(x1, y0, z1), (x0, y0, z1), (x0, y1, z1), (x1, y1, z1)], 0.72),  # north face
        ([(x0, y0, z1), (x1, y0, z1), (x1, y0, z0), (x0, y0, z0)], 0.65),  # underside
        ([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], 1.05),  # top
    ):
        p.face(q, [shade_moon(pt, k) for pt in q])
    # Two slender corbel piers framing the inscription beam at x = +-3.6
    for sx in (-3.6, 3.6):
        LS.prism(p, sx, -11.05, 0.0, 5.65, 0.36, 0.34, 6, 0.45, 0.78, 0.0, True)
    return p


def colonnades():
    """Left and right Gothic colonnades (x = -NAVE and +NAVE) with broken columns and upper ruined arches."""
    cols_l = LS.Part(1)
    cols_r = LS.Part(1)
    # 4 bays from z = -7.5 to +7.5 (spacing 5.0 m)
    for z in (-7.5, -2.5, 2.5):
        LS.column(cols_l, -NAVE, z, 5.2, broken=False)
        LS.column(cols_r, NAVE, z, 5.2, broken=False)
    # Broken front columns at z = 7.5
    LS.column(cols_l, -NAVE, 7.5, 3.2, broken=True)
    LS.column(cols_r, NAVE, 7.5, 2.4, broken=True)

    # Ruined arcade spandrels & arches along both sides
    arc_l = LS.Part(0)
    arc_r = LS.Part(0)
    for side, part in ((-1, arc_l), (1, arc_r)):
        org = (-NAVE + 0.35, 0.0, 0.0) if side < 0 else (NAVE - 0.35, 0.0, 0.0)
        al = (0.0, 0.0, -1.0) if side < 0 else (0.0, 0.0, 1.0)
        for z0, z1, h_top in ((-12.0, -7.5, 8.2), (-7.5, -2.5, 7.8), (-2.5, 2.5, 6.8)):
            u0, u1 = (-z1, -z0) if side < 0 else (z0, z1)
            mid = 0.5 * (u0 + u1)
            half = 0.5 * (u1 - u0) - 0.55
            LS.wall(part, org, al, u0, u1, 5.0, lambda u, ht=h_top: ht,
                    [(mid, half, 5.0, 5.0, 1.45)], 0.7, sides=(True, True), n=3)

    # Low ruined outer aisle walls (give strong SSAO floor-wall contact corners)
    aisle = LS.Part(0)
    LS.wall(aisle, (-OUTER, 0.0, 0.0), (0.0, 0.0, -1.0), -11.0, 12.0, 0.0,
            lambda u: 3.4 + 1.8 * math.sin((u + 12.0) * 0.19) + 0.8 * math.cos(u * 0.37),
            [(-5.0, 0.7, 1.4, 2.4, 0.7), (5.0, 0.7, 1.4, 2.4, 0.7)], 0.7, sides=(True, False), n=3)
    LS.wall(aisle, (OUTER, 0.0, 0.0), (0.0, 0.0, 1.0), -12.0, 11.0, 0.0,
            lambda u: 2.8 + 1.6 * math.cos((u + 8.0) * 0.21) + 0.7 * math.sin(u * 0.41),
            [(-5.0, 0.7, 1.4, 2.3, 0.7)], 0.7, sides=(True, False), n=3)
    # South ruined entry wall (z = ENTRY_Z) with central doorway
    LS.wall(aisle, (0.0, 0.0, ENTRY_Z), (-1.0, 0.0, 0.0), -OUTER, OUTER, 0.0,
            lambda u: 4.8 + 1.6 * math.cos(u * 0.28),
            [(0.0, 2.0, 0.0, 2.8, 1.4)], 0.8, sides=(True, False), n=3)
    return [cols_l, cols_r, arc_l, arc_r, aisle]


def pack_scene(parts):
    """Packs Part list into ls_scene.bin format in memory."""
    body, head = bytearray(), bytearray(struct.pack(">2I", len(parts), 0))
    base = 8 + len(parts) * 32
    for p in parts:
        vo = base + len(body)
        for q, n, c, u, v in p.v:
            body += struct.pack(">6hI2h",
                                *(int(round(x * 256)) for x in q),
                                *(int(round(max(-1.0, min(1.0, x)) * 32767)) for x in n),
                                (c[0] << 16) | (c[1] << 8) | c[2],
                                int(round(u * 32)), int(round(v * 32)))
        to = base + len(body)
        for a, b, c in p.t:
            body += struct.pack(">3H", a, b, c)
        while len(body) & 3:
            body += b"\0"
        head += struct.pack(">6IiI", len(p.v), len(p.t), vo, to, p.picture, p.when, int(round(p.edge * 256)), 0)
    while (len(head) + len(body)) & 7:
        body += b"\0"
    return bytes(head + body)


def pack_teapot():
    """Martin Newell's Utah Teapot via gh_assets.py, in memory."""
    mb = GH.build_utah_teapot()
    out = bytearray(struct.pack(">4I", len(mb.verts), len(mb.tris), mb.apart[0], mb.apart[1]))
    for (x, y, z), (nx, ny, nz) in mb.verts:
        out += struct.pack(">6h",
                           int(round(x * 256)), int(round(y * 256)), int(round(z * 256)),
                           int(round(max(-1.0, min(1.0, nx)) * 32767)),
                           int(round(max(-1.0, min(1.0, ny)) * 32767)),
                           int(round(max(-1.0, min(1.0, nz)) * 32767)))
    for a, b, c in mb.tris:
        out += struct.pack(">3H", a, b, c)
    while len(out) & 7:
        out += b"\0"
    return bytes(out)


def sanctuary_env():
    """64 x 32 RGBA16 spherical environment map of the moonlit ruined sanctuary."""
    W, H = 64, 32
    out = bytearray()
    for y in range(H):
        for x in range(W):
            nx = (x - (W - 1) / 2.0) / (W * 0.47)
            ny = -(y - (H - 1) / 2.0) / (H * 0.47)
            q = math.hypot(nx, ny)
            if q > 0.999:
                nx, ny = nx * 0.999 / q, ny * 0.999 / q
            nz = math.sqrt(1.0 - nx * nx - ny * ny)
            rx, ry, rz = 2 * nz * nx, 2 * nz * ny, 2 * nz * nz - 1
            if ry > 0.08:
                # Moonlit twilight sky + harvest moon disc toward north (-Z) + Gothic stone rib silhouettes
                moon_dot = max(0.0, rx * 0.06 + ry * 0.36 - rz * 0.93)
                disc = max(0.0, (moon_dot - 0.965) / 0.035)
                halo = (moon_dot ** 10) * 0.85
                arch_rib = 1.0 if abs(math.sin(math.atan2(rx, -rz) * 4.0)) > 0.22 or ry > 0.48 else 0.32
                r = (26 + 52 * (1 - ry) + 215 * halo + 255 * disc) * arch_rib
                g = (36 + 60 * (1 - ry) + 195 * halo + 245 * disc) * arch_rib
                b = (74 + 78 * (1 - ry) + 150 * halo + 210 * disc) * arch_rib
            else:
                # Moonlit stone floor + warm candlelight reflection bands
                band = 0.55 + 0.45 * math.cos(rx * 9.0) * math.cos(rz * 9.0)
                warm = max(0.0, 1.0 - abs(ry + 0.14) * 5.0)
                r = 72 * band + 135 * warm
                g = 68 * band + 102 * warm
                b = 88 * band + 54 * warm
            ri = min(255, max(0, int(r)))
            gi = min(255, max(0, int(g)))
            bi = min(255, max(0, int(b)))
            out += struct.pack(">H", ((ri >> 3) << 11) | ((gi >> 3) << 6) | ((bi >> 3) << 1) | 1)
    return bytes(out)


def pack_sparks():
    out = bytearray(64 * 32 * 2)
    for k in range(8):
        for y in range(16):
            for x in range(16):
                i, a = GH.sprite(k, x, y)
                if not (1 <= x <= 14 and 1 <= y <= 14):
                    a = 0.0
                at = (((k >> 2) * 16 + y) * 64 + (k & 3) * 16 + x) * 2
                out[at], out[at + 1] = int(i * 255), int(a * 255)
    return bytes(out)


def pack_textures():
    return (LS.grey4(LS.masonry()) + LS.grey4(LS.drum()) + LS.grey4(LS.flags())
            + LS.ball(64, LS.sun) + sanctuary_env() + pack_sparks())


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    os.makedirs(sys.argv[1], exist_ok=True)
    parts = [sky_dome(), nave_floor(), north_apse_wall(), window_tracery(), chancel_beam()] + colonnades()
    tex = pack_textures()
    teapot = pack_teapot()
    scene = pack_scene(parts)
    assert len(tex) == 18432
    tex_off = 32
    teapot_off = tex_off + len(tex)
    scene_off = teapot_off + len(teapot)
    head = b"NAVE" + struct.pack(">7I", tex_off, len(tex), teapot_off, len(teapot), scene_off, len(scene), 0)
    data = head + tex + teapot + scene
    out_path = os.path.join(sys.argv[1], "ab_nave.bin")
    open(out_path, "wb").write(data)
    print("the ruined sanctuary: %d parts, %d vertices, %d triangles, %d bytes (tex %d, teapot %d, scene %d)"
          % (len(parts), sum(len(p.v) for p in parts), sum(len(p.t) for p in parts),
             len(data), len(tex), len(teapot), len(scene)))


if __name__ == "__main__":
    main()

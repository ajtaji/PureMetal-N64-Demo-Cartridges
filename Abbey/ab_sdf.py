#!/usr/bin/env python3
"""ab_sdf.py - 3D signed-distance-field inscriptions packed 4 glyphs per 64x64 I8 TMEM atlas

    python -I ab_sdf.py <folder>       writes ab_sdf.bin there

The technique is Chris Green's (Valve), "Improved Alpha-Tested Magnification for Vector Textures and Special Effects", 2007:
each unique letter is a 32 x 32 8-bit distance picture (128 on the outline, +32 per texel inside, -32 outside). Four 32 x 32
glyphs are packed into one 64 x 64 I8 texture (4,096 bytes = one full TMEM load), so an entire inscription renders in just
2-3 draw calls per alpha-compare cut.

ab_sdf.bin, big-endian:
  +0   "ASDF", atlas count, run count, 0 (4 x uint32)
  +16  atlas SDF textures: atlas_count x 4,096 bytes (64 x 64 I8)
  then run table: run_count x 16 bytes (mesh_count, meshes_byte_offset, 0, 0)
  then each run's meshes (one per atlas used in the run, holding every letter in that atlas as cropped quads):
    16 bytes: atlas_index, vertex_count, triangle_count, shift (uint32 each)
    vertices (16 bytes each: x y z s t as int16, r g b as uint8, nx ny nz as int8)
    triangles (8 bytes each: a b c break as uint16)
"""
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "Lato-Regular.ttf")

CELL = 32
EM = 24
EDGE = 128
STEP = 32
BASE = 23.5
CAP = 0.717 * EM
FINE = 16

# (text, center (x, y, z), u_right, v_up, cap_height_m, shift, unit)
# Run 0 (Act 4): flush crowning lintel at z=1.90, y=2.01..2.35; #P uses #SQ=32 so shift=4 -> 512 units/m.
# Run 1 (Act 5): sanctuary chancel beam at z=-10.80, y=4.78..5.58; #NA_P uses 1 unit/m so shift=8 -> 256 units/m.
RUNS = [
    ("LUX IN TENEBRIS", (-1.25, 2.18, 1.908), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), 0.21, 4, 512),
    ("IN LUMINE TUO", (0.0, 5.18, -10.76), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), 0.50, 8, 256),
]


def fine_mask(font, ch):
    x0, y0, x1, y1 = font.getbbox(ch, anchor="ls")
    left = (CELL - (x1 - x0) / FINE) / 2.0
    pen = round(left * FINE - x0)
    im = Image.new("L", (CELL * FINE, CELL * FINE), 0)
    ImageDraw.Draw(im).text((pen, round(BASE * FINE)), ch, font=font, fill=255, anchor="ls")
    return np.asarray(im) >= 128, pen / FINE


def distance_picture(mask):
    pts = []
    ys, xs = np.nonzero(mask[:, 1:] != mask[:, :-1])
    pts.append(np.stack([xs + 1.0, ys + 0.5], 1))
    ys, xs = np.nonzero(mask[1:, :] != mask[:-1, :])
    pts.append(np.stack([xs + 0.5, ys + 1.0], 1))
    pts = np.concatenate(pts) / FINE
    c = np.arange(CELL) + 0.5
    out = np.zeros((CELL, CELL))
    for j in range(CELL):
        d2 = (pts[None, :, 0] - c[:, None]) ** 2 + (pts[None, :, 1] - c[j]) ** 2
        out[j] = np.sqrt(d2.min(1))
    mid = (np.arange(CELL) * FINE) + FINE // 2
    inside = mask[mid][:, mid]
    v = np.where(inside, out, -out) * STEP + EDGE
    d = np.clip(np.rint(v), 0, 255).astype(np.uint8)
    # Zero the 1-texel outer border so adjacent 32x32 atlas quadrants never bleed under bilinear filtering
    d[0, :] = 0
    d[-1, :] = 0
    d[:, 0] = 0
    d[:, -1] = 0
    return d


def crop_box(d, least=48):
    ys, xs = np.nonzero(d >= least)
    return max(int(xs.min()) - 1, 0), min(int(xs.max()) + 2, CELL), max(int(ys.min()) - 1, 0), min(int(ys.max()) + 2, CELL)


def layout_line(font, text, pens):
    out = []
    for i, ch in enumerate(text):
        x = font.getlength(text[:i]) / FINE
        if ch != " ":
            out.append((ch, x - pens[ch]))
    total = font.getlength(text) / FINE
    return out, total


def build_run(font, text, center, u_dir, v_dir, cap_h, shift, unit, glyph_slot, pens, crops):
    placed, width = layout_line(font, text, pens)
    scale = cap_h / CAP
    u = np.array(u_dir, float)
    v = np.array(v_dir, float)
    n = np.cross(u, v)
    n = n / (np.linalg.norm(n) or 1.0)
    nb = [round(c * 127) for c in n]
    origin = np.array(center, float)
    top_tex = BASE - CAP * 0.5

    by_atlas = {}
    for ch, cell_x in placed:
        ai, qx, qy = glyph_slot[ch]
        by_atlas.setdefault(ai, []).append((ch, cell_x, qx, qy))

    meshes = []
    for ai in sorted(by_atlas):
        verts, tris = [], []
        # Keep each LpmMesh batch <= 32 vertices (<= 8 letters per batch)
        for idx, (ch, cell_x, qx, qy) in enumerate(by_atlas[ai]):
            x0, x1, y0, y1 = crops[ch]
            px0 = (cell_x + x0 - width * 0.5) * scale
            px1 = (cell_x + x1 - width * 0.5) * scale
            py_top = (top_tex - y0) * scale
            py_bot = (top_tex - y1) * scale
            ox, oy = qx * CELL, qy * CELL
            s0, s1 = (ox + x0) * 32 - 16, (ox + x1) * 32 - 16
            t0, t1 = (oy + y0) * 32 - 16, (oy + y1) * 32 - 16
            base = len(verts)
            corners = (
                (origin + u * px0 + v * py_top, (s0, t0)),
                (origin + u * px1 + v * py_top, (s1, t0)),
                (origin + u * px1 + v * py_bot, (s1, t1)),
                (origin + u * px0 + v * py_bot, (s0, t1)),
            )
            for p, st in corners:
                verts.append(([round(c * unit) for c in p], list(st), (255, 255, 255), nb))
            brk = 1 if (idx % 8 == 0) else 0
            tris.append((base, base + 3, base + 2, brk))
            tris.append((base, base + 2, base + 1, 0))
        meshes.append((ai, verts, tris, shift))
    return meshes


def pack():
    chars = sorted({ch for text, *_ in RUNS for ch in text if ch != " "})
    font = ImageFont.truetype(FONT, EM * FINE)
    dist_imgs, pens, crops = {}, {}, {}
    for ch in chars:
        mask, pen = fine_mask(font, ch)
        d = distance_picture(mask)
        dist_imgs[ch] = d
        pens[ch] = pen
        crops[ch] = crop_box(d, 48)

    # Pack 4 glyphs per 64x64 I8 atlas
    n_atlases = (len(chars) + 3) // 4
    atlases = [np.zeros((64, 64), dtype=np.uint8) for _ in range(n_atlases)]
    glyph_slot = {}
    for i, ch in enumerate(chars):
        ai = i // 4
        qx = (i & 1)
        qy = (i >> 1) & 1
        atlases[ai][qy * CELL:(qy + 1) * CELL, qx * CELL:(qx + 1) * CELL] = dist_imgs[ch]
        glyph_slot[ch] = (ai, qx, qy)

    runs_meshes = [build_run(font, text, center, u, v, cap_h, shift, unit, glyph_slot, pens, crops)
                   for text, center, u, v, cap_h, shift, unit in RUNS]

    header = b"ASDF" + struct.pack(">3I", n_atlases, len(RUNS), 0)
    tex_blob = b"".join(a.tobytes() for a in atlases)
    mesh_blobs = []
    for rm in runs_meshes:
        mb = bytearray()
        for ai, verts, tris, sh in rm:
            mb += struct.pack(">4I", ai, len(verts), len(tris), sh)
            for p, st, col, nb in verts:
                mb += struct.pack(">5h3B3b", *p, *st, *col, *nb)
            for t in tris:
                mb += struct.pack(">4H", *t)
        mesh_blobs.append(bytes(mb))

    table_off = len(header) + len(tex_blob)
    off = table_off + len(RUNS) * 16
    table = bytearray()
    for rm, mb in zip(runs_meshes, mesh_blobs):
        table += struct.pack(">4I", len(rm), off, 0, 0)
        off += len(mb)

    return header + tex_blob + bytes(table) + b"".join(mesh_blobs), n_atlases, len(chars), [len(rm) for rm in runs_meshes]


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    os.makedirs(sys.argv[1], exist_ok=True)
    data, na, ng, counts = pack()
    path = os.path.join(sys.argv[1], "ab_sdf.bin")
    open(path, "wb").write(data)
    print("the distance-field inscriptions: %d glyphs in %d atlases, run meshes %s, %d bytes" % (ng, na, counts, len(data)))


if __name__ == "__main__":
    main()

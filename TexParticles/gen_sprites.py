#!/usr/bin/env python3
"""gen_sprites.py - Generate 4 KB TMEM-resident sprite sheets (64x32 IA16 & 64x32 RGBA16,
8 x 16x16 sprites each) plus 32x32 RGBA16 3D temple textures for TexParticles.z64.
"""
import math
import os
import numpy as np
from PIL import Image, ImageDraw

OUT_DIR = os.path.dirname(os.path.abspath(__file__))


def save_ia16(sheet_i, sheet_a, out_bin, out_png):
    """Save 64x32 big-endian N64 IA16 (byte 0 = Intensity 0..255, byte 1 = Alpha 0..255)."""
    h, w = sheet_i.shape
    assert (w, h) == (64, 32)
    packed = ((sheet_i.astype(np.uint16) << 8) | sheet_a.astype(np.uint16)).astype(">u2")
    with open(out_bin, "wb") as f:
        f.write(packed.tobytes())
    rgba = np.stack([sheet_i, sheet_i, sheet_i, sheet_a], axis=-1).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").resize((256, 128), Image.Resampling.NEAREST).save(out_png)


def save_rgba16(img_rgba, out_bin, out_png):
    """Save big-endian N64 RGBA5551 (alpha > 127 -> bit 0 = 1, else 0)."""
    arr = np.asarray(img_rgba.convert("RGBA"), dtype=np.uint16)
    r5 = (arr[:, :, 0] >> 3) & 31
    g5 = (arr[:, :, 1] >> 3) & 31
    b5 = (arr[:, :, 2] >> 3) & 31
    a1 = (arr[:, :, 3] >= 128).astype(np.uint16)
    px = (r5 << 11) | (g5 << 6) | (b5 << 1) | a1
    with open(out_bin, "wb") as f:
        f.write(px.astype(">u2").tobytes())
    img_rgba.resize((img_rgba.width * 4, img_rgba.height * 4), Image.Resampling.NEAREST).save(out_png)


def gen_sprites_ia16():
    """64x32 IA16 (8 x 16x16 smooth 256-level alpha sprites):
      Row 0 (0..3): 4-frame animated flickering Fire / Plasma tongues
      Row 1 (4..7): Starburst spark, Wispy nebula/smoke, Radiant orb, Magic ring
    """
    si = np.zeros((32, 64), dtype=np.uint8)
    sa = np.zeros((32, 64), dtype=np.uint8)
    yy, xx = np.mgrid[0:16, 0:16].astype(np.float32)
    # Tightly fill the 14x14 interior (xx,yy in 1..14) with a strict 1px zero-alpha border
    # so bilinear filtering never bleeds across adjacent tiles while cutting RDP overdraw ~33%!
    nx = (xx - 7.5) / 6.4
    ny = (yy - 7.5) / 6.4
    r = np.sqrt(nx * nx + ny * ny)
    ang = np.arctan2(ny, nx)
    border = ((xx >= 1) & (xx <= 14) & (yy >= 1) & (yy <= 14)).astype(np.float32)

    # Tiles 0..3: 4-frame animated flickering flame / plasma tongues
    for f in range(4):
        phase = f * (math.pi * 0.5)
        wobble = 0.20 * np.sin(ny * 3.8 + phase) + 0.12 * np.cos(ang * 3.0 - phase)
        # Tear-drop flame silhouette: wider at bottom, flickering tip at top
        fx = (nx - wobble * (0.6 - ny * 0.5)) * (1.02 + 0.42 * np.clip(-ny, 0.0, 1.0))
        fy = (ny - 0.08) * 0.94
        fr = np.sqrt(fx * fx + fy * fy)
        turbulence = 0.85 + 0.25 * np.sin(nx * 5.0 + phase) * np.cos(ny * 4.0 - phase)
        alpha = np.clip((1.0 - fr) * 1.38 * turbulence, 0.0, 1.0) ** 1.30
        core = np.clip(1.0 - fr * 1.12, 0.0, 1.0)
        inten = np.clip(0.58 + 0.52 * core + 0.15 * turbulence, 0.0, 1.0)
        alpha *= border
        si[0:16, f * 16:(f + 1) * 16] = (inten * 255).astype(np.uint8)
        sa[0:16, f * 16:(f + 1) * 16] = (alpha * 255).astype(np.uint8)

    edge = border

    # Tile 4 (row 1, col 0): Crisp 4-point starburst spark + soft halo
    cross = np.exp(-np.abs(nx) * 7.2) * np.exp(-np.abs(ny) * 1.9) + np.exp(-np.abs(ny) * 7.2) * np.exp(-np.abs(nx) * 1.9)
    diag = 0.48 * np.exp(-np.abs(nx - ny) * 6.2) * np.exp(-r * 2.2) + 0.48 * np.exp(-np.abs(nx + ny) * 6.2) * np.exp(-r * 2.2)
    halo = np.clip(1.0 - r, 0.0, 1.0) ** 1.85
    a4 = np.clip(cross * 0.98 + diag + halo * 0.88, 0.0, 1.0) * edge
    i4 = np.clip(0.72 + 0.38 * (cross + halo), 0.0, 1.0)
    si[16:32, 0:16] = (i4 * 255).astype(np.uint8)
    sa[16:32, 0:16] = (a4 * 255).astype(np.uint8)

    # Tile 5 (row 1, col 1): Soft wispy nebula / smoke cloud (3 overlapping puffs)
    p1 = np.clip(1.0 - np.sqrt((nx + 0.18) ** 2 + (ny + 0.12) ** 2) * 1.08, 0.0, 1.0)
    p2 = np.clip(1.0 - np.sqrt((nx - 0.22) ** 2 + (ny - 0.08) ** 2) * 1.15, 0.0, 1.0)
    p3 = np.clip(1.0 - np.sqrt((nx - 0.04) ** 2 + (ny + 0.22) ** 2) * 1.20, 0.0, 1.0)
    swirl = 0.82 + 0.20 * np.sin(ang * 2.0 + r * 4.5)
    a5 = np.clip((p1 + p2 + p3) * 0.68 * swirl, 0.0, 1.0) ** 1.15 * edge
    i5 = np.clip(0.62 + 0.44 * np.clip(1.0 - r * 0.85, 0.0, 1.0), 0.0, 1.0)
    si[16:32, 16:32] = (i5 * 255).astype(np.uint8)
    sa[16:32, 16:32] = (a5 * 255).astype(np.uint8)

    # Tile 6 (row 1, col 2): Radiant plasma orb / ember glow
    a6 = (np.clip(1.0 - r, 0.0, 1.0) ** 1.65) * edge
    i6 = np.clip(0.54 + 0.62 * np.exp(-r * r * 3.5), 0.0, 1.0)
    si[16:32, 32:48] = (i6 * 255).astype(np.uint8)
    sa[16:32, 32:48] = (a6 * 255).astype(np.uint8)

    # Tile 7 (row 1, col 3): Luminous magic energy ring + core spark
    ring = np.exp(-((r - 0.68) * 6.2) ** 2)
    core7 = np.exp(-(r * 4.0) ** 2) * 0.78
    a7 = np.clip(ring + core7, 0.0, 1.0) * edge
    i7 = np.clip(0.76 + 0.34 * (ring + core7), 0.0, 1.0)
    si[16:32, 48:64] = (i7 * 255).astype(np.uint8)
    sa[16:32, 48:64] = (a7 * 255).astype(np.uint8)

    save_ia16(si, sa, os.path.join(OUT_DIR, "sprites_ia16.bin"), os.path.join(OUT_DIR, "_preview_ia16.png"))


def gen_sprites_rgba16():
    """64x32 RGBA16 (8 x 16x16 full-color sprites with crisp alpha cutout)."""
    sheet = Image.new("RGBA", (64, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(sheet)

    def draw_gem(ox, oy, c_hi, c_mid, c_lo):
        d.polygon([(ox + 7, oy + 1), (ox + 14, oy + 7), (ox + 7, oy + 14), (ox + 1, oy + 7)], fill=c_mid, outline=c_hi)
        d.polygon([(ox + 7, oy + 2), (ox + 12, oy + 7), (ox + 7, oy + 7)], fill=c_hi)
        d.polygon([(ox + 7, oy + 8), (ox + 13, oy + 8), (ox + 7, oy + 13)], fill=c_lo)
        d.rectangle([ox + 5, oy + 4, ox + 8, oy + 6], fill=(255, 255, 255, 255))

    def draw_star(ox, oy, c_hi, c_mid, c_core):
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rad = 6.9 if (i % 2 == 0) else 3.0
            pts.append((ox + 7.5 + rad * math.cos(a), oy + 7.5 + rad * math.sin(a)))
        d.polygon(pts, fill=c_mid, outline=c_hi)
        d.ellipse([ox + 5, oy + 5, ox + 10, oy + 10], fill=c_core)

    def draw_orb(ox, oy, c_out, c_mid, c_core):
        d.ellipse([ox + 1, oy + 1, ox + 14, oy + 14], fill=c_out)
        d.ellipse([ox + 3, oy + 3, ox + 12, oy + 12], fill=c_mid)
        d.ellipse([ox + 5, oy + 5, ox + 10, oy + 10], fill=c_core)

    # Row 0: Emerald shard, Sapphire diamond, Golden star, Fiery meteor
    draw_gem(0, 0, (150, 255, 200, 255), (30, 220, 120, 255), (10, 110, 65, 255))
    draw_gem(16, 0, (165, 235, 255, 255), (45, 140, 255, 255), (18, 55, 165, 255))
    draw_star(32, 0, (255, 248, 170, 255), (255, 195, 45, 255), (255, 255, 235, 255))
    draw_orb(48, 0, (230, 65, 15, 255), (255, 175, 35, 255), (255, 255, 210, 255))

    # Row 1: Ruby diamond, Cyan electric star, Magenta crystal orb, Solar flare
    draw_gem(0, 16, (255, 170, 195, 255), (245, 45, 95, 255), (135, 15, 45, 255))
    draw_star(16, 16, (190, 255, 255, 255), (40, 225, 255, 255), (255, 255, 255, 255))
    draw_orb(32, 16, (185, 45, 245, 255), (240, 115, 255, 255), (255, 235, 255, 255))
    draw_star(48, 16, (255, 235, 140, 255), (255, 120, 30, 255), (255, 255, 255, 255))

    save_rgba16(sheet, os.path.join(OUT_DIR, "sprites_rgba16.bin"), os.path.join(OUT_DIR, "_preview_rgba16.png"))


def gen_temple_textures():
    """32x32 RGBA16 dark ornate sanctuary floor, carved masonry, and glowing crystal."""
    # Floor: dark slate tile with subtle cyan/gold inlay so additive particles pop!
    fl = Image.new("RGBA", (32, 32), (18, 22, 34, 255))
    d = ImageDraw.Draw(fl)
    d.rectangle([0, 0, 31, 31], outline=(58, 74, 108, 255))
    d.rectangle([2, 2, 29, 29], fill=(24, 30, 46, 255), outline=(92, 78, 42, 255))
    d.polygon([(16, 5), (26, 16), (16, 26), (5, 16)], fill=(20, 32, 54, 255), outline=(45, 110, 140, 255))
    d.ellipse([12, 12, 19, 19], fill=(32, 48, 72, 255), outline=(145, 118, 56, 255))
    save_rgba16(fl, os.path.join(OUT_DIR, "tex_floor.bin"), os.path.join(OUT_DIR, "_preview_floor.png"))

    # Stone masonry: carved dark temple blocks with warm gold trim band
    st = Image.new("RGBA", (32, 32), (46, 50, 62, 255))
    d = ImageDraw.Draw(st)
    for row in range(0, 32, 8):
        d.line([0, row, 31, row], fill=(24, 26, 36, 255))
        off = 8 if (row // 8) % 2 else 0
        for col in range(off, 32, 16):
            d.line([col, row, col, row + 7], fill=(24, 26, 36, 255))
    d.rectangle([0, 12, 31, 19], fill=(34, 38, 54, 255))
    d.line([0, 12, 31, 12], fill=(175, 140, 64, 255))
    d.line([0, 19, 31, 19], fill=(175, 140, 64, 255))
    for gx in (4, 12, 20, 28):
        d.polygon([(gx, 13), (gx + 2, 15), (gx, 18), (gx - 2, 15)], fill=(55, 165, 205, 255))
    save_rgba16(st, os.path.join(OUT_DIR, "tex_stone.bin"), os.path.join(OUT_DIR, "_preview_stone.png"))

    # Crystal obelisk: faceted glowing cyan/gold prism
    cr = Image.new("RGBA", (32, 32), (24, 85, 135, 255))
    d = ImageDraw.Draw(cr)
    d.polygon([(16, 1), (30, 16), (16, 30), (1, 16)], fill=(45, 165, 225, 255), outline=(235, 205, 110, 255))
    d.polygon([(16, 6), (25, 16), (16, 25), (6, 16)], fill=(125, 235, 255, 255))
    d.ellipse([12, 12, 19, 19], fill=(235, 255, 255, 255))
    save_rgba16(cr, os.path.join(OUT_DIR, "tex_crystal.bin"), os.path.join(OUT_DIR, "_preview_crystal.png"))


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    gen_sprites_ia16()
    gen_sprites_rgba16()
    gen_temple_textures()
    for name in ("sprites_ia16.bin", "sprites_rgba16.bin", "tex_floor.bin", "tex_stone.bin", "tex_crystal.bin"):
        p = os.path.join(OUT_DIR, name)
        print(f"generated {name}: {os.path.getsize(p)} B")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""gen_textures.py - Generate 4 rich 256x256 RGBA16 textures (128 KB each = 32x N64 TMEM!)
plus their matching 32x32 downsampled twins (2 KB each, fits in 4 KB N64 TMEM)
for the LibPureMetal64 High-Res Deferred Textures demo.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
LATO_TTF = os.path.join(OUT_DIR, "Lato-Regular.ttf")


def load_font(size):
    if os.path.exists(LATO_TTF):
        return ImageFont.truetype(LATO_TTF, size)
    return ImageFont.load_default()


def save_rgba5551(img_rgb, out_256_bin, out_32_bin, out_preview_png=None):
    """Save 256x256 and 32x32 big-endian N64 RGBA5551 binary files."""
    # Gently balance floor/masonry brightness (0.84x) so foreground hero relics pop with 0 runtime shading ops!
    if out_256_bin.endswith(("tex3_mosaic_256.bin", "tex4_masonry_256.bin")):
        img_rgb = Image.fromarray(np.clip(np.asarray(img_rgb, dtype=np.float32) * 0.84, 0, 255).astype(np.uint8), "RGB")
    for img, path in (
        (img_rgb.resize((256, 256), Image.Resampling.LANCZOS), out_256_bin),
        (img_rgb.resize((32, 32), Image.Resampling.BOX), out_32_bin),
    ):
        arr = np.asarray(img.convert("RGB"), dtype=np.uint16)
        r5 = (arr[:, :, 0] >> 3) & 31
        g5 = (arr[:, :, 1] >> 3) & 31
        b5 = (arr[:, :, 2] >> 3) & 31
        px = (r5 << 11) | (g5 << 6) | (b5 << 1) | 1
        with open(path, "wb") as f:
            f.write(px.astype(">u2").tobytes())
    if out_preview_png:
        img_rgb.save(out_preview_png)


def make_noise(h, w, seed, amp):
    rng = np.random.default_rng(seed)
    return rng.integers(-amp, amp + 1, size=(h, w, 1), dtype=np.int16)


def gen_tex1_relic():
    """256x256 Ornate Obsidian & Gold Relic Tablet with crisp N64/LibPureMetal64 engraving."""
    w = h = 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = (xx - 128.0) / 128.0
    dy = (yy - 128.0) / 128.0
    rad = np.sqrt(dx * dx + dy * dy)

    # Rich dark obsidian stone base with subtle radial bevel & fine stone grain
    base_r = np.clip(28.0 + 18.0 * (1.0 - rad) + 6.0 * np.sin(xx * 0.14 + np.sin(yy * 0.08) * 2.0), 10, 80)
    base_g = np.clip(34.0 + 22.0 * (1.0 - rad) + 6.0 * np.sin(xx * 0.14 + np.sin(yy * 0.08) * 2.0), 14, 92)
    base_b = np.clip(54.0 + 34.0 * (1.0 - rad) + 8.0 * np.cos(yy * 0.12 - xx * 0.05), 22, 128)
    arr = np.stack([base_r, base_g, base_b], axis=-1).astype(np.int16)
    arr = np.clip(arr + make_noise(h, w, 101, 6), 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, "RGB")
    d = ImageDraw.Draw(img)

    # Outer ornate double gold filigree frame + bevel
    d.rectangle([2, 2, 253, 253], outline=(235, 190, 80), width=4)
    d.rectangle([8, 8, 247, 247], outline=(95, 72, 28), width=2)
    d.rectangle([12, 12, 243, 243], outline=(248, 212, 112), width=2)
    d.rectangle([18, 18, 237, 237], outline=(58, 160, 225), width=1)

    # Fine decorative tick pattern along border
    for i in range(24, 236, 12):
        d.rectangle([i, 5, i + 4, 9], fill=(255, 228, 140))
        d.rectangle([i, 246, i + 4, 250], fill=(255, 228, 140))
        d.rectangle([5, i, 9, i + 4], fill=(255, 228, 140))
        d.rectangle([246, i, 250, i + 4], fill=(255, 228, 140))

    # 4 Corner sapphire/gold rivets
    for cx, cy in ((20, 20), (235, 20), (20, 235), (235, 235)):
        d.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], fill=(225, 178, 65), outline=(255, 235, 160), width=2)
        d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(60, 220, 255), outline=(180, 248, 255), width=1)

    # Central glowing astrolabe / sapphire compass rose emblem
    cx, cy = 128, 124
    for r, col in ((64, (220, 178, 72)), (58, (70, 195, 245)), (44, (240, 204, 108)), (26, (90, 225, 255))):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=2)
    for k in range(24):
        ang = k * (math.pi / 12.0)
        r0 = 44 if (k % 2 == 0) else 50
        r1 = 62
        d.line([cx + r0 * math.cos(ang), cy + r0 * math.sin(ang),
                cx + r1 * math.cos(ang), cy + r1 * math.sin(ang)],
               fill=(250, 218, 125) if (k % 3 == 0) else (110, 215, 255), width=2 if (k % 3 == 0) else 1)

    # 8-point inlaid cyan/gold star inside medallion
    pts = []
    for k in range(16):
        ang = k * (math.pi / 8.0) - math.pi / 2.0
        r = 42 if (k % 2 == 0) else 16
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    d.polygon(pts, fill=(32, 130, 195), outline=(255, 228, 130))
    d.ellipse([cx - 14, cy - 14, cx + 14, cy + 14], fill=(120, 245, 255), outline=(255, 255, 255), width=2)
    d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=(255, 252, 225))

    # Razor-sharp engraved text banners (completely unreadable at 32x32, razor crisp at 256x256!)
    f_big = load_font(22)
    f_med = load_font(16)
    f_sm = load_font(13)

    d.rectangle([34, 24, 222, 52], fill=(16, 22, 42), outline=(245, 205, 95), width=2)
    d.text((52, 26), "NINTENDO 64", fill=(255, 236, 162), font=f_big)

    d.rectangle([26, 192, 230, 216], fill=(14, 22, 40), outline=(85, 225, 255), width=2)
    d.text((40, 194), "256x256 RGBA16", fill=(135, 248, 255), font=f_med)

    d.rectangle([34, 220, 222, 238], fill=(18, 24, 42), outline=(220, 178, 72), width=1)
    d.text((46, 221), "128KB  |  32x TMEM", fill=(250, 220, 130), font=f_sm)
    return img


def gen_tex2_pcb():
    """256x256 High-Detail VR4300/RCP Circuit Board & Brushed Titanium Panel."""
    w = h = 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Deep emerald PCB solder mask with subtle fiberglass weave
    weave = ((np.sin(xx * 1.2) * np.sin(yy * 1.2)) * 5.0)
    r = np.clip(12.0 + weave, 4, 34)
    g = np.clip(62.0 + weave * 1.5 + 8.0 * np.sin(yy * 0.04), 38, 92)
    b = np.clip(56.0 + weave * 1.2, 34, 82)
    arr = np.stack([r, g, b], axis=-1).astype(np.int16)
    arr = np.clip(arr + make_noise(h, w, 202, 4), 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, "RGB")
    d = ImageDraw.Draw(img)

    # Diagonal hazard stripes top & bottom edge
    for x in range(-32, 288, 16):
        d.polygon([(x, 0), (x + 8, 0), (x - 4, 14), (x - 12, 14)], fill=(240, 192, 30))
        d.polygon([(x + 8, 0), (x + 16, 0), (x + 4, 14), (x - 4, 14)], fill=(24, 24, 28))
        d.polygon([(x, 242), (x + 8, 242), (x - 4, 256), (x - 12, 256)], fill=(240, 192, 30))
        d.polygon([(x + 8, 242), (x + 16, 242), (x + 4, 256), (x - 4, 256)], fill=(24, 24, 28))
    d.line([0, 14, 255, 14], fill=(220, 225, 235), width=2)
    d.line([0, 241, 255, 241], fill=(220, 225, 235), width=2)

    # Fine gold PCB traces & vias radiating from center IC
    gold = (225, 185, 70)
    copper = (90, 190, 155)
    for idx in range(10):
        off = 80 + idx * 10
        d.line([off, 22, off, 72], fill=gold if idx % 2 == 0 else copper, width=2)
        d.line([off, 184, off, 234], fill=gold if idx % 2 == 0 else copper, width=2)
        d.ellipse([off - 3, 22, off + 3, 28], fill=(255, 225, 120), outline=(40, 30, 10))
        d.ellipse([off - 3, 228, off + 3, 234], fill=(255, 225, 120), outline=(40, 30, 10))

        d.line([14, off, 66, off], fill=gold if idx % 2 == 1 else copper, width=2)
        d.line([190, off, 242, off], fill=gold if idx % 2 == 1 else copper, width=2)
        d.ellipse([14, off - 3, 20, off + 3], fill=(255, 225, 120), outline=(40, 30, 10))
        d.ellipse([236, off - 3, 242, off + 3], fill=(255, 225, 120), outline=(40, 30, 10))

    # Diagonal bus traces in corners
    for k in range(5):
        s = k * 8
        d.line([18 + s, 26, 62, 70 - s], fill=(165, 225, 185), width=2)
        d.line([238 - s, 26, 194, 70 - s], fill=(165, 225, 185), width=2)
        d.line([18 + s, 230, 62, 186 + s], fill=(165, 225, 185), width=2)
        d.line([238 - s, 230, 194, 186 + s], fill=(165, 225, 185), width=2)

    # Central VR4300 + RCP silicon package with silver gull-wing pins
    for p in range(74, 182, 8):
        d.rectangle([p, 64, p + 4, 74], fill=(210, 220, 230))
        d.rectangle([p, 182, p + 4, 192], fill=(210, 220, 230))
        d.rectangle([60, p, 70, p + 4], fill=(210, 220, 230))
        d.rectangle([186, p, 196, p + 4], fill=(210, 220, 230))

    d.rectangle([68, 72, 188, 184], fill=(32, 36, 46), outline=(185, 198, 215), width=3)
    d.rectangle([74, 78, 182, 178], fill=(22, 26, 36), outline=(72, 225, 255), width=1)
    d.ellipse([78, 82, 86, 90], fill=(245, 215, 95))

    f_hi = load_font(20)
    f_md = load_font(14)
    f_xs = load_font(11)
    d.text((88, 86), "VR4300", fill=(245, 250, 255), font=f_hi)
    d.text((79, 112), "93.75MHz CPU", fill=(100, 240, 255), font=load_font(13))
    d.text((82, 132), "RCP 62.5MHz", fill=(255, 210, 95), font=load_font(13))
    d.text((82, 154), "NO 4KB TMEM!", fill=(120, 255, 165), font=f_xs)

    # Silkscreen corner annotations (cleanly tucked into corners away from diagonal bus traces)
    d.text((8, 17), "U1-MIPS", fill=(235, 245, 235), font=f_xs)
    d.text((206, 17), "REV 64", fill=(235, 245, 235), font=f_xs)
    d.text((8, 227), "UV-DEFER", fill=(235, 245, 235), font=f_xs)
    d.text((200, 227), "RDRAM8", fill=(235, 245, 235), font=f_xs)
    return img


def gen_tex3_mosaic():
    """256x256 Ornate Cathedral Marble & Stained-Glass Rose Mosaic Floor Tile."""
    w = h = 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = xx - 128.0
    dy = yy - 128.0
    rad = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)

    # Veined dark slate-marble background
    vein = np.abs(np.sin((xx * 0.045 + yy * 0.032) + np.sin(xx * 0.09 - yy * 0.06) * 1.8))
    vein = np.power(1.0 - vein, 6.0)
    r = np.clip(32.0 + vein * 95.0, 16, 170)
    g = np.clip(40.0 + vein * 110.0, 20, 185)
    b = np.clip(64.0 + vein * 130.0, 32, 220)

    # Radial stained-glass petal mosaic inside r < 104
    sec16 = np.floor((ang + math.pi) / (2.0 * math.pi / 16.0)).astype(np.int32)
    ring = np.floor(rad / 24.0).astype(np.int32)
    palette = np.array([
        [35, 130, 220],   # cobalt
        [30, 195, 190],   # turquoise
        [175, 65, 215],   # amethyst
        [235, 185, 60],   # gold
        [220, 65, 115],   # ruby
        [55, 195, 125],   # emerald
    ], dtype=np.float32)
    idx = (sec16 + ring * 2) % len(palette)
    inside = (rad > 16.0) & (rad < 104.0)
    shimmer = 0.82 + 0.28 * np.cos((rad % 24.0 - 12.0) * 0.22)
    r = np.where(inside, palette[idx, 0] * shimmer, r)
    g = np.where(inside, palette[idx, 1] * shimmer, g)
    b = np.where(inside, palette[idx, 2] * shimmer, b)

    # Crisp black leaded-glass seams & concentric rings
    ang_mod = np.abs(((ang + math.pi) % (2.0 * math.pi / 16.0)) - (math.pi / 16.0))
    spoke = inside & (ang_mod * rad < 1.35)
    circ = (np.abs((rad % 24.0) - 0.0) < 1.5) & (rad >= 14.0) & (rad <= 106.0)
    lead = spoke | circ
    r = np.where(lead, 14.0, r)
    g = np.where(lead, 16.0, g)
    b = np.where(lead, 24.0, b)

    arr = np.stack([r, g, b], axis=-1).astype(np.int16)
    arr = np.clip(arr + make_noise(h, w, 303, 5), 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, "RGB")
    d = ImageDraw.Draw(img)

    # Ornate gold tile border & checkered inlays
    d.rectangle([0, 0, 255, 255], outline=(230, 190, 85), width=5)
    d.rectangle([8, 8, 247, 247], outline=(22, 26, 40), width=3)
    d.rectangle([12, 12, 243, 243], outline=(110, 215, 245), width=2)
    for k in range(16, 240, 16):
        c = (245, 210, 105) if ((k // 16) % 2 == 0) else (45, 160, 215)
        d.rectangle([k, 4, k + 10, 8], fill=c)
        d.rectangle([k, 247, k + 10, 251], fill=c)
        d.rectangle([4, k, 8, k + 10], fill=c)
        d.rectangle([247, k, 251, k + 10], fill=c)

    # Central gold sunburst
    d.ellipse([112, 112, 144, 144], fill=(248, 212, 95), outline=(20, 22, 32), width=2)
    d.ellipse([120, 120, 136, 136], fill=(115, 242, 255), outline=(255, 255, 255), width=1)
    return img


def gen_tex4_masonry():
    """256x256 Carved Temple Masonry & Inlaid Geometric Frieze for Gallery Columns."""
    w = h = 256
    arr = np.zeros((h, w, 3), dtype=np.int16)
    rng = np.random.default_rng(404)

    # Staggered carved sandstone/slate blocks with fine chisel grain
    rows = 8
    rh = h // rows
    for ry in range(rows):
        y0, y1 = ry * rh, (ry + 1) * rh
        off = (ry % 2) * 32
        for bx in range(-1, 5):
            x0 = max(0, bx * 64 + off)
            x1 = min(w, (bx + 1) * 64 + off)
            if x1 <= x0:
                continue
            tone = int(rng.integers(-14, 15))
            arr[y0:y1, x0:x1, 0] = 112 + tone
            arr[y0:y1, x0:x1, 1] = 118 + tone
            arr[y0:y1, x0:x1, 2] = 142 + tone
            # Top/left light bevel, bottom/right shadow bevel
            arr[y0:min(y0 + 3, y1), x0:x1] += 26
            arr[max(y1 - 3, y0):y1, x0:x1] -= 30
            arr[y0:y1, x0:min(x0 + 3, x1)] += 18
            arr[y0:y1, max(x1 - 3, x0):x1] -= 26
            # Dark mortar line
            arr[y0:y0 + 2, x0:x1] = [26, 30, 42]
            arr[y0:y1, x0:x0 + 2] = [26, 30, 42]

    arr = np.clip(arr + make_noise(h, w, 405, 9), 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, "RGB")
    d = ImageDraw.Draw(img)

    # Ornate turquoise & gold carved temple frieze band across top & middle
    for y_band in (32, 192):
        d.rectangle([0, y_band, 255, y_band + 32], fill=(26, 34, 58))
        d.line([0, y_band, 255, y_band], fill=(245, 206, 95), width=3)
        d.line([0, y_band + 32, 255, y_band + 32], fill=(245, 206, 95), width=3)
        for gx in range(0, 256, 32):
            d.polygon([(gx + 16, y_band + 5), (gx + 27, y_band + 16),
                       (gx + 16, y_band + 27), (gx + 5, y_band + 16)],
                      fill=(55, 215, 240), outline=(255, 232, 138))
            d.rectangle([gx + 13, y_band + 13, gx + 19, y_band + 19], fill=(255, 245, 195))

    # Engraved pillar nameplate
    f_lbl = load_font(15)
    d.rectangle([42, 106, 214, 150], fill=(22, 28, 48), outline=(235, 192, 82), width=2)
    d.text((54, 110), "HIGH-RES GALLERY", fill=(250, 224, 130), font=f_lbl)
    d.text((66, 130), "256x256 DEFERRED", fill=(105, 238, 255), font=load_font(13))
    return img


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    specs = [
        ("tex1_relic", gen_tex1_relic),
        ("tex2_pcb", gen_tex2_pcb),
        ("tex3_mosaic", gen_tex3_mosaic),
        ("tex4_masonry", gen_tex4_masonry),
    ]
    for name, fn in specs:
        img = fn()
        b256 = os.path.join(OUT_DIR, name + "_256.bin")
        b32 = os.path.join(OUT_DIR, name + "_32.bin")
        prev = os.path.join(OUT_DIR, "_preview_" + name + ".png")
        save_rgba5551(img, b256, b32, prev)
        print(f"generated {name}: 256x256={os.path.getsize(b256)}B, 32x32={os.path.getsize(b32)}B")


if __name__ == "__main__":
    main()

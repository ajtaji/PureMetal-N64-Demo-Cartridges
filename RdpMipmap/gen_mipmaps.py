"""Generate real N64 6-level mipmap pyramids (32..1) + 128x128 4KB TMEM Mega-Texture tiles."""
import math
import os
import struct
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
LATO_TTF = os.path.normpath(os.path.join(OUT_DIR, "..", "PureMetalDemo", "Lato-Regular.ttf"))

# Fixed 8-byte-aligned byte offsets inside each mipmap pyramid blob:
#   L0 (32x32): 2048 B @ 0
#   L1 (16x16):  512 B @ 2048
#   L2 ( 8x 8):  128 B @ 2560
#   L3 ( 4x 4):   32 B @ 2688
#   L4 ( 2x 2):    8 B @ 2720
#   L5 ( 1x 1):    8 B @ 2728 (padded to 8 B!) -> total = 2736 B!
def pack_rgba16(img):
    w, h = img.size
    buf = bytearray(max(8, w * h * 2))
    px = img.load()
    idx = 0
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y][:3]
            v = ((r >> 3) << 11) | ((g >> 3) << 6) | ((b >> 3) << 1) | 1
            struct.pack_into(">H", buf, idx, v)
            idx += 2
    return bytes(buf)

def make_natural_checker_base():
    """High-frequency detailed checkerboard + golden circuit border (dramatic aliasing without mips!)."""
    img = Image.new("RGB", (32, 32))
    px = img.load()
    for y in range(32):
        for x in range(32):
            # Fine 4x4 high-contrast tiles inside 16x16 quadrants
            q = (x // 16) ^ (y // 16)
            sub = (x // 4) ^ (y // 4)
            lx = x % 16
            ly = y % 16
            border = (x == 0 or y == 0 or x == 31 or y == 31 or lx == 0 or ly == 0)
            diag = (abs(lx - ly) <= 1 or abs(lx + ly - 15) <= 1)
            if border:
                px[x, y] = (248, 206, 86)
            elif diag and q == 0:
                px[x, y] = (70, 235, 255)
            elif sub & 1:
                px[x, y] = (240, 244, 255) if q == 0 else (28, 42, 78)
            else:
                px[x, y] = (46, 84, 152) if q == 0 else (184, 198, 228)
    return img

def make_brick_wall_base():
    """Crisp high-frequency architectural stone & cyan neon trim for corridor walls."""
    img = Image.new("RGB", (32, 32))
    px = img.load()
    for y in range(32):
        for x in range(32):
            row = y // 4
            ox = (x + (row & 1) * 4) % 8
            oy = y % 4
            if y in (0, 1, 30, 31):
                px[x, y] = (68, 232, 255)
            elif y in (15, 16):
                px[x, y] = (245, 195, 76)
            elif ox == 0 or oy == 0:
                px[x, y] = (32, 38, 56)
            else:
                n = int(18 * math.sin(x * 1.1 + row * 2.3))
                c = 175 + n
                px[x, y] = (max(0, min(255, c)), max(0, min(255, c - 8)), max(0, min(255, c - 20)))
    return img

def save_natural_pyramid(base_img, out_name):
    blob = bytearray()
    cur = base_img
    for lvl in range(6):
        s = 32 >> lvl
        im = cur if s == 32 else base_img.resize((s, s), Image.Resampling.BOX)
        blob += pack_rgba16(im)
    out_path = os.path.join(OUT_DIR, out_name)
    with open(out_path, "wb") as f:
        f.write(blob)
    print(f"generated {out_name}: {len(blob)} B (6 mip levels 32..1)")

def save_color_coded_pyramid(out_name):
    """Color-coded mip levels so RDP trilinear LOD_FRAC blending is unmistakably visible!"""
    colors = [
        (40, 235, 255),   # LOD 0 (32x32): Electric Cyan
        (64, 245, 118),   # LOD 1 (16x16): Emerald Green
        (255, 218, 56),   # LOD 2 ( 8x 8): Solar Gold
        (255, 112, 42),   # LOD 3 ( 4x 4): Hot Orange
        (248, 56, 224),   # LOD 4 ( 2x 2): Neon Magenta
        (255, 255, 255),  # LOD 5 ( 1x 1): Pure White
    ]
    blob = bytearray()
    for lvl, col in enumerate(colors):
        s = 32 >> lvl
        im = Image.new("RGB", (s, s), col)
        px = im.load()
        if s >= 8:
            # Subtle dark grid lines on near levels so texel structure is crisp
            for y in range(s):
                for x in range(s):
                    if x == 0 or y == 0:
                        px[x, y] = (col[0] // 2, col[1] // 2, col[2] // 2)
                    elif ((x // max(1, s // 4)) ^ (y // max(1, s // 4))) & 1:
                        px[x, y] = (min(255, int(col[0] * 0.82)), min(255, int(col[1] * 0.82)), min(255, int(col[2] * 0.82)))
        blob += pack_rgba16(im)
    out_path = os.path.join(OUT_DIR, out_name)
    with open(out_path, "wb") as f:
        f.write(blob)
    print(f"generated {out_name}: {len(blob)} B (6 color-coded mip levels)")

def save_megatexture_128(out_name):
    """128x128 RGBA16 (32 KB = 8x TMEM!) celestial/N64 temple mural split into 16x 32x32 TMEM tiles."""
    img = Image.new("RGB", (128, 128), (16, 24, 52))
    draw = ImageDraw.Draw(img)
    px = img.load()

    # Rich radial astral sunburst & geometric mosaic background across all 128x128 texels
    for y in range(128):
        for x in range(128):
            dx = x - 63.5
            dy = y - 63.5
            r = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)
            rays = 0.5 + 0.5 * math.sin(ang * 12.0 + r * 0.14)
            rings = 0.5 + 0.5 * math.cos(r * 0.35)
            if r < 54:
                rr = int(32 + 120 * rays * (1.0 - r / 64.0) + 55 * rings)
                gg = int(52 + 145 * rings + 45 * rays)
                bb = int(115 + 125 * (1.0 - r / 72.0))
            else:
                chk = ((x // 8) ^ (y // 8)) & 1
                rr = 42 if chk else 20
                gg = 64 if chk else 32
                bb = 112 if chk else 62
            px[x, y] = (max(0, min(255, rr)), max(0, min(255, gg)), max(0, min(255, bb)))

    # Ornate concentric gold & cyan rings + compass star
    draw.rectangle([2, 2, 125, 125], outline=(248, 202, 76), width=3)
    draw.rectangle([7, 7, 120, 120], outline=(76, 238, 255), width=1)
    draw.ellipse([16, 16, 111, 111], outline=(252, 212, 92), width=3)
    draw.ellipse([26, 26, 101, 101], outline=(255, 92, 224), width=2)
    draw.ellipse([44, 44, 83, 83], fill=(22, 34, 72), outline=(88, 248, 255), width=2)

    # 8-point golden star inside center medallion
    pts = []
    for k in range(16):
        a = k * math.pi / 8.0 - math.pi / 2.0
        rad = 17.0 if (k % 2 == 0) else 7.5
        pts.append((63.5 + rad * math.cos(a), 63.5 + rad * math.sin(a)))
    draw.polygon(pts, fill=(255, 212, 82), outline=(255, 252, 210))

    # Crisp typography spanning across tile boundaries to prove seamless 4x4 TMEM mega-tiling!
    try:
        f_big = ImageFont.truetype(LATO_TTF, 15)
        f_sm = ImageFont.truetype(LATO_TTF, 10)
    except Exception:
        f_big = ImageFont.load_default()
        f_sm = f_big
    draw.text((15, 10), "128x128 MEGA", fill=(255, 240, 140), font=f_big)
    draw.text((16, 106), "16x 4KB TMEM", fill=(110, 248, 255), font=f_sm)

    # Slice into 16 sequential 32x32 tiles (4 cols x 4 rows, each 2,048 B -> 32,768 B total!)
    blob = bytearray()
    for ty in range(4):
        for tx in range(4):
            tile = img.crop((tx * 32, ty * 32, tx * 32 + 32, ty * 32 + 32))
            blob += pack_rgba16(tile)
    out_path = os.path.join(OUT_DIR, out_name)
    with open(out_path, "wb") as f:
        f.write(blob)
    print(f"generated {out_name}: {len(blob)} B (16 x 32x32 TMEM tiles = 128x128)")

def main():
    save_natural_pyramid(make_natural_checker_base(), "mip_floor.bin")
    save_natural_pyramid(make_brick_wall_base(), "mip_wall.bin")
    save_color_coded_pyramid("mip_debug.bin")
    save_megatexture_128("mega_tiles.bin")

if __name__ == "__main__":
    main()

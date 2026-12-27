"""Generate 32x32 RGBA16 procedural textures for CvgStencil (N64 Hardware Coverage Stencil Demo)."""
import math
import os
import struct
from PIL import Image

OUT_DIR = os.path.dirname(os.path.abspath(__file__))

def save_rgba16(img_rgb, name):
    w, h = img_rgb.size
    buf = bytearray(w * h * 2)
    px = img_rgb.load()
    idx = 0
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y][:3]
            v = ((r >> 3) << 11) | ((g >> 3) << 6) | ((b >> 3) << 1) | 1
            struct.pack_into(">H", buf, idx, v)
            idx += 2
    out_path = os.path.join(OUT_DIR, name)
    with open(out_path, "wb") as f:
        f.write(buf)
    print(f"generated {name}: {len(buf)} B")

def make_temple_floor():
    """Warm golden/ivory sandstone checkerboard with carved diamond inlays."""
    img = Image.new("RGB", (32, 32))
    px = img.load()
    for y in range(32):
        for x in range(32):
            bx = (x // 16) ^ (y // 16)
            lx = x % 16
            ly = y % 16
            edge = (lx == 0 or ly == 0 or lx == 15 or ly == 15)
            d = abs(lx - 7.5) + abs(ly - 7.5)
            noise = int(8 * math.sin(x * 0.9 + y * 0.6) * math.cos(y * 1.1))
            if edge:
                r, g, b = 110, 82, 46
            elif abs(d - 5.0) < 1.0:
                r, g, b = 235, 192, 92
            elif bx == 0:
                r, g, b = 212 + noise, 178 + noise, 126 + noise
            else:
                r, g, b = 138 + noise, 98 + noise, 66 + noise
            px[x, y] = (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))
    return img

def make_temple_stone():
    """Sunlit warm carved sandstone masonry with gold trim."""
    img = Image.new("RGB", (32, 32))
    px = img.load()
    for y in range(32):
        for x in range(32):
            row = y // 8
            ox = (x + (row % 2) * 8) % 16
            oy = y % 8
            mortar = (ox == 0 or oy == 0)
            n = int(10 * math.sin(x * 0.7 + row * 1.7) + 6 * math.cos(y * 1.3))
            if y in (1, 2, 29, 30):
                r, g, b = 232, 184, 76
            elif mortar:
                r, g, b = 96, 72, 48
            else:
                r, g, b = 198 + n, 162 + n, 118 + n
            px[x, y] = (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))
    return img

def make_cyber_grid():
    """Neon cyan/magenta alternate-dimension holographic grid."""
    img = Image.new("RGB", (32, 32))
    px = img.load()
    for y in range(32):
        for x in range(32):
            gx = x % 8
            gy = y % 8
            major = (x == 0 or y == 0 or x == 31 or y == 31)
            minor = (gx == 0 or gy == 0)
            cx = abs(x - 15.5)
            cy = abs(y - 15.5)
            ring = abs(math.hypot(cx, cy) - 9.5) < 1.3
            if major:
                r, g, b = 60, 250, 255
            elif ring:
                r, g, b = 255, 70, 225
            elif minor:
                r, g, b = 28, 130, 175
            else:
                v = int(16 + 10 * math.sin((x + y) * 0.4))
                r, g, b = v, v + 12, v + 38
            px[x, y] = (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))
    return img

def make_cyber_wall():
    """Holographic neon circuit matrix for alternate-dimension pillars."""
    img = Image.new("RGB", (32, 32))
    px = img.load()
    for y in range(32):
        for x in range(32):
            trace = ((x in (4, 15, 16, 27) and (y % 4 != 0)) or
                     (y in (6, 16, 25) and (x % 3 != 0)))
            node = ((x - 15.5) ** 2 + (y - 15.5) ** 2) < 18
            if node and (abs(x - 15.5) < 2.2 or abs(y - 15.5) < 2.2):
                r, g, b = 255, 100, 240
            elif trace:
                r, g, b = 50, 240, 255
            elif x == 0 or x == 31 or y == 0 or y == 31:
                r, g, b = 210, 60, 240
            else:
                r, g, b = 12, 22, 52
            px[x, y] = (r, g, b)
    return img

def main():
    save_rgba16(make_temple_floor(), "tex_temple_floor.bin")
    save_rgba16(make_temple_stone(), "tex_temple_stone.bin")
    save_rgba16(make_cyber_grid(), "tex_cyber_grid.bin")
    save_rgba16(make_cyber_wall(), "tex_cyber_wall.bin")

if __name__ == "__main__":
    main()

# cl_assets.py - draws the cloth demo's pictures: the flag, the silk, three banners, stone, sky, window glass (Python with Pillow)
#
#   python -I cl_assets.py <output folder> [--look <folder>]
#
# Writes cl_art.bin: one place of 4,096 bytes for each picture, in the order of PICTURES. A place holds the picture's palette (16
# colours of 16 bits, red 5 green 5 blue 5 and 1) at + 0 and its texels (4 bits each, the left one first) at + 64.
# --look writes each picture as a PNG too, to be looked at.
# A cloth's picture lies on its side: its left edge is the cloth's pinned edge (the flag's at the pole, a banner's at the rod).
import math, os, random, sys
from PIL import Image, ImageDraw, ImageFilter

PLACE = 4096
BIG = 8                                    # everything is drawn this much larger, then made small


def canvas(w, h, colour):
    im = Image.new("RGB", (w * BIG, h * BIG), colour)
    return im, ImageDraw.Draw(im)


def small(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def poly(d, pts, colour):
    d.polygon([(x * BIG, y * BIG) for x, y in pts], fill=colour)


def disc(d, x, y, r, colour):
    d.ellipse([(x - r) * BIG, (y - r) * BIG, (x + r) * BIG, (y + r) * BIG], fill=colour)


def rect(d, x0, y0, x1, y1, colour):
    d.rectangle([x0 * BIG, y0 * BIG, x1 * BIG - 1, y1 * BIG - 1], fill=colour)


def star(d, x, y, r, colour, points=5, inner=0.4, turn=-90.0):
    poly(d, [(x + (r if k % 2 == 0 else r * inner) * math.cos(math.radians(turn + k * 180.0 / points)),
              y + (r if k % 2 == 0 else r * inner) * math.sin(math.radians(turn + k * 180.0 / points)))
             for k in range(points * 2)], colour)


def flag():
    """80 x 64: a sun that rises over the sea, stars by the pole."""
    w, h = 80, 64
    im, d = canvas(w, h, (18, 46, 122))
    for k in range(18):                    # the sun's rays
        a = math.radians(180 + k * 10 + 2.5)
        b = math.radians(180 + k * 10 + 7.5)
        poly(d, [(48, 42), (48 + 70 * math.cos(a), 42 + 70 * math.sin(a)), (48 + 70 * math.cos(b), 42 + 70 * math.sin(b))], (34, 76, 168))
    disc(d, 48, 42, 17, (255, 246, 214))
    disc(d, 48, 42, 14.5, (250, 178, 32))
    for row, colour in enumerate(((236, 244, 250), (22, 104, 158), (236, 244, 250), (12, 66, 120))):
        y = 42 + row * 5.5
        pts = [(x / 2.0, y + 1.6 * math.sin(x / 2.0 * 0.52 + row * 1.7)) for x in range(0, 2 * w + 1)]
        poly(d, pts + [(w, h), (0, h)], colour)
    rect(d, 0, 0, 16, h, (196, 24, 38))
    rect(d, 16, 0, 17.6, h, (250, 214, 96))
    for k in range(4):
        star(d, 8, 9 + k * 15.3, 5.2, (255, 240, 200))
    rect(d, 0, 0, w, 1.2, (250, 214, 96))
    rect(d, 0, h - 1.2, w, h, (250, 214, 96))
    rect(d, w - 1.2, 0, w, h, (250, 214, 96))
    return small(im, w, h)


def silk():
    """80 x 64: crimson silk, a gold border, a medallion."""
    w, h = 80, 64
    im, d = canvas(w, h, (150, 14, 34))
    for y in range(9):                     # the ground's pattern
        for x in range(11):
            cx, cy = 8 * x + (4 if y % 2 else 0), 8 * y
            poly(d, [(cx - 2.6, cy), (cx, cy - 2.6), (cx + 2.6, cy), (cx, cy + 2.6)], (182, 28, 46))
    for m, c in ((0, (246, 204, 92)), (2, (120, 8, 26)), (4.5, (246, 204, 92)), (5.6, None)):
        if c:
            for a, b in (((m, m), (w - m, m + 1.4)), ((m, h - m - 1.4), (w - m, h - m)), ((m, m), (m + 1.4, h - m)), ((w - m - 1.4, m), (w - m, h - m))):
                rect(d, a[0], a[1], b[0], b[1], c)
    for k in range(12):                    # the medallion: twelve petals (wider than high: the cloth is square, its picture is not)
        a = math.radians(k * 30)
        x, y = 40 + 17.5 * math.cos(a), 32 + 14 * math.sin(a)
        disc(d, x, y, 4.2, (246, 204, 92))
        disc(d, x, y, 2.6, (20, 60, 110))
    d.ellipse([(40 - 15) * BIG, (32 - 12) * BIG, (40 + 15) * BIG, (32 + 12) * BIG], fill=(246, 204, 92))
    d.ellipse([(40 - 13) * BIG, (32 - 10.4) * BIG, (40 + 13) * BIG, (32 + 10.4) * BIG], fill=(20, 60, 110))
    star(d, 40, 32, 9.5, (250, 236, 190), 8, 0.5)
    for x, y in ((13, 12), (67, 12), (13, 52), (67, 52)):
        disc(d, x, y, 3.6, (246, 204, 92))
        disc(d, x, y, 1.8, (20, 60, 110))
    return small(im, w, h)


def banner(kind):
    """112 long x 64 across, drawn upright (64 x 112) and turned: its top is the picture's left edge."""
    w, h = 64, 112
    field, second, gold = (((22, 70, 58), (232, 226, 206), (240, 196, 80)), ((148, 20, 30), (240, 232, 214), (240, 196, 80)),
                           ((32, 40, 112), (206, 214, 234), (240, 196, 80)))[kind]
    im, d = canvas(w, h, field)
    dark = tuple(c * 3 // 4 for c in field)
    if kind == 0:                          # a tree
        for k in range(7):
            poly(d, [(0, k * 18 - 10), (32, k * 18 + 8), (64, k * 18 - 10), (64, k * 18 - 4), (32, k * 18 + 14), (0, k * 18 - 4)], dark)
        rect(d, 29.5, 52, 34.5, 82, second)
        for x, y, r in ((32, 36, 13), (20, 47, 9), (44, 47, 9), (32, 52, 9), (23, 33, 7), (41, 33, 7)):
            disc(d, x, y, r, second)
        for x, y in ((24, 40), (40, 40), (32, 30), (32, 47), (18, 49), (46, 49)):
            disc(d, x, y, 2.6, gold)
        poly(d, [(18, 88), (32, 80), (46, 88), (32, 85)], second)
    elif kind == 1:                        # a tower
        poly(d, [(0, 0), (32, 0), (32, 112), (0, 112)], dark)
        rect(d, 20, 44, 44, 82, second)
        rect(d, 16, 36, 48, 45, second)
        for k in range(4):
            rect(d, 16 + k * 8.9, 29, 21.3 + k * 8.9, 37, second)
        rect(d, 14, 81, 50, 87, second)
        d.pieslice([27 * BIG, 58 * BIG, 37 * BIG, 72 * BIG], 180, 360, fill=field)
        rect(d, 27, 65, 37, 82, field)
        for x in (25, 39):
            rect(d, x - 1, 49, x + 1, 56, field)
        star(d, 32, 18, 6.5, gold, 6, 0.5)
    else:                                  # a moon and stars
        for k in range(-8, 9):
            poly(d, [(k * 14, 0), (k * 14 + 6, 0), (k * 14 + 118, 112), (k * 14 + 112, 112)], dark)
        disc(d, 32, 48, 19, gold)
        disc(d, 38, 43, 15.5, field)
        star(d, 40, 43, 7.5, second, 5)
        for x, y in ((15, 22), (49, 22), (32, 80), (17, 78), (47, 78)):
            star(d, x, y, 4, second, 4, 0.35)
    rect(d, 0, 0, 2.2, h, gold)
    rect(d, w - 2.2, 0, w, h, gold)
    rect(d, 0, 0, w, 6, gold)
    for k in range(8):                     # the lower hem: a gold band with darker tassels
        rect(d, k * 8, 98, k * 8 + 8, 112, gold if k % 2 == 0 else tuple(c * 2 // 3 for c in gold))
    rect(d, 0, 95, w, 99, gold)
    return small(im, w, h).transpose(Image.Transpose.TRANSPOSE)


def noise(w, h, cell, rnd):
    """Smooth noise that repeats: w x h of 0 .. 1."""
    gw, gh = w // cell, h // cell
    g = [[rnd.random() for _ in range(gw)] for _ in range(gh)]
    out = []
    for y in range(h):
        row = []
        for x in range(w):
            fx, fy = x / cell, y / cell
            x0, y0 = int(fx), int(fy)
            u, v = fx - x0, fy - y0
            u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
            a = g[y0 % gh][x0 % gw] * (1 - u) + g[y0 % gh][(x0 + 1) % gw] * u
            b = g[(y0 + 1) % gh][x0 % gw] * (1 - u) + g[(y0 + 1) % gh][(x0 + 1) % gw] * u
            row.append(a * (1 - v) + b * v)
        out.append(row)
    return out


def mix(w, h, cells, seed):
    rnd = random.Random(seed)
    layers = [(noise(w, h, c, rnd), a) for c, a in cells]
    total = sum(a for _, a in layers)
    return [[sum(l[y][x] * a for l, a in layers) / total for x in range(w)] for y in range(h)]


def stone():
    """64 x 64, repeats: courses of cut stone."""
    n = mix(64, 64, ((16, 1.0), (8, 1.0), (4, 0.8), (2, 0.5)), 5)
    rnd = random.Random(9)
    tone = {}
    im = Image.new("RGB", (64, 64))
    for y in range(64):
        for x in range(64):
            row = y // 16
            xx = (x + (16 if row % 2 else 0)) % 64
            t = tone.setdefault((row, xx // 32), 0.86 + rnd.random() * 0.2)
            v = 176 * t * (0.72 + 0.56 * n[y][x])
            ex, ey = xx % 32, y % 16
            if ex == 0 or ey == 0:
                v *= 0.55
            elif ex == 1 or ey == 1:
                v *= 1.16
            elif ex == 31 or ey == 15:
                v *= 0.8
            v = min(255, v)
            im.putpixel((x, y), (int(v), int(v * 0.95), int(v * 0.86)))
    return im


def marble():
    """64 x 64, repeats: a floor of four polished slabs, two light and two dark."""
    n = mix(64, 64, ((16, 1.2), (8, 1.0), (4, 0.6)), 21)
    im = Image.new("RGB", (64, 64))
    for y in range(64):
        for x in range(64):
            light = (x // 32 + y // 32) % 2
            vein = abs(math.sin((n[y][x] * 3.2 + x * 0.03) * math.pi))
            k = 0.78 + 0.22 * min(1.0, vein * 2.2)
            c = (232, 222, 200) if light else (112, 58, 50)
            if x % 32 == 0 or y % 32 == 0:
                k *= 0.62
            im.putpixel((x, y), tuple(int(v * k) for v in c))
    return im


def flags_stone():
    """64 x 64, repeats: the tower's paving."""
    n = mix(64, 64, ((16, 1.0), (8, 1.0), (4, 1.0), (2, 0.8)), 33)
    rnd = random.Random(4)
    tone = [[0.84 + rnd.random() * 0.24 for _ in range(2)] for _ in range(2)]
    im = Image.new("RGB", (64, 64))
    for y in range(64):
        for x in range(64):
            v = 186 * tone[y // 32][x // 32] * (0.74 + 0.5 * n[y][x])
            if x % 32 == 0 or y % 32 == 0:
                v *= 0.5
            elif x % 32 == 1 or y % 32 == 1:
                v *= 1.12
            v = min(255, v)
            im.putpixel((x, y), (int(v), int(v * 0.96), int(v * 0.88)))
    return im


def clouds():
    """64 x 64, repeats: how much cloud there is, black to white."""
    n = mix(64, 64, ((32, 1.4), (16, 1.0), (8, 0.6), (4, 0.3)), 77)
    im = Image.new("RGB", (64, 64))
    for y in range(64):
        for x in range(64):
            v = max(0.0, min(1.0, (n[y][x] - 0.47) * 3.6))
            v = v * v * (3 - 2 * v)
            im.putpixel((x, y), (int(v * 235),) * 3)
    return im


def window():
    """64 x 64: coloured glass in lead, a pointed arch; what is outside it is clear (packed)."""
    w, h = 64, 64
    im, d = canvas(w, h, (10, 8, 14))
    glass = ((52, 104, 214), (214, 52, 58), (250, 190, 62), (60, 168, 104), (236, 236, 250), (120, 70, 190))
    mask = Image.new("L", im.size, 0)
    m = ImageDraw.Draw(mask)
    m.polygon([(x * BIG, y * BIG) for x, y in ((4, 64), (4, 30), (8, 18), (17, 8), (32, 0), (47, 8), (56, 18), (60, 30), (60, 64))], fill=255)
    pane, p = canvas(w, h, (10, 8, 14))
    for y in range(-1, 9):
        for x in range(-1, 9):
            cx, cy = x * 8 + (4 if y % 2 else 0) + 4, y * 8 + 4
            poly(p, [(cx - 3.5, cy), (cx, cy - 7), (cx + 3.5, cy), (cx, cy + 7)], glass[(x + 2 * y) % 6])
    disc(p, 32, 24, 13, (10, 8, 14))
    for a in range(8):
        t = math.radians(a * 45 + 22.5)
        disc(p, 32 + 8 * math.cos(t), 24 + 8 * math.sin(t), 3.4, glass[a % 3])
    disc(p, 32, 24, 4, glass[4])
    rect(p, 31.2, 38, 32.8, 64, (10, 8, 14))
    im.paste(pane, (0, 0), mask)
    out = small(im, w, h)
    out.info["clear"] = [v < 128 for v in mask.resize((w, h), Image.LANCZOS).tobytes()]
    return out


def cell():
    """32 x 32, repeats: one cell of the grid, its edges and its diagonals, for the strain view."""
    im, d = canvas(32, 32, (120, 120, 124))
    for a, b in (((0, 0), (32, 32)), ((32, 0), (0, 32))):
        d.line([a[0] * BIG, a[1] * BIG, b[0] * BIG, b[1] * BIG], fill=(176, 176, 180), width=2 * BIG)
    rect(d, 0, 0, 32, 2.5, (255, 255, 255))
    rect(d, 0, 29.5, 32, 32, (255, 255, 255))
    rect(d, 0, 0, 2.5, 32, (255, 255, 255))
    rect(d, 29.5, 0, 32, 32, (255, 255, 255))
    return small(im, 32, 32)


# the program's numbers for them are their places here
PICTURES = (("flag", flag), ("silk", silk), ("banner0", lambda: banner(0)), ("banner1", lambda: banner(1)), ("banner2", lambda: banner(2)),
            ("stone", stone), ("marble", marble), ("paving", flags_stone), ("clouds", clouds), ("window", window), ("cell", cell))


def packed(im):
    clear = im.info.get("clear")           # texels that are not there: they get the last colour, whose alpha is 0
    q = im.quantize(15 if clear else 16, method=Image.Quantize.MEDIANCUT, kmeans=2, dither=Image.Dither.NONE)
    pal = q.getpalette()[:48] + [0] * 48
    out = bytearray(PLACE)
    for k in range(16):
        r, g, b = pal[k * 3:k * 3 + 3]
        v = (r >> 3) << 11 | (g >> 3) << 6 | (b >> 3) << 1 | 1
        out[k * 2:k * 2 + 2] = v.to_bytes(2, "big")
    px = q.tobytes()
    if clear:
        px = bytes(15 if c else v for v, c in zip(px, clear))
        out[30:32] = b"\0\0"
    for k in range(0, len(px), 2):
        out[64 + k // 2] = px[k] << 4 | px[k + 1]
    return bytes(out), q.convert("RGB")


def main():
    if len(sys.argv) not in (2, 4) or (len(sys.argv) == 4 and sys.argv[2] != "--look"):
        sys.exit("cl_assets.py <output folder> [--look <folder>]")
    data = b""
    for name, make in PICTURES:
        im = make()
        if im.width % 16 or im.width * im.height // 2 > PLACE - 64:
            sys.exit(name + ": its size does not fit")
        place, seen = packed(im)
        data += place
        if len(sys.argv) == 4:
            seen.resize((im.width * 5, im.height * 5), Image.NEAREST).save(os.path.join(sys.argv[3], name + ".png"))
    with open(os.path.join(sys.argv[1], "cl_art.bin"), "wb") as f:
        f.write(data)
    print("cl_art.bin: %d pictures, %d bytes" % (len(PICTURES), len(data)))


main()

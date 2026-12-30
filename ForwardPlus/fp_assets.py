#!/usr/bin/env python3
"""fp_assets.py - what the Forward+ demo is made of: the hall, its stone, the lights' ways, the numbers of the RSP's two commands.

    python -I fp_assets.py OUT_FOLDER          (needs Pillow and numpy; reads nothing, downloads nothing)

IT WRITES, big endian:
  fp_scene.bin    the number of places, 0, 0, 0 (32 bits each); then for each place three pieces of mesh: cut in cells of half a
                  metre, in cells of a bit over a metre, and plain, for where no light reaches. A piece is 32 bytes: vertices,
                  triangles (0 and 0: the piece before serves), where its vertices are, where its triangles are, its kind (0 niches,
                  1 walls, 2 floor, 3 vault, 4 pillars and beams, 5 glass, 6 glass of the other picture: the places stand in this
                  order, which is the order of drawing), and the place's middle x y z in 256ths of a metre (32 bits each). In the place's
                  second piece the kind's field has the number of its BLOCK and 1, or 0: a block is a place too, two or four
                  patches of floor or vault in one plain piece, shown in their stead when all of them are far; its third piece has 1
                  there. Then the bodies:
                    a vertex, 20 bytes: x y z in 256ths of a metre, the normal x y z (32,767 is 1), S T in 32nds of a texel (16 bits
                    each), its own shade, 0 to 255 (32 bits)
                    a triangle: three vertex numbers of its piece (16 bits each), counter-clockwise from the front
                  The vertices of a flat piece stand in rows: neighbours in the memory are neighbours in the hall, and that is what
                  fp_light.n64rsp wants
  fp_stone.bin    pictures of 64 x 64 in 16 colours, 2,048 bytes each: floor, wall, vault, pillar, each three times - as it is, softer,
                  softest: farther patches wear these, so that no joint falls between two pixels -, two of glass; their six palettes
                  (32 bytes each); the tile view's palette (64 bytes): the colour of a tile with 0 to 16 lights
  fp_glow.bin     a round glow, 16 x 16, 8 bits a texel (4 of light, 4 of cover)
  fp_ways.bin     128 lights' ways; fp_lists.n64rsp lists the fields
  fp_numbers.bin  the 176 bytes that fp_lists.n64rsp and fp_light.n64rsp take; the program fills in the camera, the time and the addresses

fp_check.py reads the same files: there is one table of each thing.
"""
import math
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

UNIT = 256                                      # a metre
NICHE, WALL, FLOOR, VAULT, PILLAR, GLASS, GLASS2 = range(7)
TEXELS = 32                                     # texels a metre: a picture of 64 is 2 metres
HALL = (-14.0, 14.0, -17.5, 17.5)               # x, z
PATCH = 3.5                                     # a patch of floor, wall or vault
SPRING = 3.5                                    # where the walls end and the vaults begin
BEAM = (0.35, 3.2)                              # the beams over the pillars: half their width, their lower edge
VAULTS = ((-10.675, 3.325, 1.7, 2), (0.0, 6.65, 2.9, 4), (10.675, 3.325, 1.7, 2))      # middle, half width, height, patches across
PILLARS = [(x, z) for z in (-14.0, -7.0, 0.0, 7.0, 14.0) for x in (-7.0, 7.0)]
PANES = [(-7.0, -10.5, GLASS), (7.0, -3.5, GLASS2), (-7.0, 3.5, GLASS2), (7.0, 10.5, GLASS)]     # x and middle z; 3.5 wide, 2.8 high
MARGIN = 1.5                                    # metres: how far outside the picture a light is still listed (fp_lists.n64rsp)
FARTHEST = 16.0                                 # metres ahead: from 12 on a light's light fades, here it is gone
GAIN = 9                                        # the light's sum x this is what is seen
GROW = 0.022                                    # what a glow's width grows by, a metre of depth
SEED = 224
TOUR_STEP = 1024                                # a way's speed is a multiple of 65536 / this: so it repeats with the tour
TOUR = 3072                                     # fields of the tour, after which the lights' ways are at their beginning too
F = 120 / math.tan(math.radians(30))            # pixels a metre, one metre away


def shade_at(p):
    """The part of the light from everywhere that reaches a place of the floor or a wall: less in the corners and at the pillars."""
    x0, x1, z0, z1 = HALL
    d = sorted([p[0] - x0, x1 - p[0], p[1], p[2] - z0, z1 - p[2]])[1]                         # (the nearest is the wall it is on)
    s = 0.60 + 0.40 * min(1.0, d / 1.4)
    if p[1] < 0.01:
        q = min(math.hypot(p[0] - x, p[2] - z) for x, z in PILLARS)
        s *= 0.60 + 0.40 * min(1.0, q / 1.4)
    return s


def grid(rows, skip=()):
    """Rows of vertices (place, normal, s, t in metres, own shade), joined by triangles that face the way their normals do; the cells
    (row, column) in skip are left open, and triangles without area out."""
    wide = len(rows[0])
    vert = [v for r in rows for v in r]
    s0, t0 = (math.floor(min(v[k] for v in vert) / 2) * 2 for k in (2, 3))                    # 2 metres are one repeat
    vert = [(np.array(p, float), np.array(n, float), (s - s0) * TEXELS, (t - t0) * TEXELS, c) for p, n, s, t, c in vert]
    tri = []
    for j in range(len(rows) - 1):
        for i in range(wide - 1):
            if (j, i) in skip:
                continue
            a = j * wide + i
            for q in ((a, a + 1, a + wide + 1), (a, a + wide + 1, a + wide)):
                p = [vert[k][0] for k in q]
                c = np.cross(p[1] - p[0], p[2] - p[0])
                if np.linalg.norm(c) > 1e-6:
                    tri.append(q if np.dot(c, sum(vert[k][1] for k in q)) > 0 else (q[0], q[2], q[1]))
    return vert, tri


def flat(o, u, v, n, us, vs, so, shade=shade_at, skip=()):
    """A flat piece from o: vertices at us (metres along u) in rows at vs (metres along v)."""
    o, u, v = (np.array(q, float) for q in (o, u, v))
    return grid([[(o + u * a + v * b, n, so[0] + a, so[1] + b, shade(o + u * a + v * b)) for a in us] for b in vs], skip)


def joined(pieces):
    vert, tri = [], []
    for v, t in pieces:
        tri += [tuple(len(vert) + k for k in q) for q in t]
        vert += v
    return vert, tri


even = lambda length, n: [length * i / n for i in range(n + 1)]


def niche(o, u, inward, cut):
    """A box let into a wall: 1.5 wide, 2.5 high, 0.8 deep. o is its lower corner in the wall, inward the wall's normal."""
    o, u, n = np.array(o, float), np.array(u, float), np.array(inward, float)
    up, deep = np.array((0, 1.0, 0)), -n
    us, vs = (even(1.5, 2), even(2.5, 4)) if cut == 0 else (even(1.5, 1), even(2.5, 2))
    dark = lambda p: 0.9 - 0.4 * max(0.0, float(np.dot(np.array(p) - o, deep))) / 0.8
    return joined([flat(o + deep * 0.8, u, up, n, us, vs, (0, 0), dark),
                   flat(o, deep, up, u, [0, 0.8], vs, (0, 0), dark), flat(o + u * 1.5, deep, up, -u, [0, 0.8], vs, (0, 0), dark),
                   flat(o, u, deep, up, us, [0, 0.8], (0, 0), dark), flat(o + up * 2.5, u, deep, -up, us, [0, 0.8], (0, 0), dark)])


def arch(k, i, n):
    """Vault k at step i of n across: x, y, the normal, the way along the curve."""
    mid, half, high, _ = VAULTS[k]
    a = math.pi * i / n
    m = np.array((math.cos(a) / half, -math.sin(a) / high, 0))
    return mid - half * math.cos(a), SPRING + high * math.sin(a), m / np.linalg.norm(m), (half + high) / 2 * a


def places():
    """(kind, middle, the three pieces, the name of its block or None, is it a block), in the order of the kinds"""
    x0, x1, z0, z1 = HALL
    out, P = [], PATCH
    group = {}
    nx, nz = int((x1 - x0) / P), int((z1 - z0) / P)
    lines = (even(P, 6), even(P, 3), even(P, 1))

    def wall(o, u, n, along, with_niche):
        o, u = np.array(o, float), np.array(u, float)
        mid = o + u * P / 2 + np.array((0, P / 2, 0))
        if with_niche:
            cuts = (([0, 0.5, 1, 1.75, 2.5, 3, P], [0, 0.625, 1.25, 1.875, 2.5, 3, P], [(r, c) for r in range(4) for c in (2, 3)]), ([0, 1, 2.5, P], [0, 1.25, 2.5, P], [(0, 1), (1, 1)]))
            pieces = [flat(o, u, (0, 1, 0), n, a, b, (along, 0), shade_at, skip) for a, b, skip in cuts]
            out.append((WALL, mid, pieces + pieces[1:]))
            pieces = [niche(o + u, u, n, c) for c in (0, 1)]
            out.append((NICHE, mid, pieces + pieces[1:]))
        else:
            out.append((WALL, mid, [flat(o, u, (0, 1, 0), n, c, c, (along, 0)) for c in lines]))

    for k in range(nz):
        for i in range(nx):
            o = (x0 + i * P, 0, z0 + k * P)
            group[len(out)] = (FLOOR, i // 2, k // 2)
            out.append((FLOOR, np.array(o) + (P / 2, 0, P / 2), [flat(o, (1, 0, 0), (0, 0, 1), (0, 1, 0), c, c, (i * P, k * P)) for c in lines]))
            if i % 2 == 0 and k % 2 == 0:
                group["block", len(out)] = (FLOOR, i // 2, k // 2)
                out.append((FLOOR, np.array(o) + (P, 0, P), [flat(o, (1, 0, 0), (0, 0, 1), (0, 1, 0), even(2 * P, 2), even(2 * P, 2), (i * P, k * P))] * 3))
        wall((x0, 0, z0 + k * P), (0, 0, 1), (1, 0, 0), k * P, k % 2 == 1)
        wall((x1, 0, z0 + k * P), (0, 0, 1), (-1, 0, 0), k * P, k % 2 == 0)
    for i in range(nx):
        wall((x0 + i * P, 0, z0), (1, 0, 0), (0, 0, 1), i * P, i in (2, 5))
        wall((x0 + i * P, 0, z1), (1, 0, 0), (0, 0, -1), i * P, i in (2, 5))
    for v, (mid, half, high, n) in enumerate(VAULTS):                                       # 3 steps across each patch in every cut: no gaps
        for p in range(n):
            at = [arch(v, 3 * p + i, 3 * n) for i in range(4)]
            soft = lambda y: 0.65 + 0.25 * min(1.0, (y - SPRING) / 1.7)
            for k in range(nz):
                pieces = [grid([[((x, y, z0 + k * P + z), m, w, z0 + k * P + z, soft(y)) for x, y, m, w in at] for z in even(P, c)]) for c in (3, 2, 1)]
                group[len(out)] = (VAULT, v, p, k // 2)
                out.append((VAULT, np.array((at[1][0], at[1][1], z0 + k * P + P / 2)), pieces))
                if k % 2 == 0:
                    group["block", len(out)] = (VAULT, v, p, k // 2)
                    pieces = [grid([[((x, y, z0 + k * P + z), m, w, z0 + k * P + z, soft(y)) for x, y, m, w in at] for z in (0, 2 * P)])] * 3
                    out.append((VAULT, np.array((at[1][0], at[1][1], z0 + k * P + P)), pieces))
            for z, m in ((z0, (0, 0, 1)), (z1, (0, 0, -1))):                                # the end walls above
                pieces = [grid([[((x, SPRING + (y - SPRING) * h, z), m, x - x0, SPRING + (y - SPRING) * h, 0.75) for x, y, _, _ in at] for h in even(1, c)]) for c in (2, 1)]
                out.append((WALL, np.array((at[1][0], (at[1][1] + SPRING) / 2, z)), pieces[:1] + pieces))
    for x in (-7.0, 7.0):                                                                   # the beams: two sides and the lower face
        h, y = BEAM
        for k in range(nz):
            pieces = [joined([flat((x + s * h, y, z0 + k * P), (0, 0, 1), (0, 1, 0), (s, 0, 0), even(P, c), [0, SPRING - y], (0, 0), lambda p: 0.8) for s in (-1, 1)]
                             + [flat((x - h, y, z0 + k * P), (0, 0, 1), (1, 0, 0), (0, -1, 0), even(P, c), [0, 2 * h], (0, 0), lambda p: 0.7)]) for c in (3, 1)]
            out.append((PILLAR, np.array((x, y, z0 + k * P + P / 2)), pieces[:1] + pieces))
    for x, z in PILLARS:                                                                    # eight sides, six far off, a foot and a head
        pieces = []
        for sides, ys in ((8, (0, 0.35, 0.6, 1.2, 1.8, 2.4, 2.85, 3.2)), (8, (0, 0.5, 1.6, 2.8, 3.2)), (6, (0, 0.5, 2.8, 3.2))):
            rows = []
            for y in ys:
                r = 0.42 + 0.20 * max(0.0, 1 - y / 0.5) + 0.20 * max(0.0, 1 - (3.2 - y) / 0.4)
                turn = [2 * math.pi * k / sides for k in range(sides + 1)]
                rows.append([((x + r * math.cos(a), y, z + r * math.sin(a)), (math.cos(a), 0, math.sin(a)), a * 0.42, y, 0.6 + 0.35 * min(1.0, y / 1.2)) for a in turn])
            pieces.append(grid(rows))
        out.append((PILLAR, np.array((x, 1.6, z)), pieces))
    for x, z, kind in PANES:                                                                # both sides of a pane have the same vertices
        pieces = []
        for nu, nv in ((6, 5), (3, 3)):
            v, t = flat((x, 0, z - P / 2), (0, 0, 1), (0, 1, 0), (1, 0, 0), even(P, nu), even(2.8, nv), (0, 0), lambda p: 0.62)
            v = [(p, n, 64 * a / P / TEXELS, 64 - 64 * b / 2.8 / TEXELS, c) for p, n, a, b, c in v]
            pieces.append((v, t + [(a, c, b) for a, b, c in t]))
        out.append((kind, np.array((x, 1.4, z)), pieces + pieces[1:]))
    return sorted([q + (group.get(k) or group.get(("block", k)), ("block", k) in group) for k, q in enumerate(out)], key=lambda q: q[0])


def scene():
    every = places()
    table, body, at = b"", b"", 16 + 96 * len(every)
    blocks = {q[3]: k for k, q in enumerate(every) if q[4]}
    for kind, mid, pieces, name, whole in every:
        for k, (vert, tri) in enumerate(pieces):
            if k and len(vert) == len(pieces[k - 1][0]):
                vert, tri = [], []
            v = b""
            for p, n, s, t, c in vert:
                st = [int(round(q * 32)) for q in (s, t)]
                if max(map(abs, st)) > 32767:
                    raise SystemExit("a texture coordinate is too large")
                v += struct.pack(">8hI", *(int(round(q * UNIT)) for q in p), *(int(round(q * 32767)) for q in n), *st, int(round(255 * c)))
            t = b"".join(struct.pack(">3H", *q) for q in tri)
            t += b"\0" * (-len(t) % 4)
            table += struct.pack(">8i", len(vert), len(tri), at + len(body), at + len(body) + len(v),
                                 (kind, 0 if whole or name is None else blocks[name] + 1, int(whole))[k], *(int(round(q * UNIT)) for q in mid))
            body += v + t
    data = struct.pack(">4i", len(every), 0, 0, 0) + table + body
    return data + b"\0" * (-len(data) % 8)


# ---------------------------------------------------------------------- the stone
def noise(rng, cells):
    """Smooth noise that repeats, 64 x 64: random values on cells x cells, joined by a cosine."""
    g = rng.random((cells, cells))
    x = np.arange(64) * cells / 64
    i = x.astype(int)
    f = (1 - np.cos((x - i) * np.pi)) / 2
    j = (i + 1) % cells
    a = g[i][:, i] * (1 - f) + g[i][:, j] * f
    b = g[j][:, i] * (1 - f) + g[j][:, j] * f
    return a * (1 - f)[:, None] + b * f[:, None]


def courses(rng, height, widths, tone, spread):
    """Rows of blocks with dark joints, a light upper edge and a dark lower one."""
    lum = np.zeros((64, 64))
    for r in range(64 // height):
        x = int(rng.integers(64))
        w = widths[r % len(widths)]
        for k, wide in enumerate(w):
            v = tone + spread * (rng.random() - 0.5)
            cell = np.full((height, wide), v)
            cell[-2:, :] = cell[:, -2:] = tone * 0.62
            lum[r * height:(r + 1) * height][:, (x + np.arange(wide)) % 64] = cell
            x += wide
    return lum


def soft(im, r):
    """A picture that repeats, blurred by a bell of r texels."""
    f = np.exp(-2 * (np.pi * r * np.fft.fftfreq(64)) ** 2)
    return np.fft.ifft2(np.fft.fft2(im, axes=(0, 1)) * f[:, None, None] * f[None, :, None], axes=(0, 1)).real


def pane(which):
    """A pane of coloured glass between lead, drawn four times as large."""
    rng = np.random.default_rng(70 + which)
    jewels = [(255, 120, 100), (120, 170, 255), (255, 215, 110), (130, 240, 160), (230, 140, 255), (130, 235, 245)]
    im = Image.new("RGB", (256, 256), (250, 240, 215))
    d = ImageDraw.Draw(im)
    lead = (26, 24, 34)
    if which == 0:                                                      # lozenges
        for j in range(-1, 6):
            for i in range(-1, 6):
                x, y = i * 52 + (26 if j % 2 else 0), j * 52
                d.polygon([(x + 26, y - 52), (x + 52, y), (x + 26, y + 52), (x, y)], fill=jewels[int(rng.integers(6))], outline=lead, width=6)
    else:                                                               # a rose
        for k in range(12):
            d.pieslice((-60, -60, 316, 316), k * 30, k * 30 + 30, fill=jewels[k % 2 + 1], outline=lead, width=6)
        for k in range(12):
            d.pieslice((22, 22, 234, 234), k * 30 + 15, k * 30 + 45, fill=jewels[(0, 3, 4)[k % 3]], outline=lead, width=6)
        d.ellipse((90, 90, 166, 166), fill=jewels[2], outline=lead, width=7)
    d.rectangle((0, 0, 255, 255), outline=lead, width=12)
    return np.asarray(im.resize((64, 64), Image.Resampling.BOX)).astype(float) / 255


def stones():
    rng = np.random.default_rng(29)
    grain = lambda: 1 + 0.16 * (0.5 * noise(rng, 8) + 0.3 * noise(rng, 16) + 0.2 * noise(rng, 32) - 0.5) * 2
    pictures = [(courses(rng, 32, [[34, 30], [26, 38]], 0.90, 0.12), (1.0, 0.97, 0.92)),
                (courses(rng, 16, [[32, 32], [22, 42], [36, 28], [30, 34]], 0.90, 0.12), (1.0, 0.96, 0.89)),
                (courses(rng, 16, [[32, 32], [20, 24, 20]], 0.90, 0.10), (0.97, 0.98, 1.0)),
                (courses(rng, 32, [[64]], 0.94, 0.05), (1.0, 0.98, 0.93))]
    sets = []
    for lum, tint in pictures:
        im = np.stack([lum * grain() * t for t in tint], 2)
        sets.append([soft(im, r) for r in (0.45, 1.2, 5.0)])
    sets += [[pane(0)], [pane(1)]]
    pics, pals = b"", b""
    for ims in sets:                                                    # one palette for the pictures of a stone
        im = (np.clip(np.concatenate(ims), 0, 1) * 255).astype("uint8")
        im = Image.fromarray(im).quantize(16, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        pal = (im.getpalette() + [0] * 48)[:48]
        idx = np.asarray(im)
        pics += (idx[:, 0::2] << 4 | idx[:, 1::2]).astype("uint8").tobytes()
        pals += b"".join(rgb16(*pal[3 * k:3 * k + 3]) for k in range(16))
    marks = [(0, (8, 10, 24)), (1, (20, 40, 170)), (4, (0, 150, 220)), (7, (30, 200, 60)), (10, (230, 210, 0)), (13, (255, 90, 0)), (16, (255, 0, 60))]
    tiles = [[int(np.interp(n, [m[0] for m in marks], [m[1][c] for m in marks])) for c in range(3)] for n in range(17)]
    return pics + pals + b"".join(rgb16(*c) for c in tiles) + b"\0" * 30


def rgb16(r, g, b):
    return struct.pack(">H", (r >> 3) << 11 | (g >> 3) << 6 | (b >> 3) << 1 | 1)


def glow():
    out = bytearray()
    for y in range(16):
        for x in range(16):
            d = math.hypot(x - 7.5, y - 7.5) / 7.5
            out.append(int(15 * min(1, max(0.0, 1.0 - d * 1.5) * 1.7)) << 4 | int(15 * min(1, max(0.0, 1.0 - d) ** 1.3 * 1.7)))
    return bytes(out)


# ---------------------------------------------------------------------- the lights
def hue(h, s):
    return [1 - s * max(0, min(q, 4 - q, 1)) for q in ((n + h * 6) % 6 for n in (5, 3, 1))]


def lights():
    """128 lights, each a dict of what a way has. Eight in a row are of eight sorts, so that the first 32, 64 or 96 are a mixture too:
    three wander low over the floor, one is at a niche, one goes round a pillar, one along a wall, one along a pane, one under the vault or up as a spark.
    Their places are CHOSEN: the seed is one with which no tile's list is ever full on the tour (fp_check.py)."""
    rng = np.random.default_rng(SEED)
    out = []
    pick = lambda a, b: float(rng.uniform(a, b))
    turn = lambda slow, fast: int(rng.choice([-1, 1]) * 65536 // TOUR_STEP * rng.integers(slow, fast + 1))
    for i in range(128):
        k, sort = divmod(i, 8)
        x, z = -13.0 + 26.0 * ((i * 0.7548777 + 0.3) % 1), -16.5 + 33.0 * ((i * 0.6180340) % 1)
        phase, speed = [int(q) for q in rng.integers(-32768, 32768, 3)], [turn(2, 3), turn(2, 3), turn(2, 3)]
        rise, y = 0.0, 0.75
        swing = (pick(0.5, 1.3), pick(0.05, 0.2), pick(0.5, 1.3))
        if sort == 4:
            x, z = PILLARS[(k * 3) % 10]
            y, swing = pick(1.0, 2.2), (1.0, pick(0.3, 0.7), 1.0)
            speed[2] = speed[0]
            phase[2] = (phase[0] + 16384 + 32768) % 65536 - 32768
        elif sort == 3:                                                 # in a niche of a side wall and out again
            side, m = (-1, 1)[k % 2], (k // 2 * 3) % 5
            x, z = side * 13.6, -17.5 + 3.5 * (2 * m + (1.5 if side < 0 else 0.5))
            y, swing = pick(1.3, 1.8), (0.45, pick(0.2, 0.5), pick(0.2, 0.9))
        elif sort == 5:
            x, z = (-13.3 if k % 2 else 13.3), -15.75 + 31.5 * ((k * 0.618) % 1)
            y, swing = pick(1.2, 2.2), (0.15, pick(0.3, 0.8), pick(1.0, 2.0))
        elif sort == 6:
            px, pz, _ = PANES[k % 4]
            x, z, y = px + (0.65 if k % 8 < 4 else -0.65), pz, pick(1.2, 1.7)
            swing = (0.1, pick(0.4, 0.8), 1.4)
        elif sort == 7 and k % 3:
            v = (1, 0, 1, 2)[k % 4]
            x, y, z = VAULTS[v][0] + (pick(-3, 3) if v == 1 else 0), SPRING + VAULTS[v][2] - 0.95, -14 + 28 * ((k * 0.382) % 1)
            swing = (0.5, 0.15, pick(1.0, 2.0))
        elif sort == 7:
            y, rise, swing = 1.9, 1.7, (0.25, 0.0, 0.25)
            speed[1] = 65536 // TOUR_STEP * int(rng.integers(2, 4))
        g = int(rng.integers(72, 90))                                   # reaches of 1.4 to 1.8 metres
        c = hue((i * 0.381966) % 1, pick(0.8, 1.0))
        even = (0.62 / max(0.32, 0.3 * c[0] + 0.55 * c[1] + 0.15 * c[2])) ** 0.35             # blue looks dark, yellow bright
        out.append(dict(mid=(x, y, z), swing=swing, phase=phase, speed=speed, rise=rise, g=g,
                        rgb=[0.97 * min(1.0, q * even) for q in c], size=0.24))
    return out


def ways(every):
    """Eight lights are 20 rows of eight halfwords (fp_lists.n64rsp)."""
    out = b""
    h = lambda q: int(round(q * UNIT))
    for k in range(0, len(every), 8):
        rows = [[] for _ in range(20)]
        for w in every[k:k + 8]:
            col = [h(q) for q in w["mid"]] + [h(q) for q in w["swing"]] + w["phase"] + w["speed"]
            col += [h(w["rise"]), 32767 if w["rise"] else 0, w["g"], math.ceil(32768 / w["g"]) + 2]
            col += [int(32767 * q) for q in w["rgb"]] + [h(w["size"])]
            for r, q in zip(rows, col):
                r.append(q)
        out += b"".join(struct.pack(">8h", *r) for r in rows)
    return out


def numbers(ambient):
    """The 176 bytes both commands take, without the camera, the corners and the addresses."""
    k = int(round(F / 16 * 1024))
    a, u = math.atan(160 / F), math.radians(30)
    q = lambda v: int(round(v * 32768))
    rows = [[0] * 8, [0, 0, 0, 0, UNIT // 2, 0, 16, 8191],
            [k, -k, 10240, 7680, 64, 19, 14, 320],
            [32767, 13107, 6554, GAIN, 512] + [int(32767 / GAIN * c) for c in ambient],
            [128, 2048, q(GROW), 0, 0, 0, 0, 0],
            [q(math.sin(a)), -q(math.cos(a)), q(math.sin(u)), -q(math.cos(u)), int(MARGIN * UNIT), int(FARTHEST * UNIT), -1, 63],
            [512, 2048, 255, 256, 32767, 4, 1, -32]] + [[0] * 8] * 4
    return b"".join(struct.pack(">8h", *r) for r in rows)


def main():
    out = sys.argv[1] + "/"
    for name, data in (("scene", scene()), ("stone", stones()), ("glow", glow()), ("ways", ways(lights())), ("numbers", numbers((0.32, 0.33, 0.48)))):
        open(out + "fp_%s.bin" % name, "wb").write(data)
        print("fp_%s.bin: %d bytes" % (name, len(data)))


if __name__ == "__main__":
    main()

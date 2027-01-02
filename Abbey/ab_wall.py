#!/usr/bin/env python3
"""ab_wall.py - the fourth act's painted wall: its paint

  python -I ab_wall.py <folder> [pictures]      writes ab_wall.mtx; with a second folder the paint as a picture too

THE IDEA of pictures far larger than the texture memory, cut into tiles and loaded as the view needs them, was demonstrated on the Nintendo 64 by James Lambert in "megatextures"
(ab_hall.py has the credit in full). None of his code, tools or art is here.
THE PAINT is drawn by the rules in this file and ab_hall.py's tools and nothing else: no picture is read, every stroke comes from a generator with a fixed seed, no clock is asked.
It answers the real arcade on the other side of the court: a painted one of eight arches, and through it a lake at dusk, an abbey on its hill with light in the windows, cypresses.
THE PACK is the MegaTexture demo's, version 1 (mt_gen.py), drawn by the same engine: five surfaces of 16 x 16 tiles side by side, 13 feet square each, a tile 10 inches.
They share the texels where they meet. The wall is 63 feet wide and 12 feet 10 high: the paint reaches past it behind the side walls and below the ground.
"""
import importlib.util
import math
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


H = load("ab_hall")
M, STEP, GEN, mix, noise = H.M, H.STEP, H.GEN, H.mix, H.noise          # 124 texels a meter
PIECES, ACROSS, LEVELS, SIZE = 5, 16, 4, .25
TOP = 125 / 32                                                          # its upper edge, meters
WIDE, HIGH = PIECES * ACROSS * STEP + 1, ACROSS * STEP + 1
FIRST = (32 + 64 * PIECES + 2047) // 2048 * 2048
TILES = PIECES * sum((ACROSS >> k) ** 2 for k in range(LEVELS))


# ---------------------------------------------------------------------- the paint

def building(d, x, foot, s, r):
    """The abbey: a nave, a crossing tower with its spire, a west front with two towers; s texels a meter of its own. Its light comes from the left."""
    dark, mid, light, roof, glow = (58, 46, 74), (104, 84, 104), (176, 138, 124), (54, 50, 84), (255, 214, 120)

    def block(x0, x1, y0, y1, c=mid):
        d.rectangle([x + x0 * s, foot - y1 * s, x + x1 * s, foot - y0 * s], fill=c)
        d.rectangle([x + x0 * s, foot - y1 * s, x + (x0 + (x1 - x0) * .22) * s, foot - y0 * s], fill=light)
        d.rectangle([x + (x1 - (x1 - x0) * .3) * s, foot - y1 * s, x + x1 * s, foot - y0 * s], fill=dark)

    def gable(x0, x1, y0, y1, c=roof):
        d.polygon([(x + x0 * s, foot - y0 * s), (x + (x0 + x1) / 2 * s, foot - y1 * s), (x + x1 * s, foot - y0 * s)], fill=c)
        d.line([(x + x0 * s, foot - y0 * s), (x + (x0 + x1) / 2 * s, foot - y1 * s)], fill=light, width=2)

    def lights(x0, x1, n, y0, y1, w):
        for k in range(n):
            q = x + (x0 + (k + .5) * (x1 - x0) / n) * s
            c = H.hue(glow, r.uniform(.75, 1.0))
            d.rectangle([q - w * s / 2, foot - y1 * s, q + w * s / 2, foot - y0 * s], fill=c)
            d.pieslice([q - w * s / 2, foot - (y1 + w / 2) * s, q + w * s / 2, foot - (y1 - w / 2) * s], 180, 360, fill=c)
    block(-6, 7, 0, 3.0)                                                # the aisles, the nave over them
    d.polygon([(x - 6 * s, foot - 3 * s), (x + 7 * s, foot - 3 * s), (x + 6.6 * s, foot - 3.9 * s), (x - 5.6 * s, foot - 3.9 * s)], fill=roof)
    block(-5.6, 6.6, 3.9, 5.2)
    d.polygon([(x - 5.8 * s, foot - 5.2 * s), (x + 6.8 * s, foot - 5.2 * s), (x + 6.2 * s, foot - 7.0 * s), (x - 5.2 * s, foot - 7.0 * s)], fill=roof)
    lights(-4, 1.2, 6, .9, 2.2, .34)
    lights(-4, 6.4, 11, 4.2, 4.75, .26)
    block(1.4, 4.4, 0, 9.0)                                             # the crossing
    lights(1.6, 4.2, 3, 7.2, 8.2, .36)
    lights(1.9, 3.9, 1, 1.4, 4.4, 1.0)
    gable(1.1, 4.7, 9.0, 14.5)
    for a in (-8.2, -5.6):                                              # the west front
        block(a, a + 1.9, 0, 8.2)
        lights(a + .2, a + 1.7, 2, 6.4, 7.5, .3)
        lights(a + .2, a + 1.7, 1, 2.6, 4.0, .4)
        gable(a - .15, a + 2.05, 8.2, 11.0)
    block(-6.4, -5.5, 0, 6.0)
    lights(-6.3, -5.6, 1, .1, 1.5, .5)


def cypress(d, r, x, y, tall):
    for k in range(int(tall * 4)):
        f = r.uniform(0, 1)
        half = tall * .095 * math.sin(math.pi * min(.06 + f * .94, 1)) ** .7 * (1.25 - f * .7)
        q = r.uniform(-1, 1)
        c = ((26, 38, 50), (36, 56, 58), (58, 78, 62), (112, 104, 74))[min(int((1 - q) * 1.5 + r.uniform(0, 1)), 3)]
        px, py = x + q * half, y - f * tall
        d.line([(px, py), (px - q * 2, py - tall * r.uniform(.03, .07))], fill=c, width=max(1, int(tall * .016)))


def view():
    """What one sees through the arches, 62 feet of it: dusk over a lake, hills, the abbey in the fifth arch from the left."""
    r = np.random.RandomState(51)
    w, h = WIDE, int(3.2 * M)
    x, y = np.arange(w)[None, :] / M, 1 - np.arange(h)[:, None] / h       # meters across; 0 at the foot to 1
    x, y = np.broadcast_to(x, (h, w)), np.broadcast_to(y, (h, w))
    shore = .36
    up = np.clip((y - shore) / (1 - shore), 0, 1)
    t = mix(mix(np.zeros((h, w, 3)) + (255, 188, 118), (214, 118, 126), np.clip(up * 2.3, 0, 1)), (64, 74, 148), np.clip(up * 1.6 - .42, 0, 1))
    cloud = np.clip((noise(r, h, w, 80, 5, 3.6) - .5) * 5, 0, 1) * np.clip(up * 4, 0, 1)
    t = mix(t, (255, 206, 168), cloud * .75 * np.clip(1.3 - up, 0, 1))
    sun = np.hypot((x - 8.9) * M, (y - .46) * h)
    t = mix(t, (255, 236, 176), np.exp(-(sun / (h * .34)) ** 2) * .9)
    t[sun < h * .06] = (255, 250, 222)
    one = lambda cell: noise(r, 1, w, cell, 5)[0]
    for base, high, cell, c, c2 in ((.44, .30, 520, (126, 104, 150), (222, 150, 146)), (.38, .24, 330, (88, 80, 124), (168, 118, 126)), (.35, .12, 210, (60, 70, 90), (120, 104, 94))):
        ridge = base + high * (one(cell) - .32)
        rock = noise(r, h, w, 46, 5, .6)
        lit = np.clip((np.roll(H.blur(np.tile(ridge, (3, 1)), 6)[1], -9) - ridge)[None, :] * 30 + (rock - .5) * 2.2 + .45, 0, 1)
        t = np.where((y < ridge[None, :])[..., None], mix(np.zeros((h, w, 3)) + c, c2, lit), t)
    # the lake: what stands over it upside down, paler, drawn apart by the waves
    hill = .36 + .17 * np.exp(-((x - 11.3) / 2.3) ** 2) + .05 * np.exp(-((x - 3.2) / 1.6) ** 2)
    g = noise(r, h, w, 26, 5, 2.2)
    meadow = mix(mix(np.zeros((h, w, 3)) + (70, 84, 62), (156, 128, 74), np.clip(g * 2.4 - .8, 0, 1)), (34, 44, 54), np.clip(1.1 - (hill - y) * 9, 0, 1) * .5)
    t = np.where(((y < hill) & (hill > .375))[..., None], meadow, t)
    im = Image.fromarray(np.clip(t, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    at = lambda q: (1 - q) * h
    building(d, 11.31 * M, at(.505), .088 * M, r)
    for q, tall in ((10.42, .5), (10.58, .62), (12.05, .44), (13.3, .66), (13.7, .55), (14.05, .42), (2.6, .5), (3.0, .66), (3.5, .46)):
        k = .36 + .17 * math.exp(-((q - 11.3) / 2.3) ** 2) + .05 * math.exp(-((q - 3.2) / 1.6) ** 2)
        cypress(d, r, q * M, at(k - .01), tall * M)
    t = np.asarray(im, float).copy()
    line = int(at(shore))
    deep = np.arange(h - line)
    wave = (noise(r, h - line, w, 5, 3, 14) - .5) * (4 + deep[:, None] * .10)
    src = np.clip(line - 1 - deep[:, None] * 1.45 + wave * 2, 0, line - 1).astype(int)
    side = np.clip(np.arange(w)[None, :] + (wave * 2.4).astype(int), 0, w - 1)
    water = mix(t[src, side], (60, 76, 128), .30 + .25 * np.clip(deep[:, None] / (h - line), 0, 1) * np.ones((1, w)))
    gleam = np.exp(-((x[line:] - 8.9) / (.28 + deep[:, None] / h * 1.6)) ** 2) * np.clip(noise(r, h - line, w, 5, 3, 10) * 5 - 2, 0, 1)
    t[line:] = mix(water, (255, 226, 160), gleam * .9)
    bank = .045 + .05 * noise(r, 1, w, 150, 4)[0]
    t = np.where((y < bank[None, :])[..., None], meadow * .9, t)
    im = Image.fromarray(np.clip(t, 0, 255).astype(np.uint8))
    H.strokes(im, t, r, ((34, 9, 1.6, .05), (16, 5, 1.8, .06), (8, 3, 1.5, .07), (5, 2, .8, .08)))
    d = ImageDraw.Draw(im)
    building(d, 11.31 * M, at(.505), .088 * M, r)                       # once more, over the strokes: its edges are straight
    for k in range(2600):                                               # reeds and flowers on the near bank
        q, s = r.randint(0, w), r.uniform(6, 26)
        y0 = h - r.randint(0, int(.07 * h))
        d.line([(q, y0), (q + r.randint(-4, 5), y0 - s)], fill=H.hue(((52, 70, 48), (96, 104, 58), (168, 138, 74))[r.randint(0, 3)], r.uniform(.8, 1.2)), width=1 + int(s > 16))
        if r.randint(0, 7) == 0:
            d.ellipse([q - 3, y0 - s - 3, q + 3, y0 - s + 3], fill=((232, 92, 70), (250, 220, 120), (226, 226, 244))[r.randint(0, 3)])
    return np.asarray(im, float)


def wall():
    """The whole paint, WIDE x HIGH texels, from its upper edge: the frieze, the arcade with the view in it, the parapet, the foot. The ground is at row 484."""
    r = np.random.RandomState(52)
    w, h = WIDE, HIGH
    x, y = np.broadcast_to(np.arange(w)[None, :] / M, (h, w)), np.broadcast_to((TOP - np.arange(h) / M)[:, None], (h, w))
    grain, vein = noise(r, h, w, 52, 5), np.abs(noise(r, h, w, 64, 5, 1.7) - .5)
    course, ofs = np.floor(y / .30).astype(int), (np.floor(y / .30) % 2) * .31
    block = np.floor((x + ofs) / .62).astype(int)
    tone = r.random_sample((20, 40))[np.clip(course, 0, 19), np.clip(block, 0, 39)]
    a = mix(np.zeros((h, w, 3)) + (226, 198, 156), (178, 140, 104), np.clip(grain * 2 - .5, 0, 1)) * (.84 + .24 * tone)[..., None]
    joint = (np.minimum(y % .30, .30 - y % .30) < .008) | (np.minimum((x + ofs) % .62, .62 - (x + ofs) % .62) < .008)
    a = np.where(joint[..., None], a * .6, a)
    bay = 2.5
    u = x % bay - bay / 2                                               # from the arch's middle
    rise, half, foot = 2.16, .94, .72
    q = np.where(y > rise, np.hypot(u, y - rise), np.abs(u))
    ang = (np.arctan2(y - rise, u) + 2 * math.pi) % (2 * math.pi)
    stone = np.floor(ang / (math.pi / 13)).astype(int)
    ring = (q >= half) & (q < half + .24) & (y > rise)
    wedge = np.abs(ang / (math.pi / 13) % 1 - .5) > .46
    a = np.where(ring[..., None], np.where((stone % 2 > 0)[..., None], np.asarray((236, 214, 176), float), np.asarray((188, 92, 66), float)) * (.8 + .35 * grain)[..., None] * np.where(wedge, .62, 1)[..., None], a)
    for e0, e1, k in ((half + .24, half + .265, .58), (half + .265, half + .29, 1.12)):
        a = np.where(((q >= e0) & (q < e1) & (y > rise))[..., None], a * k, a)
    land = view()
    top = int((TOP - 3.2) * M)
    seen = np.zeros((h, w, 3))
    seen[top:top + land.shape[0]] = land[:max(0, min(land.shape[0], h - top))]
    hole = (q < half) & (y > foot)
    deep = np.clip((half - q) / .10, 0, 1)                              # the arch's own thickness: dark on the left, lit on the right
    a = np.where(hole[..., None], np.where((deep < 1)[..., None], np.asarray((206, 172, 130), float) * np.where(u > 0, .95, .42)[..., None] * (.85 + .3 * grain)[..., None], seen), a)
    for k in range(9):                                                  # columns before the piers
        H.column(a, int(round(k * bay * M)), int((TOP - rise - .06) * M), int((TOP - foot) * M), ((196, 172, 150), (158, 96, 84))[k % 2], r)
    for k in range(8):                                                  # a roundel of colored marble between the arches
        cx = (k + 1) * bay
        for rad, c in ((.215, H.GOLD2), (.20, H.GOLD), (.175, ((52, 84, 112), (116, 46, 50), (48, 92, 74))[k % 3])):
            m = np.hypot(x - cx, y - 3.05) < rad
            a = np.where(m[..., None], np.asarray(c, float) * (.8 + .7 * np.clip(.3 - vein, 0, .3) / .3 * (rad < .2) + .25 * (rad >= .2))[..., None], a)
    # the parapet: a rail, small columns, a foot
    low = (y <= foot) & (y > .16)
    p = (x % .25) / .25 - .5
    thick = .26 + .10 * np.sin((y - .2) / .5 * math.pi * 2) ** 2
    bal = np.abs(p) < thick
    a = np.where(low[..., None], np.where(bal[..., None], np.asarray((232, 210, 176), float) * np.clip(1.06 - 1.5 * np.abs(p + .09), .3, 1.1)[..., None], np.asarray((62, 52, 60), float)), a)
    for y0, y1, c, k in ((.62, .74, (238, 218, 184), 1), (.60, .62, (110, 86, 70), 1), (.14, .20, (222, 198, 160), 1), (-1, .14, (150, 124, 100), 1)):
        m = (y > y0) & (y <= y1)
        a = np.where(m[..., None], np.asarray(c, float) * (.82 + .32 * grain)[..., None], a)
    a[int((TOP - .74) * M)] = (255, 244, 214)
    band = Image.new("RGB", (w, int(.52 * M)))
    H.frieze(ImageDraw.Draw(band), w, 0, band.size[1] - 1, (30, 58, 98))
    a[:band.size[1]] = np.asarray(band, float)
    return np.clip(a, 0, 255)


# ---------------------------------------------------------------------- the pack, as ab_hall.py makes it

def make_pack(path, pictures=None):
    a, body = wall() * (248 / 255), {}
    if pictures:
        Image.fromarray(a.astype(np.uint8)).save(os.path.join(pictures, "wall.png"))
    for lv in range(LEVELS):
        t, n = GEN.to_texels(a), ACROSS >> lv
        for k in range(PIECES):
            q = t[:, k * n * STEP:(k + 1) * n * STEP + 1]
            assert q.shape == (n * STEP + 1, n * STEP + 1)
            body[k, lv] = GEN.cut(q, n, n)
        a = GEN.next_level(a)
    head, at = b"", FIRST
    for k in range(PIECES):
        offs = []
        for lv in range(LEVELS):
            offs.append(at)
            at += len(body[k, lv])
        head += struct.pack(">12I", ACROSS, ACROSS, LEVELS, int(SIZE * 32), *(offs + [0] * (8 - LEVELS))) + bytes(16)
    assert at == FIRST + TILES * 2048
    body = b"".join(body[k, lv] for k in range(PIECES) for lv in range(LEVELS))
    total = int(np.frombuffer(body, ">u4").sum(dtype=np.uint64)) & 0xFFFFFFFF
    head = b"PMMT" + struct.pack(">7I", 1, 2048, 32, PIECES, TILES, at, total) + head
    open(path, "wb").write(head + bytes(FIRST - len(head)) + body)
    return at, total


if __name__ == "__main__":
    size, total = make_pack(os.path.join(sys.argv[1], "ab_wall.mtx"), sys.argv[2] if len(sys.argv) == 3 else None)
    print("the painted wall: %d surfaces, %d tiles, %d bytes, checksum %08X" % (PIECES, TILES, size, total))

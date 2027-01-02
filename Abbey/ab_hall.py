#!/usr/bin/env python3
"""ab_hall.py - the long hall, the third act: its paint, its dark and its lamps

  python -I ab_hall.py <folder> [pictures]      writes ab_hall.mtx (the paint) and ab_hall.bin (the rest); with a second folder the paint as pictures too

THE IDEA of pictures far larger than the texture memory, cut into tiles and loaded as the view needs them, was demonstrated on the Nintendo 64 by James
Lambert in "megatextures"; the credit in full is CREDIT below, and it hangs in the hall. None of his code, tools or art is here.
THE PAINT is drawn by the rules in this file and nothing else: no picture is read, every stroke comes from a generator with a fixed seed, no clock is
asked. So the same versions of numpy and Pillow (the letters' shapes are Pillow's) give the same bytes every time. Font: Lato (OFL.txt).
THE PACK is the MegaTexture demo's, version 1 (mt_gen.py describes it), and is drawn by the same engine. A wall, the floor and the
ceiling are painted in one piece and have their coarser levels made in one piece; then each is cut in two surfaces, which share the texels where they meet.

ab_hall.bin, big-endian: 640 bytes, the sixteen lamps' ways (ab_lists.n64rsp); the number of slabs; that of the meshes behind them; 2 words 0; then
each mesh as ab_scene.bin has it: 4 words (0, vertices, triangles, 0), the vertices, 16 bytes each (x y z in 128ths of a meter, s, t, color, normal, 0),
the triangles, 8 bytes each. A slab is two meshes: with a grid, for the lamps' light, and with its edge alone, for where no lamp is. The last is the beam.
"""
import importlib.util
import math
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))


def load(path):
    spec = importlib.util.spec_from_file_location(os.path.basename(path)[:-3], os.path.join(HERE, path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


COUNT, GEN = load("ab_count.py"), load("mt_gen.py")
SURFACES, CREDIT = COUNT.SURFACES, GEN.CREDIT
STEP, TILE_BYTES = 31, 2048
TILES = sum((s[4] >> k) * (s[5] >> k) for s in SURFACES for k in range(s[6]))
FIRST = (32 + 64 * len(SURFACES) + TILE_BYTES - 1) // TILE_BYTES * TILE_BYTES
BYTES = FIRST + TILES * TILE_BYTES


# ---------------------------------------------------------------------- the painter's tools

def noise(r, h, w, cell, octaves=4, stretch=1.0):
    """smooth noise, 0 to 1: lattices of random numbers, each half as wide as the last"""
    out, total, a = np.zeros((h, w)), 0.0, 1.0
    for _ in range(octaves):
        cy, cx = max(cell, 2.0), max(cell * stretch, 2.0)
        g = r.random_sample((int(h / cy) + 3, int(w / cx) + 3))
        y, x = np.arange(h) / cy, np.arange(w) / cx
        iy, ix = y.astype(int), x.astype(int)
        fy, fx = (y - iy)[:, None], (x - ix)[None, :]
        fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
        top = g[iy][:, ix] * (1 - fx) + g[iy][:, ix + 1] * fx
        low = g[iy + 1][:, ix] * (1 - fx) + g[iy + 1][:, ix + 1] * fx
        out += a * (top * (1 - fy) + low * fy)
        total, a, cell = total + a, a / 2, cell / 2
    return out / total


def mix(a, b, f):
    return a + (np.asarray(b, float) - a) * (f[..., None] if isinstance(f, np.ndarray) else f)


def blur(a, n):
    for axis in (0, 1):
        p = np.concatenate([np.take(a, [0] * (n + 1), axis), a, np.take(a, [-1] * n, axis)], axis)
        c = np.cumsum(p, axis)
        k = a.shape[axis]
        a = (np.take(c, range(2 * n + 1, 2 * n + 1 + k), axis) - np.take(c, range(0, k), axis)) / (2 * n + 1)
    return a


def hue(c, k):
    return tuple(int(max(0, min(255, q * k))) for q in c)


def strokes(im, target, r, layers):
    """The target painted: broad strokes first, then finer ones, each along the shapes, with a light and a dark bristle at its sides."""
    h, w = target.shape[:2]
    lum = blur(target.mean(2), 4)
    gy, gx = np.gradient(lum)
    gx, gy = blur(gx, 6), blur(gy, 6)
    way = np.arctan2(gx, -gy)                               # across the slope of the brightness
    flat = np.hypot(gx, gy) < .12
    d = ImageDraw.Draw(im)
    for length, width, every, spread in layers:
        n = int(w * h / (length * width) * every)
        xs, ys = r.randint(0, w, n), r.randint(0, h, n)
        turn, light, tone = r.normal(0, .22, n), r.normal(1, spread, n), r.normal(0, spread * 90, (n, 3))
        for k in range(n):
            x, y = int(xs[k]), int(ys[k])
            a = turn[k] * 1.5 if flat[y, x] else way[y, x] + turn[k]
            c = tuple(int(max(0, min(255, q * light[k] + t))) for q, t in zip(target[y, x], tone[k]))
            dx, dy = math.cos(a) * length / 2, math.sin(a) * length / 2
            d.line([(x - dx, y - dy), (x + dx, y + dy)], fill=c, width=width)
            if width > 3:
                px, py = -math.sin(a) * width * .32, math.cos(a) * width * .32
                d.line([(x - dx + px, y - dy + py), (x + dx * .8 + px, y + dy * .8 + py)], fill=hue(c, .9), width=1)
                d.line([(x - dx * .7 - px, y - dy * .7 - py), (x + dx - px, y + dy - py)], fill=hue(c, 1.1), width=1)


def font(size):
    return ImageFont.truetype(os.path.join(HERE, "Lato-Regular.ttf"), size, layout_engine=ImageFont.Layout.BASIC)


# ---------------------------------------------------------------------- the two long walls

M = STEP / .25                                              # texels a meter on the walls
GOLD, GOLD2, GOLD3 = (232, 184, 84), (150, 100, 36), (255, 236, 168)


def country(r, w, h, night):
    """The land as it is to be painted: mountains on the left, a river out of them, the sea on the right."""
    x = np.arange(w)[None, :] / w
    y = 1 - np.arange(h)[:, None] / h                       # 0 at the foot, 1 at the top
    x, y = np.broadcast_to(x, (h, w)), np.broadcast_to(y, (h, w))
    horizon = .50
    up = np.clip((y - horizon) / (1 - horizon), 0, 1)
    if night:
        t = mix(mix(np.zeros((h, w, 3)) + (232, 142, 96), (122, 84, 142), np.clip(up * 2.4, 0, 1)), (30, 40, 98), np.clip(up * 1.7 - .45, 0, 1))
    else:
        t = mix(mix(np.zeros((h, w, 3)) + (252, 226, 178), (150, 198, 232), np.clip(up * 2.2, 0, 1)), (62, 118, 196), np.clip(up * 1.5 - .4, 0, 1))
    clouds = np.clip((noise(r, h, w, 90, 5, 3.2) - .50) * 5, 0, 1) * np.clip(up * 4, 0, 1)
    t = mix(t, (206, 120, 128) if night else (255, 250, 240), clouds * .8)
    sx, sy = .80, .80                                        # the sun, or the moon
    far = np.hypot((x - sx) * w, (y - sy) * h)
    t = mix(t, (250, 238, 206) if night else (255, 244, 190), np.exp(-(far / (h * .30)) ** 2) * (.55 if night else .9))
    t[far < h * .085] = (255, 250, 226)
    one = lambda cell, o=5: noise(r, 1, w, cell, o)[0]
    for i, (base, high, cell, c, c2) in enumerate(((.60, .36, 420, (118, 128, 170), (176, 176, 200)), (.55, .30, 260, (84, 104, 132), (150, 150, 158)), (.51, .17, 150, (58, 92, 84), (112, 134, 92)))):
        if night:
            c, c2 = [(74, 66, 118), (52, 52, 92), (40, 44, 62)][i], [(190, 124, 138), (128, 84, 110), (84, 68, 78)][i]
        ridge = horizon + (base - horizon) + high * (one(cell) - .28) * np.clip(1.15 - x[0] * (1.25 + i * .12), 0, 1) ** .8 - .12 * np.clip(x[0] * 2 - 1.1, 0, 1)
        face = noise(r, h, w, 60 - i * 12, 5, .5)
        lit = np.clip((np.roll(blur(np.tile(ridge, (3, 1)), 6)[1], -9) - ridge)[None, :] * 26 + (face - .5) * 2.4 + .45, 0, 1)
        m = y < ridge[None, :]
        land = mix(mix(np.zeros((h, w, 3)) + c, c2, lit), t[int(h * (1 - horizon)) - 2].mean(0), np.clip(.45 - (ridge[None, :] - y) * 1.6, 0, .45))
        if i == 0 and not night:
            land = mix(land, (250, 250, 252), np.clip((y - .74 + (face - .5) * .2) * 18, 0, 1))
        t = np.where(m[..., None], land, t)
    # the meadows, and the river through them
    shore = .60 + .045 * np.sin(y * 19) + .05 * (noise(r, h, w, 70, 3) - .5) + (horizon - y) * .28
    low = np.clip((horizon - y) / horizon, 0, 1)
    g = noise(r, h, w, 34, 5, 2.4)
    green = mix(mix(np.zeros((h, w, 3)) + ((70, 66, 58) if night else (122, 158, 78)), (134, 86, 46) if night else (206, 196, 96), np.clip(g * 2.2 - .7, 0, 1)), (36, 40, 46) if night else (50, 98, 52), low * .62)
    bed = .30 + .11 * np.sin(x * 17) + .05 * np.sin(x * 41 + 1) - .05 * x
    wide = .010 + .075 * np.clip(x / .62, 0, 1) ** 1.6
    water = np.clip((wide - np.abs(y - bed)) * 130, 0, 1)
    sea = np.clip((x - shore) * 150, 0, 1)
    ripple = noise(r, h, w, 7, 3, 9)
    wet = mix(mix(np.zeros((h, w, 3)) + ((66, 62, 116) if night else (84, 148, 186)), (206, 138, 132) if night else (196, 224, 226), np.clip(ripple * 3 - 1.25, 0, 1)), (28, 36, 76) if night else (30, 88, 130), low * .7)
    path = np.exp(-((x - sx) * w / (h * (.06 + .30 * low))) ** 2) * np.clip(ripple * 4 - 1.3, 0, 1)
    wet = mix(wet, (255, 240, 196), path)
    ground = mix(green, wet, np.maximum(water, sea))
    sand = np.clip(1 - np.abs(x - shore) * 85, 0, 1) * (1 - sea) + np.clip(1 - np.abs(np.abs(y - bed) - wide) * 60, 0, 1) * (1 - sea) * .6
    ground = mix(ground, (150, 104, 88) if night else (232, 208, 150), np.clip(sand, 0, 1))
    return np.where((y < horizon)[..., None], ground, t), bed, wide, shore


def tree(d, r, x, y, size, leaves, trunk):
    """A tree of strokes: the trunk, its boughs, the leaves from the dark ones to the light."""
    d.line([(x, y), (x + r.randint(-2, 3), y - size * .6)], fill=trunk, width=max(1, int(size * .07)))
    for k in range(3):
        a = -math.pi / 2 + (k - 1) * .6 + r.normal(0, .15)
        d.line([(x, y - size * .4), (x + math.cos(a) * size * .4, y - size * .4 + math.sin(a) * size * .4)], fill=trunk, width=max(1, int(size * .035)))
    n = int(50 + size * 2.2)
    for k in range(n):
        f = k / n
        a, b = r.uniform(0, 2 * math.pi), math.sqrt(r.uniform(0, 1)) * (1 - f * .25)
        px, py = x + math.cos(a) * b * size * .42 - f * size * .05, y - size * .74 + math.sin(a) * b * size * .36 - f * size * .06
        s = max(1.5, size * r.uniform(.03, .07))
        t = r.uniform(-1, 1)
        d.line([(px - s, py - s * t * .6), (px + s, py + s * t * .6)], fill=hue(leaves[min(int(f * len(leaves)), len(leaves) - 1)], r.uniform(.85, 1.15)), width=max(1, int(s * .9)))


def spiral(d, x, y, size, side, turn, width, c):
    p = []
    for k in range(40):
        a, q = turn + side * k * .21, size * (1 - k / 44)
        p.append((x + math.cos(a) * q, y + math.sin(a) * q))
    d.line(p, fill=c, width=width, joint="curve")


def frieze(d, w, y0, y1, ground):
    """Gold scrolls along a colored band, 1 meter a leaf."""
    d.rectangle([0, y0, w, y1], fill=ground)
    for y, t in ((y0, 5), (y1 - 5, 5)):
        d.rectangle([0, y, w, y + t], fill=GOLD)
        d.line([(0, y + t), (w, y + t)], fill=GOLD2, width=1)
    mid, size = (y0 + y1) / 2, (y1 - y0) * .27
    for k in range(int(w / M * 2) + 1):
        x, s = (k + .5) * M / 2, 1 if k % 2 else -1
        for o, c in ((2, GOLD2), (0, GOLD), (-1, GOLD3)):
            spiral(d, x + o, mid + o, size, s, math.pi * (.5 if s > 0 else 1.5), 3 if o >= 0 else 1, c)
        for t in range(5):                                  # a leaf between two scrolls
            a = s * (-.9 + t * .45)
            d.line([(x + M / 4, mid), (x + M / 4 + math.sin(a) * size * .5, mid - s * math.cos(a) * size)], fill=GOLD if t % 2 else GOLD3, width=2)


def column(a, x, top, foot, c, r):
    """A painted column round x: fluted, its light from the left, gold at the head and the foot."""
    half = int(.20 * M)
    x0, x1 = max(x - half, 0), min(x + half + 1, a.shape[1])
    t = (np.arange(x0, x1) - x) / half
    shade = np.clip(1.10 - .62 * np.abs(t + .32), .30, 1.15) * (1 + .13 * np.cos(t * math.pi * 7))
    grain = noise(r, foot - top, x1 - x0, 60, 4, .25)
    a[top:foot, x0:x1] = np.clip(np.asarray(c, float) * (shade[None, :, None] * (.82 + .36 * grain[..., None])), 0, 255)
    w = a.shape[1]
    for y0, y1, grow, gold in ((top, top + 34, 9, 1), (top + 34, top + 41, 4, .8), (foot - 30, foot - 12, 7, .95), (foot - 12, foot, 12, .8)):
        g0, g1 = max(x - half - grow, 0), min(x + half + grow + 1, w)
        t = (np.arange(g0, g1) - x) / (half + grow)
        v = np.clip(1.12 - .7 * np.abs(t + .3), .3, 1.2)[None, :] * (1 - .35 * ((np.arange(y0, y1) - y0) / (y1 - y0)) ** 2)[:, None]
        a[y0:y1, g0:g1] = np.clip(np.asarray(GOLD, float) * (v * gold)[..., None] * 1.1, 0, 255)
    for k in range(-2, 3):                                  # leaves on the capital
        cx = x + k * (half + 6) // 2
        for y in range(top + 6, top + 32):
            e = int(5 * math.sin((y - top - 6) / 26 * math.pi)) + 1
            if 0 <= cx - e and cx + e < w:
                a[y, cx - e:cx + e] = np.asarray(GOLD3 if (y + k) % 7 else GOLD2, float) * .9


def dado(a, r, top, foot, colors):
    """Panels of marble between gold frames, 1 meter each, over a plinth."""
    h, w = foot - top, a.shape[1]
    vein = np.abs(noise(r, h, w, 46, 5, 1.6) - .5)
    for k in range(int(round(w / M))):
        x0, x1 = int(k * M), min(int((k + 1) * M), w)
        c = np.asarray(colors[k % len(colors)], float)
        v = vein[:, x0:x1]
        p = mix(np.zeros((h, x1 - x0, 3)) + c, c * .45 + 130, np.clip(1 - v * 26, 0, 1) * .75) * (.80 + .9 * np.clip(v, 0, .35))[..., None]
        a[top:foot, x0:x1] = np.clip(p, 0, 255)
        for o, g in ((7, GOLD2), (9, GOLD), (11, GOLD3), (12, GOLD2)):
            for y in (top + o, foot - 17 - o):
                a[y:y + 1, x0 + o:x1 - o] = g
            for x in (x0 + o, x1 - 1 - o):
                a[top + o:foot - 16 - o, x:x + 1] = g
    a[top:top + 5], a[foot - 16:foot] = GOLD, (58, 48, 50)
    a[foot - 16:foot - 13] = GOLD2
    a[top + 5:top + 7] = GOLD2


def long_wall(seed, night):
    """A wall 32 meters long: the painted land, seen between painted columns."""
    r = np.random.RandomState(seed)
    w, h = 128 * STEP + 1, 16 * STEP + 1
    top, foot = int(.55 * M), int(3.1 * M)                   # of the land, from the ceiling
    t, bed, wide, shore = country(r, w, foot - top, night)
    im = Image.fromarray(np.clip(t, 0, 255).astype(np.uint8))
    strokes(im, t, r, ((44, 13, 2.2, .07), (24, 7, 2.4, .08), (13, 4, 2.2, .09), (7, 2, 1.1, .11)))
    d = ImageDraw.Draw(im)
    if not night:
        greens, trunk = ((34, 66, 40), (54, 100, 48), (92, 142, 62), (160, 188, 92)), (74, 52, 38)
    else:
        greens, trunk = ((72, 34, 34), (128, 58, 34), (190, 94, 36), (240, 158, 60)), (40, 30, 36)
    hh = foot - top
    for _ in range(620 if night else 0):                    # stars
        x, y, s = r.randint(0, w), int(hh * .36 * r.uniform(0, 1) ** 1.3), r.choice((0, 1, 2), p=(.55, .33, .12))
        if math.hypot(x - .8 * w, y - .2 * hh) > hh * .16:
            d.line([(x - s, y), (x + s, y)], fill=(255, 246, 214))
            d.line([(x, y - s), (x, y + s)], fill=(255, 246, 214))
    some = []
    for _ in range(330):
        y = .06 + .41 * r.uniform(0, 1) ** .7
        some.append((y, r.uniform(0, .97)))
    for y, x in sorted(some, reverse=True):                 # the far ones first
        row, col = int((1 - y) * hh), int(x * w)
        if col >= w or x > shore[row, col] - .012 or abs(y - bed[row, col]) < wide[row, col] + .012:
            continue
        tree(d, r, col, row, 16 + 105 * (.5 - y) ** 1.1 * 2.2 * r.uniform(.75, 1.25), greens, trunk)
    for _ in range(5200):                                   # grass and flowers, in front
        y, x = r.uniform(0, .26), r.uniform(0, .97)
        row, col = int((1 - y) * hh), int(x * w)
        if x > shore[row, col] - .01 or abs(y - bed[row, col]) < wide[row, col] + .01:
            continue
        s = 3 + (1 - y / .26) * 9
        d.line([(col, row), (col + r.randint(-3, 4), row - s)], fill=hue(greens[r.randint(1, 4)], r.uniform(.8, 1.2)), width=1 + int(s > 9))
        if r.randint(0, 4) == 0:
            c = ((226, 60, 48), (250, 214, 90), (236, 238, 246), (150, 110, 214))[r.randint(0, 4)]
            d.ellipse([col - 2, row - s - 2, col + 2, row - s + 2], fill=hue(c, .8 if night else 1))
    for k in range(7 if not night else 11):                 # sails, by night with a lantern
        x, y = r.uniform(.70, .98), r.uniform(.30, .47)
        px, py, s = x * w, (1 - y) * hh, 12 + (.5 - y) * 170
        d.polygon([(px - s * .5, py), (px + s * .5, py), (px + s * .36, py + s * .16), (px - s * .36, py + s * .16)], fill=(70, 44, 36))
        d.polygon([(px, py - s), (px, py - 2), (px + s * .45, py - 2)], fill=(196, 150, 140) if night else (252, 246, 230))
        d.polygon([(px - 1, py - s * .9), (px - 1, py - 2), (px - s * .34, py - 2)], fill=(150, 108, 116) if night else (226, 212, 190))
        if night:
            d.ellipse([px - 3, py - s * .3 - 3, px + 3, py - s * .3 + 3], fill=(255, 226, 140))
    a = np.zeros((h, w, 3))
    a[top:foot] = np.asarray(im, float)
    band = Image.new("RGB", (w, top))
    frieze(ImageDraw.Draw(band), w, 0, top - 1, (34, 46, 92) if night else (120, 30, 34))
    a[:top] = np.asarray(band, float)
    dado(a, r, foot, h, ((58, 74, 116), (106, 62, 92)) if night else ((132, 52, 44), (54, 96, 74)))
    for k in range(9):
        column(a, int(round(k * 4 * M)), top, foot, (150, 158, 196) if night else (226, 206, 176), r)
    return a


# ---------------------------------------------------------------------- the floor, the ceiling, the two ends, the board

def floor_():
    """8 by 32 meters of marble: slabs of 1 meter in two colors, a border with a key pattern, a star every 8 meters."""
    r = np.random.RandomState(31)
    w, h, m = 16 * STEP + 1, 64 * STEP + 1, 62
    x, y = np.arange(w)[None, :] / m, np.arange(h)[:, None] / m
    x, y = np.broadcast_to(x, (h, w)), np.broadcast_to(y, (h, w))
    big, fine = noise(r, h, w, 70, 5), np.abs(noise(r, h, w, 38, 5) - .5)
    dark = ((np.floor(x) + np.floor(y)) % 2)[..., None]
    a = np.where(dark > 0, np.asarray((92, 48, 44), float), np.asarray((222, 206, 176), float)) * (.74 + .5 * big[..., None])
    a = mix(a, (236, 222, 200), np.clip(1 - fine * 34, 0, 1) * .55 * dark[..., 0])
    a = mix(a, (150, 120, 96), np.clip(1 - fine * 40, 0, 1) * .55 * (1 - dark[..., 0]))
    tone = r.random_sample((33, 9))[np.minimum(y.astype(int), 32), np.minimum(x.astype(int), 8)]
    a *= (.90 + .2 * tone)[..., None]
    gap = np.minimum(np.minimum(x % 1, 1 - x % 1), np.minimum(y % 1, 1 - y % 1))
    a = np.where((gap < .012)[..., None], a * .45, a)
    for k in range(4):                                      # the stars
        cy = 4 + 8 * k
        q, t = np.hypot(x - 4, y - cy), np.arctan2(x - 4, y - cy)
        ring = q < 1.9
        a = np.where(ring[..., None], np.asarray((44, 62, 74), float) * (.75 + .5 * big[..., None]), a)
        for n, turn, out, c, c2 in ((8, math.pi / 8, 1.35, (150, 60, 44), (102, 36, 30)), (8, 0, 1.72, (236, 214, 160), (176, 140, 84))):
            p = (t + turn) % (2 * math.pi / n) - math.pi / n
            edge = out * .36 / (np.cos(math.pi / n - np.abs(p)) * .36 + np.sin(math.pi / n - np.abs(p)) * (1 - .36 * math.cos(math.pi / n)) / math.sin(math.pi / n) + 1e-9)
            a = np.where((q < edge)[..., None], np.where((p > 0)[..., None], np.asarray(c, float), np.asarray(c2, float)) * (.8 + .4 * big[..., None]), a)
        for q0, q1, c in ((1.84, 1.90, GOLD), (1.90, 1.94, GOLD2), (.30, .34, GOLD2)):
            a = np.where(((q >= q0) & (q < q1))[..., None], np.asarray(c, float), a)
        a = np.where((q < .30)[..., None], np.asarray((206, 168, 84), float) * (1.1 - q[..., None]), a)
    e = np.minimum(np.minimum(x, 8 - x), np.minimum(y, 32 - y))      # the border, half a meter
    a = np.where((e < .5)[..., None], np.asarray((40, 44, 52), float) * (.7 + .6 * big[..., None]), a)
    along = np.where(np.minimum(x, 8 - x) < np.minimum(y, 32 - y), y, x)
    c, d = (along * 4) % 1, (e - .10) / .30
    key = (d > 0) & (d < 1) & ((d < .18) | ((c < .2) & (d < .99)) | ((d > .82) & (c < .8)) | ((c > .6) & (c < .8) & (d > .36)) | ((d > .36) & (d < .54) & (c > .4) & (c < .8)))
    a = np.where(key[..., None], np.asarray((214, 176, 104), float) * (.8 + .35 * big[..., None]), a)
    a = np.where(((e > .46) & (e < .5))[..., None], np.asarray(GOLD, float) * .95, a)
    return a


def ceiling():
    """Night blue with gold stars between gold ribs, and a sun in every bay."""
    r = np.random.RandomState(32)
    w, h, m = 8 * STEP + 1, 32 * STEP + 1, 31
    x, y = np.arange(w)[None, :] / m, np.arange(h)[:, None] / m
    x, y = np.broadcast_to(x, (h, w)), np.broadcast_to(y, (h, w))
    a = np.asarray((26, 46, 116), float) * (.62 + .75 * noise(r, h, w, 60, 5)[..., None])
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    strokes(im, a, r, ((16, 5, 2.0, .08), (8, 3, 1.5, .1)))
    d = ImageDraw.Draw(im)

    def star(cx, cy, s, n, c, turn=0.0):
        d.polygon([(cx + math.sin(turn + k * math.pi / n) * (s if k % 2 == 0 else s * .38), cy - math.cos(turn + k * math.pi / n) * (s if k % 2 == 0 else s * .38)) for k in range(2 * n)], fill=c)

    for _ in range(900):
        star(r.randint(0, w), r.randint(0, h), r.choice((1.5, 2.2, 3.2, 5.0), p=(.45, .3, .18, .07)), (4, 5, 8)[r.randint(0, 3)], hue(GOLD3 if r.randint(0, 2) else GOLD, r.uniform(.75, 1.05)), r.uniform(0, 1))
    for k in range(8):
        cx, cy = w / 2, (2 + 4 * k) * m
        for q, n, c in ((46, 16, GOLD2), (43, 16, GOLD), (30, 8, GOLD3)):
            star(cx, cy, q, n, c, .1 * (q == 30))
        d.ellipse([cx - 15, cy - 15, cx + 15, cy + 15], fill=GOLD2)
        d.ellipse([cx - 13, cy - 13, cx + 13, cy + 13], fill=(250, 210, 112))
    for k in range(9):                                      # the ribs, over the columns
        y0 = int(k * 4 * m)
        for o, c in ((-7, GOLD2), (-6, GOLD), (-4, (120, 30, 34)), (4, GOLD), (6, GOLD2)):
            d.rectangle([0, y0 + o, w, y0 + 7], fill=c)
        for q in range(0, w, 12):
            d.ellipse([q + 3, y0 - 2, q + 8, y0 + 3], fill=GOLD3)
    for o, c in ((0, GOLD2), (2, GOLD), (5, (120, 30, 34)), (11, GOLD), (13, GOLD2)):
        d.rectangle([0, 0, 13 - o, h], fill=c)
        d.rectangle([w - 14 + o, 0, w, h], fill=c)
    return np.asarray(im, float)


def north_wall():
    """The tree of life, gold and green on red, its boughs round the board."""
    r = np.random.RandomState(33)
    w, h = 32 * STEP + 1, 16 * STEP + 1
    a = mix(np.zeros((h, w, 3)) + (150, 40, 38), (96, 20, 30), noise(r, h, w, 110, 5))
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    strokes(im, a, r, ((26, 8, 2.0, .07), (12, 4, 1.6, .09)))
    d = ImageDraw.Draw(im)
    for j in range(9):                                      # a pattern in the ground
        for i in range(17):
            x, y = (i + .5 * (j % 2)) * 62, 20 + j * 46
            d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(190, 92, 60))
            for k in range(4):
                b = k * math.pi / 2
                d.line([(x + math.cos(b) * 5, y + math.sin(b) * 5), (x + math.cos(b) * 10, y + math.sin(b) * 10)], fill=(176, 76, 54), width=2)
    tips = []

    def bough(x, y, b, size, wide, deep):
        n = 9
        bend = r.normal(0, .07) + (.05 if b > -math.pi / 2 else -.05) * (deep > 1)
        for k in range(n):
            x2, y2 = x + math.cos(b) * size / n, y + math.sin(b) * size / n
            t = wide * (1 - k / n * .45)
            d.line([(x, y), (x2, y2)], fill=(70, 40, 28), width=max(1, int(t)))
            d.line([(x - t * .22, y - t * .1), (x2 - t * .22, y2 - t * .1)], fill=(168, 110, 58), width=max(1, int(t * .3)))
            x, y, b = x2, y2, b + bend
            if deep >= 3 and k > 2:
                tips.append((x, y, b))
        if deep < 6 and size > 14:
            for s in (-1, 1) if deep else (-1, -.45, .45, 1):
                bough(x, y, b + s * r.uniform(.35, .62), size * r.uniform(.66, .84), wide * .6, deep + 1)

    bough(w / 2, h - 112, -math.pi / 2, 120, 64, 0)
    for s in (-1, 1):
        bough(w / 2 + s * 18, h - 150, -math.pi / 2 + s * 1.05, 190, 40, 1)
        bough(w / 2 + s * 30, h - 125, -math.pi / 2 + s * 1.32, 230, 30, 1)
    for k in r.permutation(len(tips)):
        x, y, b = tips[k]
        for s in (-1, 1):
            q, t = b + s * r.uniform(.5, 1.2), r.uniform(7, 13)
            x2, y2 = x + math.cos(q) * t, y + math.sin(q) * t
            c = ((46, 92, 50), (84, 136, 60), (150, 176, 78), (214, 190, 90))[r.randint(0, 4)]
            nx, ny = -math.sin(q) * t * .26, math.cos(q) * t * .26
            d.polygon([(x, y), ((x + x2) / 2 + nx, (y + y2) / 2 + ny), (x2, y2), ((x + x2) / 2 - nx, (y + y2) / 2 - ny)], fill=c)
            d.line([(x, y), (x2, y2)], fill=hue(c, .6), width=1)
        if r.randint(0, 9) == 0:
            d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=GOLD2)
            d.ellipse([x - 5, y - 6, x + 4, y + 4], fill=GOLD)
            d.ellipse([x - 3, y - 4, x, y - 1], fill=GOLD3)
    b = np.asarray(im, float).copy()
    b[:, w // 2:] = b[:, w // 2::-1]                        # both halves the same, as such trees are
    top, foot = int(.55 * M), int(3.1 * M)
    band = Image.new("RGB", (w, top))
    frieze(ImageDraw.Draw(band), w, 0, top - 1, (26, 60, 52))
    b[:top] = np.asarray(band, float)
    dado(b, r, foot, h, ((54, 96, 74), (132, 52, 44)))
    x0, x1, y0, y1 = int(3 * M) - 14, int(5 * M) + 14, int(1.5 * M) - 14, int(3.5 * M) + 14     # the frame the board hangs in
    b[y0:y1, x0:x1] = (40, 26, 22)
    for o, c in ((0, GOLD2), (2, GOLD), (7, GOLD3), (9, GOLD2)):
        b[y0 + o:y1 - o, x0 + o:x1 - o] = c
    b[y0 + 11:y1 - 11, x0 + 11:x1 - 11] = (40, 26, 22)
    for x in (0, 8 * M):
        column(b, int(round(x)), top, foot, (226, 206, 176), r)
    return b


def south_wall():
    """A painted door under a painted arch, 16 millimeters a texel."""
    r = np.random.RandomState(34)
    w, h, m = 16 * STEP + 1, 8 * STEP + 1, 62
    a = mix(np.zeros((h, w, 3)) + (176, 150, 112), (122, 98, 74), noise(r, h, w, 60, 5))
    x, y = np.broadcast_to((np.arange(w) / m - 4)[None, :], (h, w)), np.broadcast_to((4 - np.arange(h) / m)[:, None], (h, w))
    row = np.floor(y / .4)
    gap = np.minimum(y % .4, .4 - y % .4) < .018
    gap |= np.minimum((x + row % 2 * .4) % .8, .8 - (x + row % 2 * .4) % .8) < .018
    a = np.where(gap[..., None], a * .55, a * (.86 + .28 * r.random_sample((11, 24))[row.astype(int), np.floor((x + row % 2 * .4) / .8).astype(int) + 8])[..., None])
    q = np.where(y > 2.0, np.hypot(x, y - 2.0), np.abs(x))
    ang = np.floor((np.arctan2(y - 2.0, x) + 8 * math.pi) / (math.pi / 11)).astype(int)
    a = np.where((q < 1.45)[..., None], np.asarray((214, 190, 146), float) * np.where(y > 2.0, .84 + .2 * (ang % 2), .84 + .2 * (np.floor(y / .36) % 2))[..., None], a)
    a = np.where(((q > 1.40) & (q < 1.45))[..., None], np.asarray(GOLD, float), a)
    wood = mix(np.zeros((h, w, 3)) + (128, 76, 40), (74, 40, 24), noise(r, h, w, 9, 4, .3) * .7 + noise(r, h, w, 60, 3, .2) * .4)
    wood = np.where((np.abs((x * 4) % 1 - .5) > .46)[..., None], wood * .45, wood)
    a = np.where((q < 1.1)[..., None], wood, a)
    a = np.where(((q < 1.1) & ((np.abs(y - .5) < .07) | (np.abs(y - 2.0) < .07)) & (np.abs(x) < 1.02))[..., None], np.asarray((52, 50, 56), float), a)
    a = np.where(((q > 1.06) & (q < 1.12) | (np.abs(x) < .012) & (q < 1.1))[..., None], np.asarray((34, 22, 18), float), a)
    for s in (-1, 1):
        k = np.hypot(x - s * .16, y - 1.1)
        a = np.where(((k > .06) & (k < .095))[..., None], np.asarray(GOLD, float), a)
    return np.clip(a, 0, 255)


def words(d, text, f, x, y, wide, c, lead):
    line = ""
    for word in text.split():
        if d.textlength(line + word, font=f) > wide:
            d.text((x, y), line.rstrip(), font=f, fill=c)
            line, y = "", y + lead
        line += word + " "
    d.text((x, y), line.rstrip(), font=f, fill=c)
    return y + lead


def board():
    """The board of small print, 6 1/2 feet wide: the credit, word for word, and what the hall is made of."""
    r = np.random.RandomState(35)
    w = 16 * STEP + 1
    a = mix(np.zeros((w, w, 3)) + (244, 230, 196), (222, 200, 156), noise(r, w, w, 120, 5))
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for o, c in ((0, (70, 40, 28)), (8, GOLD2), (10, GOLD), (14, GOLD2)):
        d.rectangle([o, o, w - 1 - o, w - 1 - o], outline=c, width=8 if o == 0 else 4 if o == 10 else 2)
    ink, red = (38, 26, 22), (150, 34, 28)
    t = "The Long Hall"
    f = font(36)
    d.text(((w - d.textlength(t, font=f)) / 2, 20), t, font=f, fill=red)
    d.line([(60, 69), (w - 60, 69)], fill=GOLD2, width=2)
    f = font(17)
    y = words(d, CREDIT, f, 28, 78, w - 54, ink, 24)
    d.line([(60, y + 6), (w - 60, y + 6)], fill=GOLD2, width=2)
    y = words(d, "The paint of this hall: {:,} tiles of 32 x 32 texels on {} surfaces, {:,} bytes. The hall is 105 feet long, 26 feet wide and 13 feet high. All of it was drawn by rules, stroke by stroke.".format(TILES, len(SURFACES), BYTES), f, 28, y + 14, w - 54, ink, 24)
    words(d, "Font: Lato, SIL Open Font License 1.1", font(13), 28, y + 4, w - 54, ink, 17)
    return np.asarray(im, float)


# ---------------------------------------------------------------------- the pack

def parts():
    """Every painted piece: its numbers of the surfaces cut from it, in order along the way it is cut, and that way (0 down, 1 across)."""
    return ((long_wall(21, 0), (0, 1), 1), (long_wall(22, 1)[:, ::-1], (2, 3), 1), (floor_(), (4, 5), 0), (ceiling()[::-1], (6, 7), 0),
            (north_wall(), (8,), 1), (south_wall(), (9,), 1), (board(), (10,), 1))


def make_pack(path, pictures=None):
    body = {}
    for a, which, axis in parts():
        a = a * (248 / 255)
        for lv in range(SURFACES[which[0]][6]):
            t = GEN.to_texels(a)
            for k, s in enumerate(which):
                w, h = SURFACES[s][4] >> lv, SURFACES[s][5] >> lv
                at = (k * h * STEP, 0) if axis == 0 else (0, k * w * STEP)
                q = t[at[0]:at[0] + h * STEP + 1, at[1]:at[1] + w * STEP + 1]
                assert q.shape == (h * STEP + 1, w * STEP + 1), (s, lv, q.shape)
                body[s, lv] = GEN.cut(q, w, h)
            if pictures and lv == 0:
                Image.fromarray(np.stack([(t >> n & 31) * 255 // 31 for n in (11, 6, 1)], 2).astype(np.uint8)).save(os.path.join(pictures, "paint%d.png" % which[0]))
            a = GEN.next_level(a)
    head, at = b"", FIRST
    for s, (_, _, _, _, w, h, n, size) in enumerate(SURFACES):
        offs = []
        for lv in range(n):
            offs.append(at)
            at += len(body[s, lv])
        head += struct.pack(">12I", w, h, n, int(size * 32), *(offs + [0] * (8 - n))) + bytes(16)
    assert at == BYTES
    body = b"".join(body[s, lv] for s in range(len(SURFACES)) for lv in range(SURFACES[s][6]))
    total = int(np.frombuffer(body, ">u4").sum(dtype=np.uint64)) & 0xFFFFFFFF
    assert not (np.frombuffer(body, ">u2") == 0xF83F).any()     # a color that no texel may have (ab_hall.n64, haHoles)
    head = b"PMMT" + struct.pack(">7I", 1, TILE_BYTES, 32, len(SURFACES), TILES, BYTES, total) + head
    open(path, "wb").write(head + bytes(FIRST - len(head)) + body)
    return total


# ---------------------------------------------------------------------- the dark's slabs, the beam, the lamps

BOARD_OUT = .125                                            # how far the board stands from the wall, meters: 5 inches


def slab(corner, u, v, n, us, vs, skip=()):
    """A flat piece, seen from where n points: a grid over the steps us along u and vs along v (u x v is n), and its edge alone."""
    at = lambda a, b: tuple(corner[k] + u[k] * a + v[k] * b for k in range(3))
    grid = [at(a, b) + n for b in vs for a in us]
    w = len(us)
    tris = []
    for j in range(len(vs) - 1):
        for i in range(w - 1):
            if (i, j) not in skip:
                a = j * w + i
                tris += [(a, a + 1, a + w + 1), (a, a + w + 1, a + w)]
    if skip:                                                # with a hole its edge is the same grid
        return grid, tris, grid, tris
    ring = [(a, vs[0]) for a in us] + [(us[-1], b) for b in vs[1:]] + [(a, vs[-1]) for a in us[-2::-1]] + [(us[0], b) for b in vs[-2:0:-1]]
    left, edge, k = list(range(len(ring))), [], 0
    while len(left) > 3:                                    # corner after corner cut off, all the way round
        k %= len(left)
        a, b, c = left[k - 1], left[k], left[(k + 1) % len(left)]
        if (ring[b][0] - ring[a][0]) * (ring[c][1] - ring[b][1]) - (ring[b][1] - ring[a][1]) * (ring[c][0] - ring[b][0]) > 1e-9:
            rest = [ring[q] for q in left if q != b]
            if len({q[0] for q in rest}) > 1 and len({q[1] for q in rest}) > 1:
                edge.append((a, b, c))
                left.pop(k)
        k += 1
    edge.append(tuple(left))
    return grid, tris, [at(*q) + n for q in ring], edge


def slabs():
    """The hall in pieces of 4 meters, centered: x -4 to 4, y 0 to 4, z -16 in the north to 16. No edge is over 2.56 m: the lamps' margin is 2.6.
    Three cells to a slab, not four: the light looks the same (its mean difference is 0.008 of 1) and the dearest picture has 400 triangles less."""
    out, four = [], [0, 4 / 3, 8 / 3, 4]
    for k in range(8):
        z = 16 - 4 * k
        out.append(slab((-4, 0, z), (0, 0, -1), (0, 1, 0), (1, 0, 0), four, four))
        out.append(slab((4, 0, z - 4), (0, 0, 1), (0, 1, 0), (-1, 0, 0), four, four))
        for x in (-4, 0):
            out.append(slab((x, 0, z), (1, 0, 0), (0, 0, -1), (0, 1, 0), four, four))
        out.append(slab((-4, 4, z - 4), (1, 0, 0), (0, 0, 1), (0, -1, 0), [i * 1.6 for i in range(6)], [0, 2, 4]))
    rows = [0, .5, 2.5, 4]
    out.append(slab((-4, 0, -16), (1, 0, 0), (0, 1, 0), (0, 0, 1), [0, 1.5, 3, 4], rows, {(2, 1)}))     # the board's place is left out
    out.append(slab((0, 0, -16), (1, 0, 0), (0, 1, 0), (0, 0, 1), [0, 1, 2.5, 4], rows, {(0, 1)}))
    for x in (4, 0):
        out.append(slab((x, 0, 16), (-1, 0, 0), (0, 1, 0), (0, 0, -1), four, four))
    half = [0, .5, 1, 1.5, 2]
    g, t, e, p = slab((-1, .5, -16 + BOARD_OUT), (1, 0, 0), (0, 1, 0), (0, 0, 1), half, half)
    side = []                                               # the board's four sides, back to the wall
    for a, b, n in (((-1, 2.5), (-1, .5), (-1, 0, 0)), ((1, .5), (1, 2.5), (1, 0, 0)), ((-1, .5), (1, .5), (0, -1, 0)), ((1, 2.5), (-1, 2.5), (0, 1, 0))):
        side.append([a + (-16,) + n, b + (-16,) + n, b + (-16 + BOARD_OUT,) + n, a + (-16 + BOARD_OUT,) + n])
    for vs, ts in ((g, t), (e, p)):
        for q in side:
            vs_at = len(vs)
            vs += q
            ts += [(vs_at, vs_at + 1, vs_at + 2), (vs_at, vs_at + 2, vs_at + 3)]
    out.append((g, t, e, p))
    return out


def beam():
    """What the banner hangs from: a beam from wall to wall under the ceiling, its front, its back and its lower side, 1 meter a piece."""
    vs, ts = [], []
    for n, f in (((0, 0, 1), lambda s, t: (s, 3.82 + t * .18, 7.58)), ((0, 0, -1), lambda s, t: (-s, 3.82 + t * .18, 7.42)), ((0, -1, 0), lambda s, t: (s, 3.82, 7.42 + t * .16))):
        a = len(vs)
        for i in range(9):
            for t in (0, 1):
                vs.append(f(i - 4, t) + n + (i * 32 * 32, t * 31 * 32))
        ts += [q for i in range(8) for q in ((a + 2 * i, a + 2 * i + 2, a + 2 * i + 3), (a + 2 * i, a + 2 * i + 3, a + 2 * i + 1))]
    return vs, ts


def mesh_bytes(vs, ts):
    b = struct.pack(">4i", 0, len(vs), len(ts), 0)
    for v in vs:
        s, t = v[6:] if len(v) > 6 else (0, 0)
        b += struct.pack(">5h3B3b", *(int(round(q * 128)) for q in v[:3]), s, t, 255, 255, 255, *(int(q * 127) for q in v[3:6]))
    for t in ts:
        p = [vs[k][:3] for k in t]
        e, f = [p[1][k] - p[0][k] for k in range(3)], [p[2][k] - p[0][k] for k in range(3)]
        c = (e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0])
        assert sum(x * y for x, y in zip(c, vs[t[0]][3:6])) > 0, (p, vs[t[0]])        # it faces the way its normal points
        assert max(t) - min(t) < 32, t                          # the mesh builder's window
        b += struct.pack(">4h", *t, 0)
    assert len(b) == 16 + 16 * len(vs) + 8 * len(ts)            # as MakeMesh in ab_court.n64 reads them
    return b


# kind, x y z of the middle, the swing, meters; the reach in meters; a hue
LAMPS = ((-3.1, 1.9, 12.6, .15, .5, 1.5, 3.6, .09), (3.1, 2.0, 11.4, .15, .5, 1.5, 3.6, .58), (-.4, .8, 10.0, 1.2, .2, 1.1, 2.9, .00), (.3, 2.9, 8.4, .8, .2, .5, 3.0, .13),
         (-3.1, 2.1, 6.2, .15, .5, 1.5, 3.6, .48), (3.1, 1.8, 5.0, .15, .5, 1.5, 3.6, .05), (.9, .8, 2.6, 1.2, .2, 1.1, 2.9, .75),
         (-3.1, 1.8, -.4, .15, .5, 1.5, 3.6, .12), (3.1, 2.1, -1.6, .15, .5, 1.5, 3.6, .66), (-.8, 3.0, -3.6, 1.0, .25, 1.0, 3.2, .92),
         (-3.1, 2.0, -6.6, .15, .5, 1.5, 3.6, .55), (3.1, 1.9, -7.8, .15, .5, 1.5, 3.6, .10), (.2, .8, -9.4, 1.2, .2, 1.0, 2.9, .33),
         (-2.3, 1.9, -14.5, .25, .6, .2, 3.2, .11), (2.3, 1.9, -14.5, .25, .6, .2, 3.2, .08), (0, 3.3, -14.0, 1.1, .2, .25, 3.2, .10))


def lamps():
    court = load("ab_assets.py")
    r = np.random.RandomState(36)
    out = []
    for x, y, z, a, b, c, reach, h in LAMPS:
        k = [1 - .62 * max(0, min(q, 4 - q, 1)) for q in ((n + h * 6) % 6 for n in (5, 3, 1))]
        even = (.62 / max(.32, .3 * k[0] + .55 * k[1] + .15 * k[2])) ** .35
        turn = [int(r.choice((-1, 1))) * 64 * int(r.randint(3, 7)) for _ in range(3)]
        out.append(dict(mid=(x, y, z), swing=(a, b, c), phase=[int(q) for q in r.randint(-32768, 32768, 3)], speed=turn, g=int(round(128 / reach)), rgb=[.65 * min(1, q * even) for q in k], size=.16))
    return court.ways(out)


def rest():
    all_ = slabs()
    b = lamps() + struct.pack(">4i", len(all_), 1, 0, 0)
    for g, t, e, p in all_:
        b += mesh_bytes(g, t) + mesh_bytes(e, p)
    return b + mesh_bytes(*beam())


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    b = rest()
    open(os.path.join(sys.argv[1], "ab_hall.bin"), "wb").write(b)
    total = make_pack(os.path.join(sys.argv[1], "ab_hall.mtx"), sys.argv[2] if len(sys.argv) > 2 else None)
    print("the hall: %d surfaces, %d tiles, %d bytes, checksum %08X; %d slabs, %d bytes" % (len(SURFACES), TILES, BYTES, total, len(slabs()), len(b)))


if __name__ == "__main__":
    main()

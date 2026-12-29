# fs_assets.py - the ink in water's tables and pictures
#   python -I fs_assets.py <output folder>
# fs_pools.bin   the pools' masks, one after another, 18,432 bytes each: where water is and where stone, for the solver
#                (fs_ids.pmi, the parameter block, +28), then each pool's stones as the program draws them
# fs_look.bin    the pictures: a ball seen from above, 32 x 32 texels of 32 bits with a soft edge (4,096 bytes); marble,
#                64 x 32 x 16 bits, and the floor, the same (4,096 each); granite, 32 x 32 x 16 bits (2,048); a glow,
#                32 x 32 x 8 bits, white with its strength in the alpha (1,024)
import os
import sys
import numpy as np

N = 64
MARGIN = 4
# a pool: its stones, each (x, y, radius) in cells of the 64 x 64 grid
POOLS = [
    [(32, 20, 5.6), (18, 30, 3.7), (46, 30, 3.7)],
    [(32, 26, 4.2), (12, 15, 2.6), (52, 37, 2.6)],
    [(16, 18, 2.7), (32, 18, 2.7), (48, 18, 2.7), (24, 29, 2.7), (40, 29, 2.7), (8.5, 29, 2.7), (55, 29, 2.7)],
]


def mask(stones):
    """the pool's table: 72 rows of 256 bytes, the 4 above and below the grid being stone"""
    yy, xx = np.mgrid[0:N, 0:N]
    solid = np.ones((N + 2 * MARGIN, N + 2 * MARGIN), bool)
    inside = np.zeros((N, N), bool)
    inside[0] = inside[-1] = inside[:, 0] = inside[:, -1] = True      # the pool's wall
    for x, y, r in stones:
        inside |= (xx - x) ** 2 + (yy - y) ** 2 <= r * r
    solid[MARGIN:-MARGIN, MARGIN:-MARGIN] = inside
    walls = np.zeros(solid.shape, int)
    s = solid.astype(int)
    walls[1:-1, 1:-1] = s[:-2, 1:-1] + s[2:, 1:-1] + s[1:-1, :-2] + s[1:-1, 2:]
    walls[solid] = 0
    if walls.max() > 3:
        raise SystemExit("a cell of water with stone on all four sides")
    out = b""
    for y in range(N + 2 * MARGIN):
        row = slice(MARGIN, -MARGIN)
        out += (walls[y, row] * 64).astype(np.uint8).tobytes()
        out += np.where(solid[y, row], 0, 64).astype(np.uint8).tobytes()
        out += np.where(solid[y, row], 0xFFFF, 0).astype(">u2").tobytes()
    return out


def noise(size, seed, octaves):
    """smooth noise that repeats, 0 to 1"""
    rng = np.random.default_rng(seed)
    total = np.zeros((size, size))
    for k in range(octaves):
        n = 4 << k
        g = rng.random((n, n))
        t = np.arange(size) * n / size
        i = t.astype(int)
        f = t - i
        f = f * f * (3 - 2 * f)
        a = g[i][:, i] * (1 - f) + g[i][:, (i + 1) % n] * f
        b = g[(i + 1) % n][:, i] * (1 - f) + g[(i + 1) % n][:, (i + 1) % n] * f
        total += (a * (1 - f[:, None]) + b * f[:, None]) / 2 ** k
    total -= total.min()
    return total / total.max()


def stone():
    """a ball lit from the upper left, speckled, with an edge of one texel"""
    n = 32
    yy, xx = np.mgrid[0:n, 0:n]
    x = (xx - 15.5) / 15.0
    y = (yy - 15.5) / 15.0
    r = np.sqrt(x * x + y * y)
    z = np.sqrt(np.clip(1 - r * r, 0, 1))
    light = np.clip(-0.45 * x - 0.55 * y + 0.70 * z, 0, 1)
    shine = np.clip(-0.28 * x - 0.34 * y + 0.90 * z, 0, 1) ** 40
    grain = 0.72 + 0.42 * noise(n, 5, 3) + 0.10 * (noise(n, 9, 3) > 0.62)
    base = np.array([150, 142, 130.0])
    c = (base * ((0.22 + 0.95 * light) * grain)[..., None]) + 150 * shine[..., None]
    a = np.clip((1.0 - r) * 15 + 0.5, 0, 1) * 255
    return np.dstack([np.clip(c, 0, 255), a]).astype(np.uint8).tobytes()


def rgba16(c):
    """an array of h x w x 3, 0 to 255, with a pattern that hides the steps of 5 bits"""
    h, w = c.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    bayer = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])[yy & 3, xx & 3][..., None]
    v = np.clip(c + bayer * 0.5, 0, 255).astype(int) >> 3
    return ((v[..., 0] << 11) | (v[..., 1] << 6) | (v[..., 2] << 1) | 1).astype(">u2").tobytes()


def smaller(c, k):
    """k x k elements averaged into one"""
    h, w = c.shape[:2]
    return c.reshape(h // k, k, w // k, k, 3).mean(axis=(1, 3))


def vein(phase, width):
    """1 on a thin line wherever the phase crosses a whole number, 0 away from it"""
    d = np.abs(phase - np.round(phase))
    return np.clip(1 - d / width, 0, 1)[..., None]


def marble():
    """cream with grey and gold veins; repeats both ways"""
    n = noise(256, 21, 3)
    m = noise(256, 22, 3)
    yy, xx = np.mgrid[0:256, 0:256] / 256
    c = np.array([226, 220, 208.0]) * (0.84 + 0.18 * m[..., None])
    grey = np.clip(vein(xx + yy + 0.9 * n, 0.030) + 0.35 * vein(xx + yy + 0.9 * n, 0.16), 0, 1) * 0.55
    c = c * (1 - grey) + np.array([120, 120, 128.0]) * grey
    gold = vein(xx - yy + 0.8 * m + 0.4, 0.018) * 0.7
    c = c * (1 - gold) + np.array([176, 126, 50.0]) * gold
    return rgba16(smaller(c, 4)[::2])


def floor():
    """two tiles, dark green and dark red marble, with a gold line round each"""
    c = np.zeros((32, 64, 3))
    for k, base in enumerate(([30, 70, 64.0], [84, 38, 40.0])):
        n = noise(128, 31 + k, 3)
        v = vein(2.0 * n, 0.06) * 0.35
        t = smaller(np.array(base) * (0.7 + 0.6 * n[..., None]) * (1 - v) + 150 * v, 4)
        t[0] = t[-1] = [112, 88, 46]
        t[:, 0] = t[:, -1] = [112, 88, 46]
        c[:, 32 * k:32 * k + 32] = t
    return rgba16(c)


def granite():
    g = noise(128, 41, 2)
    h = np.random.default_rng(7).random((32, 32, 1))
    c = smaller(np.array([150, 143, 135.0]) * (0.78 + 0.4 * g[..., None]), 4)
    return rgba16(c * (0.86 + 0.22 * h))


def glow():
    yy, xx = np.mgrid[0:32, 0:32]
    r = np.sqrt((xx - 15.5) ** 2 + (yy - 15.5) ** 2) / 15.5
    a = np.clip(1 - r, 0, 1) ** 2.2 * 0.85 + np.clip(1 - r * 3.5, 0, 1) * 0.4
    return (0xF0 | np.clip(a * 15.99, 0, 15).astype(int)).astype(np.uint8).tobytes()


def main():
    out = sys.argv[1]
    data = b"".join(mask(p) for p in POOLS)
    for p in POOLS:                                   # 8 places of four halves: x, y, radius in 1/64ths of a cell, 1
        rec = np.zeros((8, 4), int)
        for k, (x, y, r) in enumerate(p):
            rec[k] = (round(x * 64), round(y * 64), round(r * 64), 1)
        data += rec.astype(">i2").tobytes()
    open(os.path.join(out, "fs_pools.bin"), "wb").write(data)
    open(os.path.join(out, "fs_look.bin"), "wb").write(stone() + marble() + floor() + granite() + glow())
    print("%d pool(s), %d bytes" % (len(POOLS), len(data)))


main()

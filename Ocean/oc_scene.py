"""oc_scene.py - what stands and floats in the sea: the rock with its lighthouse, the boat, the buoy; and the three pictures

The light of the low sun and of the sky is worked into the vertices' colours. One unit is a metre; the sun stands towards -z.
"""
import math

import numpy as np

SUN = np.array([0.12, 0.13, -1.0]) / np.linalg.norm([0.12, 0.13, -1.0])
SUNLIGHT = np.array([1.00, 0.66, 0.36])
SKYLIGHT = np.array([0.50, 0.42, 0.52])
SEALIGHT = np.array([0.22, 0.20, 0.27])


def lit(colour, n, sun=1.0):
    n = np.asarray(n, float)
    n = n / max(np.linalg.norm(n), 1e-9)
    up = 0.5 + 0.5 * n[1]
    light = SKYLIGHT * up + SEALIGHT * (1 - up) + SUNLIGHT * 0.95 * max(0.0, float(n @ SUN)) * sun
    return np.asarray(colour) * light


def flat(m, points, colour, sun=1.0, both=False):
    """A flat piece, counter-clockwise from its front, in one colour."""
    p = [np.asarray(v, float) for v in points]
    n = np.cross(p[1] - p[0], p[2] - p[0])
    m.add(*[(v, lit(colour, n, sun), (0, 0)) for v in p])
    if both:
        m.add(*[(v, lit(colour, -n, sun), (0, 0)) for v in p[::-1]])


def ring(x, z, r, y, n, turn=0.0):
    return [np.array([x + r * math.sin(turn + 2 * math.pi * i / n), y, z + r * math.cos(turn + 2 * math.pi * i / n)]) for i in range(n)]


def drum(m, x, z, y0, r0, y1, r1, n, colour, top=False, glow=None, turn=0.0):
    """A round piece between two heights, smoothly lit; glow: its own colour, unlit."""
    a, b = ring(x, z, r0, y0, n, turn), ring(x, z, r1, y1, n, turn)
    tilt = (r0 - r1) / (y1 - y0)

    def corner(p):
        out = np.array([p[0] - x, 0.0, p[2] - z])
        out = out / max(np.linalg.norm(out), 1e-9)
        c = np.asarray(glow) if glow is not None else lit(colour, out + [0, tilt, 0])
        return p, c, (0, 0)
    for i in range(n):
        j = (i + 1) % n
        if r1 < 1e-6:
            m.add(corner(a[i]), corner(a[j]), (b[i], corner(a[i])[1] * 0.5 + corner(a[j])[1] * 0.5, (0, 0)))
        else:
            m.add(corner(a[i]), corner(a[j]), corner(b[j]), corner(b[i]))
    if top:
        c = lit(colour, [0, 1, 0]) if glow is None else np.asarray(glow)
        for i in range(1, n - 1):
            m.add((b[0], c, (0, 0)), (b[i], c, (0, 0)), (b[i + 1], c, (0, 0)))


def box(m, lo, hi, colour):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    for f in (((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)), ((x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)),
              ((x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)), ((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)),
              ((x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0))):
        flat(m, f, colour)


def rock(m):
    """A rock of 40 by 30 units, 11 high, its top cut flat for the tower."""
    r = np.random.default_rng(5)
    n = 18
    levels = ((-5.0, 1.12), (0.6, 1.0), (4.0, 0.80), (8.0, 0.55), (10.6, 0.34))
    pts = []
    wob = 1 + 0.22 * np.array([math.sin(3 * a + 1) * 0.6 + math.sin(5 * a + 2) * 0.4 for a in np.arange(n) * 2 * math.pi / n])
    for y, s in levels:
        row = []
        for i in range(n):
            a = 2 * math.pi * i / n
            k = s * wob[i] * (1 + r.uniform(-0.13, 0.13))
            h = y + (r.uniform(-1.1, 1.1) if 0 < y < 10 else 0)
            row.append(np.array([20 * k * math.sin(a), h, 15 * k * math.cos(a)]))
        pts.append(row)
    for j in range(len(levels) - 1):
        for i in range(n):
            k = (i + 1) % n
            c = np.array([0.50, 0.44, 0.42]) * r.uniform(0.80, 1.12) * (0.55 if j == 0 else 1.0)
            flat(m, (pts[j][i], pts[j][k], pts[j + 1][k]), c)
            flat(m, (pts[j][i], pts[j + 1][k], pts[j + 1][i]), c * r.uniform(0.9, 1.08))
    top = pts[-1]
    mid = np.mean(top, 0)
    for i in range(n):
        flat(m, (mid, top[i], top[(i + 1) % n]), (0.46, 0.45, 0.38))


def lighthouse(m):
    """The rock and the tower: five bands of white and red, a gallery, the lamp's room, a cap; a keeper's house."""
    rock(m)
    y, white, red = 10.4, (0.98, 0.95, 0.90), (0.78, 0.16, 0.13)
    for i in range(5):
        r0, r1 = 3.0 - 0.22 * i, 3.0 - 0.22 * (i + 1)
        drum(m, 0, 0, y, r0, y + 3.6, r1, 12, white if i % 2 == 0 else red)
        y += 3.6
    drum(m, 0, 0, y, 2.0, y + 0.5, 2.7, 12, (0.35, 0.33, 0.36), top=True)
    drum(m, 0, 0, y + 0.5, 1.45, y + 2.7, 1.45, 8, white, glow=(1.0, 0.92, 0.62))
    drum(m, 0, 0, y + 2.7, 1.9, y + 4.3, 0.0, 8, red)
    box(m, (3.2, 9.6, -2.0), (7.4, 12.6, 2.2), (0.90, 0.86, 0.78))
    roof = (0.55, 0.22, 0.16)
    a, b, c, d, e, f = (2.9, 12.6, -2.3), (2.9, 12.6, 2.5), (7.7, 12.6, 2.5), (7.7, 12.6, -2.3), (2.9, 14.2, 0.1), (7.7, 14.2, 0.1)
    flat(m, (b, c, f, e), roof)
    flat(m, (d, a, e, f), roof)
    flat(m, (c, d, f), white)
    flat(m, (a, b, e), white)


LAMP = 10.4 + 18 + 1.6                                       # the lamp's height


def boat(m):
    """A small sailing boat, 7 units long, its bow towards -z; closed deck, a cabin, two sails."""
    st = ((-3.6, 0.05, 1.15, -0.05), (-2.4, 0.78, 0.98, -0.42), (-0.8, 1.18, 0.82, -0.60), (1.2, 1.20, 0.78, -0.58), (3.2, 0.85, 0.86, -0.30))
    hull, stripe, deck = (0.93, 0.92, 0.90), (0.12, 0.24, 0.42), (0.72, 0.50, 0.30)

    def section(s):
        z, w, top, keel = s
        return [np.array(p, float) for p in ((w, top, z), (w * 0.94, top - 0.22, z), (w * 0.62, keel + 0.18, z), (0, keel, z),
                                             (-w * 0.62, keel + 0.18, z), (-w * 0.94, top - 0.22, z), (-w, top, z))]
    s = [section(v) for v in st]
    for i in range(len(s) - 1):
        a, b = s[i], s[i + 1]
        for k in range(6):
            flat(m, (a[k], a[k + 1], b[k + 1], b[k]), stripe if k in (0, 5) else hull)
        flat(m, (a[6], a[0], b[0], b[6]), deck)
    e = s[-1]
    for k in range(1, 6):
        flat(m, (e[0], e[k], e[k + 1]), hull)
    box(m, (-0.65, 0.70, -0.9), (0.65, 1.55, 1.1), (0.95, 0.93, 0.88))
    box(m, (-0.06, 0.8, -1.25), (0.06, 8.2, -1.13), (0.45, 0.30, 0.18))
    box(m, (-0.05, 1.85, -1.13), (0.05, 1.97, 2.9), (0.45, 0.30, 0.18))
    cloth = (1.0, 0.93, 0.84)
    main = [np.array(p, float) for p in ((0, 2.0, -1.12), (0.38, 2.0, 2.8), (0.30, 4.6, 1.5), (0, 8.0, -1.12), (0.36, 4.3, 0.1))]
    for t in ((0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)):
        flat(m, [main[i] for i in t], cloth, 0.7, both=True)
    jib = [np.array(p, float) for p in ((0, 1.25, -3.55), (0.42, 1.5, -1.3), (0, 7.0, -1.22), (0.34, 3.0, -2.0))]
    for t in ((0, 1, 3), (1, 2, 3), (2, 0, 3)):
        flat(m, [jib[i] for i in t], (0.93, 0.42, 0.26), 0.7, both=True)


def buoy(m):
    """A buoy, 3 units over the water."""
    red, white = (0.86, 0.17, 0.12), (0.96, 0.94, 0.90)
    drum(m, 0, 0, -1.0, 0.9, 0.55, 1.15, 10, red)
    drum(m, 0, 0, 0.55, 1.15, 0.75, 0.55, 10, red)
    drum(m, 0, 0, 0.75, 0.55, 1.6, 0.42, 8, white)
    drum(m, 0, 0, 1.6, 0.42, 2.5, 0.28, 8, red)
    drum(m, 0, 0, 2.5, 0.20, 2.95, 0.20, 6, white, top=True, glow=(1.0, 0.55, 0.30))


# ----------------------------------------------------------------------
#  the pictures
# ----------------------------------------------------------------------
def clouds():
    """64 x 64, 8 bits: how much cloud; row 0 high up, row 63 at the horizon; it repeats across."""
    r = np.random.default_rng(21)
    y, x = np.mgrid[0:64, 0:64]
    v = np.zeros((64, 64))
    for k in range(1, 9):
        for j in range(-10, 11):
            a = 1.0 / (k * k * 0.8 + (j * 0.42) ** 2 + 0.6)
            v += a * np.cos(2 * np.pi * (k * x + j * y + 0.35 * k * y) / 64 + r.uniform(0, 7)) * r.normal()
    v = v / v.std()
    t = y / 63.0
    fade = np.clip((1 - t) / 0.10, 0, 1) * np.clip(t / 0.35, 0, 1)
    c = np.clip((v - 0.15) * 0.75, 0, 1) ** 0.9 * fade * 0.85
    return np.round(c * 255).astype(np.uint8).tobytes()


def lines():
    """32 x 32, 8 bits: a cell of the grid, two triangles."""
    p = np.zeros((32, 32))
    i = np.arange(32)
    p[0, :] = p[31, :] = p[:, 0] = p[:, 31] = 1.0
    p[i, i] = 0.8
    p[i[:-1], i[:-1] + 1] = p[i[:-1] + 1, i[:-1]] = np.maximum(p[i[:-1], i[:-1] + 1], 0.35)
    return np.round(p * 255).astype(np.uint8).tobytes()


def glow():
    """32 x 32, intensity 4 bits and alpha 4 bits: a soft round light."""
    y, x = np.mgrid[0:32, 0:32] - 15.5
    d = np.sqrt(x * x + y * y) / 15.5
    a = np.round(np.clip(1 - d, 0, 1) ** 1.8 * 15).astype(int)
    return (0xF0 | a).astype(np.uint8).tobytes()

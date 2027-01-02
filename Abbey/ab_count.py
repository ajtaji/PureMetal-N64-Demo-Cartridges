#!/usr/bin/env python3
"""ab_count.py - the long hall's paint on the PC, before it is drawn: how many tiles a picture needs, how many are fetched, what the cartridge must carry

  python -I ab_count.py [visitors]     the tour and so many random visitors, for each cap of tiles

THE HALL (meters; x 0 to 8 from west to east, y up 0 to 4, z 0 in the north to 32): SURFACES, each a picture in tiles of 32 x 32 texels, 2,048 bytes, with
all its coarser levels. THE RULE is mt_engine.n64's: a tile is fine enough when its texels at its nearest point are no larger than a pixel, times
the bias; the bias rises by an eighth when the cap is reached, by a 32nd near it, and comes down by a 32nd. A tile that is not there is drawn from the next
coarser one that is, and is fetched, the nearest first, FETCH of them a picture; what was not used for longest gives its place. A tile fetched is there for the next picture.
"""
import math
import random
import sys

F, W, H = 231.60674, 320, 216           # the court's lens and its lines
SLOTS, TILE, KEEP = 384, 2048, 4
FETCH = 32                              # the most tiles fetched for one picture: 64 KB
# name, corner of the tile (0, 0), the way of U, the way of V, tiles across, down, levels, a tile's size in meters
SURFACES = [
    ("west wall, south half", (0, 4, 32), (0, 0, -1), (0, -1, 0), 64, 16, 5, .25),
    ("west wall, north half", (0, 4, 16), (0, 0, -1), (0, -1, 0), 64, 16, 5, .25),
    ("east wall, north half", (8, 4, 0), (0, 0, 1), (0, -1, 0), 64, 16, 5, .25),
    ("east wall, south half", (8, 4, 16), (0, 0, 1), (0, -1, 0), 64, 16, 5, .25),
    ("floor, north half", (0, 0, 0), (1, 0, 0), (0, 0, 1), 16, 32, 5, .5),
    ("floor, south half", (0, 0, 16), (1, 0, 0), (0, 0, 1), 16, 32, 5, .5),
    ("ceiling, south half", (0, 4, 32), (1, 0, 0), (0, 0, -1), 8, 16, 4, 1.),
    ("ceiling, north half", (0, 4, 16), (1, 0, 0), (0, 0, -1), 8, 16, 4, 1.),
    ("north wall", (0, 4, 0), (1, 0, 0), (0, -1, 0), 32, 16, 5, .25),
    ("south wall", (8, 4, 32), (-1, 0, 0), (0, -1, 0), 16, 8, 4, .5),
    ("the board of small print", (3, 2.5, .125), (1, 0, 0), (0, -1, 0), 16, 16, 5, .125),
]
# the tour: picture, eye x y z, the point it looks at
STOPS = [(0, (4, 1.7, 30.8), (4, 1.7, 0)), (50, (3.5, 1.7, 26.3), (5.8, 1.9, 8)), (100, (2.3, 1.6, 21.2), (7.5, 1.8, 16)), (150, (4.2, 1.6, 16.2), (0, 1.9, 11)),
         (200, (4.8, 1.6, 12), (0, 1.9, 7)), (250, (4.4, 1.65, 7.5), (3, 1.6, 0)), (300, (4, 1.7, 3.7), (4, 1.6, 0)), (350, (3.55, 1.75, 1.03), (3.55, 1.75, 0)), (400, (4.45, 1.75, 1.03), (4.45, 1.75, 0))]



def tour(i):
    k = max(j for j in range(len(STOPS) - 1) if STOPS[j][0] <= i)
    q = [STOPS[min(max(k + d, 0), len(STOPS) - 1)] for d in (-1, 0, 1, 2)]
    f = (i - q[1][0]) / (q[2][0] - q[1][0])
    w = (-f + 2 * f * f - f ** 3, 2 - 5 * f * f + 3 * f ** 3, f + 4 * f * f - 3 * f ** 3, f ** 3 - f * f)
    e, t = ([sum(w[j] * q[j][s][a] for j in range(4)) / 2 for a in range(3)] for s in (1, 2))
    d = [t[a] - e[a] for a in range(3)]
    return e, math.atan2(d[0], -d[2]), math.atan2(d[1], math.hypot(d[0], d[2]))


class Engine:
    def __init__(self, cap):
        self.cap, self.auto, self.picture = cap, 1., KEEP
        self.used, self.coming, self.pins = {}, [], set()
        for s, (_, _, _, _, w, h, n, _) in enumerate(SURFACES):
            for lv in range(max(n - 2, 0), n):
                self.pins |= {(s, lv, i, j) for i in range(w >> lv) for j in range(h >> lv)}

    def choose(self, e, yaw, pitch):
        cp, sp, cy, sy = math.cos(pitch), math.sin(pitch), math.cos(yaw), math.sin(yaw)
        f, r, u = (sy * cp, sp, -cy * cp), (cy, 0, sy), (-sy * sp, cp, cy * sp)
        planes = [tuple(f[a] * W / 2 + k * r[a] * F for a in range(3)) for k in (1, -1)] + [tuple(f[a] * H / 2 + k * u[a] * F for a in range(3)) for k in (1, -1)]
        self.picture += 1
        out, over, visits, ground = [], 0, 0, 0
        todo = []
        for s, (_, o, U, V, w, h, n, size) in enumerate(SURFACES):
            todo += [(s, n - 1, i, j, 0) for i in range(w >> (n - 1)) for j in range(h >> (n - 1))]
        while todo:
            s, lv, i, j, inside = todo.pop()
            _, o, U, V, w, h, n, size = SURFACES[s]
            visits += 1
            g = size * (1 << lv)
            p = [o[a] + (U[a] * i + V[a] * j) * g for a in range(3)]
            q = [p[a] + (U[a] + V[a]) * g for a in range(3)]
            lo, hi = [min(x, y) for x, y in zip(p, q)], [max(x, y) for x, y in zip(p, q)]
            far = sum((l - x if x < l else x - k if x > k else 0) ** 2 for x, l, k in zip(e, lo, hi))
            if not inside:
                inside = 1
                for m in planes:
                    a = b = 0
                    for c in range(3):
                        x, y = m[c] * (lo[c] - e[c]), m[c] * (hi[c] - e[c])
                        a += max(x, y)
                        b += min(x, y)
                    if a < 0:
                        break
                    if b < 0:
                        inside = 0
                else:
                    a = 0
                if a < 0:
                    continue
            ground += lv == n - 1
            if lv == 0 or far >= (g / 31 * F / self.auto) ** 2:
                out.append((s, lv, i, j, far))
            elif len(out) + len(todo) + 4 > self.cap:
                out.append((s, lv, i, j, far))
                over = 1
            else:
                todo += [(s, lv - 1, 2 * i + a, 2 * j + b, inside) for a in (0, 1) for b in (0, 1)]
        if over:
            self.auto = min(self.auto * 1.125, 8)
        elif len(out) > self.cap * 15 // 16:
            self.auto = min(self.auto * (1 + 1 / 32), 8)
        elif len(out) < self.cap * 13 // 16:
            self.auto = max(self.auto * (1 - 1 / 32), 1)
        return out, visits, ground

    def step(self, *view):
        """one picture: the tiles drawn, how many of them from a coarser one, the tiles fetched, nodes looked at, the coarsest ones under them"""
        out, visits, ground = self.choose(*view)
        want = []
        for s, lv, i, j, far in out:
            k = (s, lv, i, j)
            if k in self.pins or k in self.used:
                self.used[k] = self.picture
                continue
            want.append((far, k))
            d = 1
            while (s, lv + d, i >> d, j >> d) not in self.pins and (s, lv + d, i >> d, j >> d) not in self.used:
                d += 1
            self.used[(s, lv + d, i >> d, j >> d)] = self.picture
        for k in self.pins:
            self.used.pop(k, None)
        want.sort()
        room = SLOTS - len(self.pins)
        got = 0
        if want:
            old = sorted((t, k) for k, t in self.used.items() if t <= self.picture - KEEP)
            for _, k in want[:FETCH]:
                if len(self.used) >= room:
                    if not old:
                        break
                    del self.used[old.pop(0)[1]]
                self.used[k] = self.picture
                got += 1
        return len(out), len(want), got, visits, ground


def visitor(r):
    """someone who walks at random: 1.1 m from every wall, 2 m a second and 62 degrees a second at most"""
    e, yaw = [r.uniform(1.1, 6.9), 1.7, r.uniform(1.1, 30.9)], r.uniform(-math.pi, math.pi)
    while True:
        go, turn = r.choice((0, .5, 1, 1)), r.choice((-1, -.4, 0, 0, .4, 1))
        for _ in range(r.randint(10, 60)):
            yaw += turn * math.radians(3.1)
            e[0] = min(max(e[0] + math.sin(yaw) * .1 * go, 1.1), 6.9)
            e[2] = min(max(e[2] - math.cos(yaw) * .1 * go, 1.1), 30.9)
            yield e, yaw, math.radians(-6)


def told(name, rows, auto):
    n = len(rows)
    top = lambda k: max(x[k] for x in rows)
    loads = sorted(x[2] for x in rows)
    print("  %-8s tiles %5.1f most %3d; fetched %4.1f, 99 of 100 under %3d, most %3d = %3d KB; drawn coarser %4.1f most %3d; looked at most %3d, ground most %2d; bias %.2f most %.2f" % (
        name, sum(x[0] for x in rows) / n, top(0), sum(loads) / n, loads[n * 99 // 100] + 1, top(2), top(2) * 2, sum(x[1] for x in rows) / n, top(1), top(3), top(4), sum(auto) / n, max(auto)))


if __name__ == "__main__":
    people = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    for name, _, _, _, w, h, n, size in SURFACES:
        print("%-26s %3d x %2d tiles, a texel %4.1f mm, %6d KB" % (name, w, h, size / 31 * 1000, sum((w >> k) * (h >> k) for k in range(n)) * 2))
    print("the pack: %d tiles, %d bytes; pinned %d" % (sum((s[4] >> k) * (s[5] >> k) for s in SURFACES for k in range(s[6])), 2048 * (1 + sum((s[4] >> k) * (s[5] >> k) for s in SURFACES for k in range(s[6]))), len(Engine(9).pins)))
    for cap in (160, 128, 100):
        print("cap", cap)
        m, rows, auto = Engine(cap), [], []
        for i in range(400):
            rows.append(m.step(*tour(i)))
            auto.append(m.auto)
        told("tour", rows[8:], auto[8:])
        print("           before the small print, pictures 340, 350, 360, 380: bias", " ".join("%.2f" % auto[i] for i in (340, 350, 360, 380)), " tiles", *[rows[i][0] for i in (340, 350, 360, 380)])
        rows, auto = [], []
        for k in range(people):
            r = random.Random(k)
            m, v = Engine(cap), visitor(r)
            for i in range(300):
                x = m.step(*next(v))
                if i >= 20:
                    rows.append(x)
                    auto.append(m.auto)
        told("visitors", rows, auto)

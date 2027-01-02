#!/usr/bin/env python3
"""ab_walk.py - where a visitor may walk in each of the four acts, and the way back to the tour: the demo's table of all, and the walk on the PC

    python -I ab_walk.py <folder>       writes ab_walk.bin there

EACH ACT HAS ITS POINTS (GROUND): the court 64 x 64, a quarter of a meter apart, the passage 32 x 96, an eighth apart, the hall 32 x 128, a quarter, the fourth act 32 x 32, a quarter. Each point has its ROOM, how far it is from
the edge of the free ground: more than 0 on it, less than 0 off it, so its slope points to free ground everywhere; and its WAY, which heading leads back to the
tour in this act. So every place has a way.
THE COURT'S FREE GROUND keeps the eye so far from everything that a level picture shows nothing nearer than 2 meters (6.6 feet), where the depth's numbers end. The low
walls may come nearer: at this height nobody sees them from there. THE PASSAGE'S keeps it a meter from walls and doors, and 0.66 from the arch and the curtain, whose gap is
1.5 meters wide: the lens begins at 0.5, and its corners are 0.64 away. THE HALL'S keeps it a meter from the walls and from where the banner swings.
THE FOURTH ACT'S is the court's rule with two more: the carved slab 4.5 meters away, so that its window has no more than 14 rows of tiles whichever way one looks, and no farther east or south than where a picture
still has its time. Two places are left, before the slab and beside the east column; whoever takes the walk between them is drawn to the nearer one and away from the slab, and each has a stretch of the tour to go back to.
ab_walk.bin, big-endian: the tour's 600 pictures in the court, 320 in the passage, 400 in the hall and 320 in the fourth act, 20 bytes each: x, z (65,536ths of a meter, 32 bits), the heading (65,536 a turn: 0 south,
    a quarter east), the eye's height (8,192nds of a meter), its tilt (65,536 a turn), the stick that walks as it does there, 1 where it may be joined, 0 (16 bits
    each); 1,024 sines x 16,384 (16 bits); the court's points, the passage's, the hall's, then the fourth act's, row by row from the north west: room in 1,024ths of a meter, way (16 bits each): a
    heading / 2, $8000 + a picture of the tour that is near, $FFFF none.
Needs only Python.
"""
import heapq
import math
import os
import re
import struct
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ho_hand as H

M = 65536                                  # a meter
NEAR = M // 4                              # so near the tour one is on it
TURN, WALK, ASIDE, DEAD = 11, 96, 4800, 12 # of a turn and of a meter for each step of the stick behind the dead middle
FASTEST = 560                              # of a turn: 3 degrees a picture, and not more: the reflections' colors follow so far
SETTLE = 3277                              # a twentieth of a meter: what the free ground draws whoever stands off it, a picture
JOINING = 34                               # the pictures of the tour that joining it takes
# what stands in the court: x, z, how far it reaches at the height one sees, meters; and how far the eye keeps from all of it
KEEP = 2.55
ROUND = ((3.5, -3.4, .34), (-2.9, -3.6, .45), (-5.0, .4, .2), (-6.4, -5.0, .19), (6.4, -5.0, .19), (-6.4, 4.6, .19), (6.4, 4.6, .19))
EAST, SOUTH, ARCADE = 9.5 - KEEP, 6.5, -6.69 + KEEP
LOW = (6.2, 6.6, -3.6, 3.2)                # the low walls, and their mirror image: a body's width off them
CORNER = (5.1, 4.6)                        # from here outward behind the posts: the whole court in one picture would be more than a picture has time for


def court(x, z):
    """meters to the nearest thing's reach"""
    a = abs(x)
    r = [EAST - a, SOUTH - z, z - ARCADE] + [math.hypot(x - p, z - q) - s - KEEP for p, q, s in ROUND]
    for x0, x1, z0, z1, off in (LOW + (.35,), (CORNER[0], 20, CORNER[1], 20, 0)):
        r.append(beside(a, z, x0, x1, z0, z1) - off)
    return min(r)


def beside(x, z, x0, x1, z0, z1):
    dx, dz = max(x0 - x, x - x1), max(z0 - z, z - z1)
    return math.hypot(max(dx, 0), max(dz, 0)) if dx > 0 or dz > 0 else max(dx, dz)


WIDE, LONG, CLOSE = 1.8 - 1, 6 - 1, .66    # the passage: how far one may be from its middle line and from its middle; how near to the arch's sides and the curtain
CURTAIN = (-1.8, -.13, .27, 1.11)          # where it swings
ARCH = ((-1.8, -1.4, -.25, .25), (1.4, 1.8, -.25, .25))


def passage(x, z):
    return min([WIDE - abs(x), LONG - abs(z)] + [beside(x, z, *b) - CLOSE for b in (CURTAIN,) + ARCH])


BANNER = (.63, 2.37, 7.3, 8.14)            # where the hall's cloth swings


def hall(x, z):
    return min(4 - 1 - abs(x), 16 - 1 - abs(z), beside(x, z, *BANNER) - 1)


SLAB = (-2.1, -.4, 1.9)                    # the carved slab's face: from x, to x, z (ab_four.py)
FACE, FAR_EAST, FAR_SOUTH = 4.5, 5.6, 2.3


def before_slab(x, z):
    a, b, face = SLAB
    return math.hypot(max(a - x, 0, x - b), z - face) - FACE


def four(x, z):
    return min([z - ARCADE, FAR_EAST - x, FAR_SOUTH - z, before_slab(x, z)] + [math.hypot(x - p, z - q) - s - KEEP for p, q, s in ROUND])


def nave(x, z):
    """free ground in the fifth act (Ruined Sanctuary): inside the colonnades, clear of the central altar dais (0, -6)."""
    return min(3.75 - abs(x), 8.75 - z, z + 5.75, math.hypot(x, z + 6.0) - 2.65)


class Ground:
    """an act's points: where the first is, how many a row and rows, how far apart (1 << shift); its edge; a visitor's tilt there, degrees; a place on each part of its free ground"""
    def __init__(self, west, north, cols, rows, shift, edge, tilt, *start):
        self.west, self.north, self.cols, self.rows, self.shift, self.edge, self.n = int(west * M), int(north * M), cols, rows, shift, edge, cols * rows
        self.start, self.tilt = [self.at(*q) for q in start], tilt

    def at(self, x, z):
        h = 1 << self.shift - 1
        return (int(z * M) - self.north + h >> self.shift) * self.cols + (int(x * M) - self.west + h >> self.shift)

    def point(self, k):
        return (self.west + (k % self.cols << self.shift)) / M, (self.north + (k // self.cols << self.shift)) / M


GROUND = (Ground(-8, -6, 64, 64, 14, court, -6, (0, 4)),
          Ground(-1.9375, -5.9375, 32, 96, 13, passage, -6, (0, 3)),
          Ground(-3.9375, -15.9375, 32, 128, 14, hall, -6, (0, 12)),
          Ground(-1, -5, 32, 32, 14, four, 3, (.3, -3), (4.5, 1)),
          Ground(-3.875, -5.875, 32, 60, 14, nave, 6, (0, 6)))


def source():
    return open(os.path.join(HERE, "ab_tour.n64"), encoding="utf-8").read()


def number(name):
    return int(re.search(r"#%s = (\d+)" % name, source()).group(1))


LEG, STOPS, COURT, DARK = (number(n) for n in ("LEG", "STOPS", "COURT_PICTURES", "DOOR_DARK"))
WAYS = [(a + "Stops", number(b + "_LEG"), number(b + "_STOPS"), number(c + "_PICTURES")) for a, b, c in (("pa", "PA", "PASSAGE"), ("ha", "HA", "HALL"), ("fo", "FO", "FOUR"), ("na", "NA", "NAVE"))]      # the acts behind the court
assert COURT == LEG * STOPS and all(n == leg * (k - 1) for _, leg, k, n in WAYS) and number("TOUR_LENGTH") == COURT + sum(q[3] for q in WAYS)
ACTS = [(0, COURT)]                        # the tour's pictures in each
for q in WAYS:
    ACTS.append((ACTS[-1][1], ACTS[-1][1] + q[3]))
LENGTH = ACTS[-1][1]


def data(name):
    """the lines of numbers at a label of ab_tour.n64"""
    s = source()
    s = s[s.index("\n%s:" % name) + len(name) + 2:]
    out = []
    for q in s.split("\n"):
        m = re.match(r"\s*Data\.l ([-$\dA-F, ]+)", q)
        if m:
            out.append([int(v.strip().replace("$", "0x"), 0) for v in m.group(1).split(",")])
        elif out and not q.startswith(";"):
            break
    return out


def act(i):
    return sum(i >= a[0] for a in ACTS[1:])


def dark(i):
    """ab_tour.n64, DoorDark"""
    first, last = ACTS[act(i)]
    i, n = i - first, last - first
    return DARK - i if i < DARK else max(0, i + 1 + DARK - n)


def view(i):
    m = MARKS[act(i)]
    i -= ACTS[act(i)][0]
    return [v for p, v in zip(m[::2], m[1::2]) if p <= i][-1]


MARKS, NEXT = [data("marks")[0], data("paMarks")[0], data("haMarks")[0], [0, 0], data("naMarks")[0]], data("nextView")


def wrap(d):
    return (d + 32768) % 65536 - 32768


def line():
    """the tour's pictures: x, z, heading, height, tilt, stick (ab_tour.n64, Tour and Aim)"""
    s, others, out = data("stops"), [None] + [(data(n), leg, k) for n, leg, k, _ in WAYS], []
    assert len(s) == STOPS and all(len(q[0]) == q[2] for q in others[1:])
    for i in range(LENGTH):
        if act(i):
            (q, leg, most), k = others[act(i)], i - ACTS[act(i)][0]
            n, f = k // leg, k % leg / leg
            four = [q[min(max(n + k, 0), most - 1)] for k in (-1, 0, 1, 2)]
        else:
            n, f = i // LEG, i % LEG / LEG
            four = [s[(n + k) % STOPS] for k in (-1, 0, 1, 2)]
        w = (2 * f * f - f - f ** 3) * .005, (2 - 5 * f * f + 3 * f ** 3) * .005, (f + 4 * f * f - 3 * f ** 3) * .005, (f ** 3 - f * f) * .005
        p = [sum(a * b[j] for a, b in zip(w, four)) for j in range(6)]
        d = [p[3 + k] - p[k] for k in range(3)]
        out.append([round(p[0] * M), round(p[2] * M), round(math.atan2(d[0], d[2]) * 32768 / math.pi) & 65535, round(p[1] * 8192),
                    round(math.atan2(d[1], math.hypot(d[0], d[2])) * 32768 / math.pi)])
    for i, q in enumerate(out):              # the stick: as far as it walks straight on, and turns; behind a door it is at rest
        p = out[i - 1] if i not in [a[0] for a in ACTS] else q
        a = q[2] * math.pi / 32768
        y, x = ((q[0] - p[0]) * math.sin(a) + (q[1] - p[1]) * math.cos(a)) / WALK, -wrap(q[2] - p[2]) / TURN
        x, y = (0 if abs(v) < 1 else int(math.copysign(min(80, abs(v) + DEAD), v)) for v in (x, y))
        q.append((x & 255) << 8 | y & 255)
    return out


def sines():
    return [round(16384 * math.sin(k * math.pi / 512)) for k in range(1024)]


def table(tour, a):
    """act a: its points' rooms and ways, and which pictures of the tour may be joined"""
    g, (first, last) = GROUND[a], ACTS[a]
    point, cols = g.point, g.cols
    far = [g.edge(*point(k)) for k in range(g.n)]
    seen, todo = set(), list(g.start)        # the free ground is what one reaches from the start
    assert all(far[k] > 0 for k in todo)
    while todo:
        k = todo.pop()
        if k in seen or far[k] < .02:
            continue
        seen.add(k)
        todo += [k - 1, k + 1, k - cols, k + cols]
    free = [(k, *point(k)) for k in sorted(seen)]
    room = []
    for k in range(g.n):
        x, z = point(k)
        away = 3 * max(0, -before_slab(x, z)) if a == 3 else 0                          # the slab pushes harder than the ground draws
        room.append(max(-32000, round(1024 * (far[k] if k in seen else -away - min(math.hypot(x - p, z - q) for _, p, q in free)))))
    c = Walk([room] * len(GROUND))
    ok = {i: c.look(*tour[i][:2], a)[0] >= 0 for i in range(first, last)}
    may = {i: i >= first + DARK and i + JOINING <= last - DARK and all(ok[i + k] for k in range(JOINING)) for i in range(first, last)}
    near, cost, after = {}, {}, {}
    for k, x, z in free:
        d, i = min((math.hypot(tour[i][0] / M - x, tour[i][1] / M - z), i) for i in range(first, last) if may[i])
        if d <= .2:
            near[k], cost[k] = i, 0.0
    heap = [(0.0, k) for k in near]
    heapq.heapify(heap)
    while heap:
        d, k = heapq.heappop(heap)
        if d > cost[k]:
            continue
        for i in (-1, 0, 1):
            for j in (-cols, 0, cols):
                p = k + i + j
                if p in seen and p != k and (not i or not j or (k + i in seen and k + j in seen)):
                    n = d + math.hypot(i, j / cols) * (1 if room[p] >= 307 else 2)       # rather 0.3 meters from the edge than along it
                    if n < cost.get(p, 1e9):
                        cost[p], after[p] = n, k
                        heapq.heappush(heap, (n, p))
    assert set(cost) == seen
    way = []
    for k in range(g.n):
        x, z = point(k)
        if k in near:
            way.append(0x8000 + near[k])
            continue
        if k not in seen:                    # off the free ground: to its nearest point
            to = min(free, key=lambda q: (q[1] - x) ** 2 + (q[2] - z) ** 2)[1:]
        else:                                # as far along the way as one sees it straight
            q = to = after[k]
            while q in after or q in near:
                i, j = point(q)
                if min(c.look(round((x + (i - x) * t / 16) * M), round((z + (j - z) * t / 16) * M), a)[0] for t in range(1, 17)) < (1300 if k != to else 0):
                    break
                to = q
                if q in near:
                    break
                q = after[q]
            to = point(to)
        way.append(H.heading(round((to[0] - x) * M), round((to[1] - z) * M)) >> 1)
    return room, way, [may[i] for i in range(first, last)]


class Walk:
    """what ab_walk.n64 asks the points for"""

    def __init__(self, room):
        self.room = room

    def look(self, x, z, a):
        """the room at a place, 65,536ths of a meter, and its slope, 16,384ths; beyond the act's points: no place"""
        g, room = GROUND[a], self.room[a]
        x, z, s = x - g.west, z - g.north, g.shift
        if x < 0 or z < 0 or x >= g.cols - 1 << s or z >= g.rows - 1 << s:
            return None
        k, f, e = (z >> s) * g.cols + (x >> s), (x & (1 << s) - 1) << 14 - s, (z & (1 << s) - 1) << 14 - s
        a, b, c, d = room[k], room[k + 1], room[k + g.cols], room[k + g.cols + 1]
        return (((a * (16384 - f) + b * f) * (16384 - e) + (c * (16384 - f) + d * f) * e) >> 22,
                ((b - a) * (16384 - e) + (d - c) * e) >> s - 6, ((c - a) * (16384 - f) + (d - b) * f) >> s - 6)


def made():
    """the tour; each act's rooms; each act's ways; where the tour may be joined"""
    tour = line()
    all_ = [table(tour, a) for a in range(len(GROUND))]
    return tour, [q[0] for q in all_], [q[1] for q in all_], sum((q[2] for q in all_), [])


def main():
    all_ = made()
    tour, room, way, may = all_
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    b = b"".join(struct.pack(">2iHhhHHH", *q, m, 0) for q, m in zip(tour, may)) + struct.pack(">1024h", *sines())
    for a in range(len(GROUND)):
        b += b"".join(struct.pack(">hH", r, w) for r, w in zip(room[a], way[a]))
    open(os.path.join(sys.argv[1], "ab_walk.bin"), "wb").write(b)
    print("the walk: %d pictures of the tour, %d of them to join, %s points of free ground, %d bytes" % (len(tour), sum(may), ", ".join(str(sum(r > 0 for r in q)) for q in room), len(b)))


if __name__ == "__main__":
    main()

# sg_level.py - SplatGarden's data: the splats (sm_order.py), what one walks on and round (sv_level.py), and the tour: a stick's two bytes for every
# picture; for the PureMetal Forge demo SplatGarden (sg_garden.n64, README.md)
#   python sg_level.py <folder>     writes all files that the cartridge takes: those of sm_order.py and sv_level.py, then sg_tour.bin, sg_line.bin,
# sg_ways.bin, sg_dots.bin and sg_wide.bin
import math
import os
import random
import struct
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ho_ways as H                      # the ways back to the tour
import sv_level as V                     # the ground, the things, the walking, the stick

W, M = V.W, 65536
STILL = 60                               # pictures that each of the two halts has
FAINT, FAINT_PART = 56, 53416             # splats of this alpha and less are drawn in a smaller part of their size, 65,536ths
TILT = 70                                # the last pictures, whose sticks are tried until the end is the beginning


def P(r, a):
    """meters from the middle, degrees -> a place"""
    a = math.radians(a)
    return (r * math.cos(a) + 27) * M, (r * math.sin(a) + 27) * M


def wrap(d):
    return (d + 32768) % 65536 - 32768


def lap(ground, things, first, carried):
    """once round from first: something that holds a stick goes from place to place. carried: its turn and its walk when it begins"""
    w, pad, marks, S = W.Walker(ground, things, *first), [], [], list(carried)

    def push(want, walk, lim=420, least=0):        # toward the heading want: eased, at most lim a picture (65,536 a turn), and at least least until it is there
        rate = max(-lim, min(lim, wrap(want - w.turn) / 12))
        if abs(rate) < least:
            rate = math.copysign(least, rate) * (abs(wrap(want - w.turn)) >= least)
        S[0] += max(-30, min(30, rate - S[0]))
        S[1] += max(-4, min(4, walk - S[1]))
        k = -S[0] / 13
        x, y = int(math.copysign(round(math.sqrt(abs(k) * 80)), k)), round(S[1])
        pad.append((0 if abs(x) < 8 else x, 0 if abs(y) < 8 else y))
        w.step(*V.hand(0, *pad[-1]))

    def head(p):
        return math.atan2(p[0] - w.x, p[1] - w.z) * 32768 / math.pi

    def far(p):
        return math.hypot(p[0] - w.x, p[1] - w.z)

    def path(c, speed, end=.3):          # along the curve c, (radius, angle) each: toward the point of it that is 2 meters ahead
        q = [P(*[a + (b - a) * i / 40 for a, b in zip(c[k], c[k + 1])]) for k in range(len(c) - 1) for i in range(40)] + [P(*c[-1])]
        j = 0
        while True:
            j = min(range(j, min(j + 60, len(q))), key=lambda i: far(q[i]))
            if j == len(q) - 1 or far(q[-1]) < end * M:
                return
            k = j
            while k < len(q) - 1 and far(q[k]) < 1.9 * M:
                k += 1
            push(head(q[k]), speed)
            assert len(pad) < 1600

    def turn(p, n, lim=420):
        for _ in range(n):
            push(head(p), 0, lim)

    def part(name):
        marks.append((name, len(pad)))
    def stand(p, name):                  # turned to p until nothing moves any more; then standing still: the camera stays the same to the last bit
        while len(pad) < 1600:
            push(head(p), 0, 480, 45)
            if pad[-1] == (0, 0):
                break
        S[:] = 0, 0
        part(name)
        for _ in range(STILL):
            pad.append((0, 0))
            w.step(*V.hand(0, 0, 0))
    part("along the path")
    path([(15, 90), (15, 164)], 78)
    part("in to the water")
    path([(15, 164), (13.6, 174), (10.8, 180)], 70)
    stand(P(6, 20), "standing at the water")
    part("back to the path and on")
    turn(P(13.6, 204), 42, 480)
    path([(10.8, 180), (12.4, 188), (13.9, 198), (14.8, 209), (15, 220)], 60)
    path([(15, 220), (15, 262)], 78)
    part("close past a stone")
    path([(15, 262), (15.9, 270), (16.8, 279), (16.8, 286), (15.8, 295), (15, 303)], 60)
    part("on, and out to the edge")
    path([(15, 303), (15, 340), (16.5, 352), (18.6, 359), (20.6, 360)], 78)
    part("the turn to the whole garden")
    turn(P(30, 90), 28)                  # by this side: the crown on the other one costs a third of the splats
    stand(P(0, 0), "standing before the whole garden")
    part("down to the path and home")
    path([(21.6, 360), (18, 361), (15.8, 367), (15, 377), (15, 450)], 78, .06)
    part("the end")
    return w, pad, marks, S


def tour(ground, things):
    """where the tour begins, its sticks, its parts, how far its end is from its beginning (65,536ths of a meter, x and z; of a turn), how many were tried"""
    first, carried = (*map(round, P(15, 90)), round(wrap(-math.radians(90) * 32768 / math.pi)) & 65535), (0, 78)
    for again in range(6):               # one round leads to the next: the beginning settles where a round comes back to
        w, pad, marks, S = lap(ground, things, first, carried)
        if again < 5:
            first, carried = (w.x, w.z, w.turn), S
    w = W.Walker(ground, things, *first)
    for q in pad[:-TILT]:
        w.step(*V.hand(0, *q))
    middle = w.x, w.z, w.turn

    def off(p):
        v = W.Walker(ground, things, *middle)
        for q in p:
            v.step(*V.hand(0, *q))
        return v.x - first[0], v.z - first[1], wrap(v.turn - first[2])

    def bad(p):                          # 1: 1 centimeter, or 0.1 degrees
        x, z, t = off(p)
        return math.hypot(x, z) / 655.36 + abs(t) / 18.2
    rnd, now = random.Random(1), pad[-TILT:]
    base, best, tries = list(now), bad(now), 0
    while best > .25 and tries < 30000:
        tries += 1
        p = list(now)
        for _ in range(rnd.choice((1, 1, 2, 3))):
            i = rnd.randrange(TILT - 1)
            x, y = p[i][0] + rnd.choice((-2, -1, 0, 1, 2)), p[i][1] + rnd.choice((-1, 0, 1))
            if abs(x - base[i][0]) <= 6 and abs(y - base[i][1]) <= 2:
                p[i] = x, y
        k = bad(p)
        if k <= best:
            now, best = p, k
    assert best < 1
    return first, pad[:-TILT] + now, marks, off(now), tries


def trim(alpha):
    """how much of its size a splat of this alpha needs, 65,536ths: outside of it no pixel reaches the 8 of 255 that is written at least (the falloff: dot)"""
    edge = math.exp(-2.1)
    least = 8 / max(alpha, 9) * (1 - edge) + edge
    return min(65535, round(65536 * math.sqrt(-math.log(least) / 2.1)))


def dot(part):
    """the falloff picture of the splats, only so much of it from the middle on"""
    edge = math.exp(-2.1)
    g = [((i - 15.5) / 15.5 * part) ** 2 for i in range(32)]
    return bytes(min(max(round((math.exp(-2.1 * (a + b)) - edge) / (1 - edge) * 255), 0), 255) for a in g for b in g)


def dots():
    """for all splats: outside of 95 % no splat of the garden is ever written, the densest has alpha 242. For the faint ones"""
    assert trim(242) <= 65536 * .95 and trim(FAINT) <= FAINT_PART == 53416
    return dot(.95) + dot(FAINT_PART / 65536)


def wide(folder):
    """how wide the dark mesh is in each thing that stands up, 256ths of a meter: nine tenths of a stone, three quarters of a trunk"""
    with open(os.path.join(folder, "sm_cells.bin"), "rb") as f:
        things = struct.iter_unpack(">4i", f.read()[-28 * 16:])            # x, z, radius, top: fourteen stones, fourteen trunks
    return struct.pack(">28i", *(round(q[2] * (.9 if k < 14 else .75)) for k, q in enumerate(things)))


NEAR = M // 4                            # so near the tour one is on it


def line(ground, things, first, pad):
    """the tour's places: x, z and heading of every picture"""
    w, out = W.Walker(ground, things, *first), []
    for q in pad:
        w.step(*V.hand(0, *q))
        out.append((w.x, w.z, w.turn))
    return out


def ways(ground, things, pad, places):
    """for each half meter which one is next on the way to the tour (ho_ways.py)"""
    w, far = W.Walker(ground, things, *places[0]), M * 3 // 10

    def free(i, j):
        x, z = i * M // 2, j * M // 2
        return w.high(x, z) >= 0 and not W.inside(things, x, z)

    def wide(i, j):
        x, z = i * M // 2, j * M // 2
        return all(w.high(x + a * far, z + b * far) >= 0 for a in (-1, 0, 1) for b in (-1, 0, 1)) and \
            all((x - q[0]) ** 2 + (z - q[1]) ** 2 > (q[2] + W.PLAYER + far) ** 2 for q in things)
    near = {}
    for i, (x, z, _) in enumerate(places):
        if pad[i][1] >= 40:
            a, b = (x + M // 4) * 2 // M, (z + M // 4) * 2 // M
            d = (x - a * M // 2) ** 2 + (z - b * M // 2) ** 2
            if wide(a, b) and d < near.get((a, b), (1 << 60, 0))[0]:
                near[a, b] = d, i
    return H.ways(W.GRID, free, wide, {q: v[1] for q, v in near.items()})


if __name__ == "__main__":
    out = sys.argv[1]
    V.main(out)
    ground, things = W.garden()
    first, pad, marks, _, _ = tour(ground, things)
    places = line(ground, things, first, pad)
    way = ways(ground, things, pad, places)
    # the tour: where it begins, where its parts begin, a number that is not read, the sticks
    for name, data in (("tour", struct.pack(">3i", *first) + struct.pack(">11i", *(m[1] for m in marks), len(pad) + 60) +
                        b"".join(struct.pack(">HBB", 0, x & 255, y & 255) for x, y in pad)),
                       ("dots", dots()), ("wide", wide(out)),
                       ("line", b"".join(struct.pack(">3i", *q) for q in places)), ("ways", struct.pack(">%dH" % len(way), *way))):
        with open(os.path.join(out, "sg_%s.bin" % name), "wb") as f:
            f.write(data)

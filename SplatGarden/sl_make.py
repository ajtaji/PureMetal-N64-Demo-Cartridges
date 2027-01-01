# sl_make.py - the garden's ground, the things that one walks round, and the walking; for the PureMetal Forge demo SplatGarden
# Everything that decides where one stands is whole numbers, here (class Walker) and in sl_walk.n64 alike. The garden's corner is (0, 0) and its middle
# (27, 27) meters; 65,536 is a meter. The garden comes from a fixed seed.
import math
import random

SEED = 20261231
M = 65536
SIDE, GRID = 27.0, 109                  # half the garden's width in meters; the heights along a side
PLAYER = M * 7 // 10                    # the walker's radius: 0.7 meters
WATER = (4 * M) - M * 45 // 100         # ground lower than this is under water
STEEP = 614                             # a slope of 0.6, 1,024ths


def ground(x, z):
    r = math.hypot(x, z)
    return (0.25 * math.sin(x * .35 + 1) * math.sin(z * .3) + min(max((r - 19) / 6, 0), 1) ** 2 * 3.5 - min(max((9 - r) / 4, 0), 1) * .9)


def garden():
    """the heights, the things"""
    rnd = random.Random(SEED)
    heights = [round((ground(i / 2 - SIDE, j / 2 - SIDE) + 4) * 1024) for j in range(GRID) for i in range(GRID)]
    things = []

    def put(radius, turn, size, kind):
        things.append((round((radius * math.cos(turn) + SIDE) * M), round((radius * math.sin(turn) + SIDE) * M), round(size * M), kind))
    for i in range(14):
        put(18.2 if i % 2 else 11.6, i * 2 * math.pi / 14, 0.55 + 0.25 * rnd.random(), 0)
    for i in range(14):
        put(19.6 + 0.6 * rnd.random(), i * 2 * math.pi / 14 + .2, 0.30, 1)  # room to pass between a tree and the steep bank
    for i in range(14):                  # across the path from a stone: two things never stand so close that one is caught between them
        if i % 7:
            put(13.4 if i % 2 else 16.6, i * 2 * math.pi / 14, 0.12, 2)
    for n, a in enumerate(things):
        for b in things[:n]:
            assert math.hypot(a[0] - b[0], a[1] - b[1]) > a[2] + b[2] + 2 * PLAYER + M // 10
    return heights, things


SINE = [round(math.sin(i * 2 * math.pi / 1024) * 16384) for i in range(1024)]


def part(v, bits):                      # v / 2^bits, cut toward zero
    return -(-v >> bits) if v < 0 else v >> bits


class Walker:
    """sl_walk.n64, line by line"""

    def __init__(self, heights, things, x, z, turn):
        self.h, self.t, self.x, self.z, self.turn = heights, things, x, z, turn
        self.y = self.high(x, z)
        self.touched = self.stopped = 0
        self.hit = set()

    def high(self, x, z):
        """the ground's height there, or -1 where one cannot stand"""
        if x < M or z < M or x >= 53 * M or z >= 53 * M:
            return -1
        k = (z >> 15) * GRID + (x >> 15)
        fx, fz = x & 32767, z & 32767
        a, b, c, d = self.h[k], self.h[k + 1], self.h[k + GRID], self.h[k + GRID + 1]
        gx, gz = b - a + d - c, c - a + d - b
        if gx * gx + gz * gz > STEEP * STEEP:
            return -1
        y = ((a * (32768 - fx) + b * fx) * (32768 - fz) + (c * (32768 - fx) + d * fx) * fz) >> 24
        return -1 if y < WATER else y

    def place(self, x, z):
        """stand at (x, z), or beside the things that are there: 1, or 0 when that cannot be"""
        for _ in range(4):
            moved = 0
            for n, (cx, cz, r, _k) in enumerate(self.t):
                r += PLAYER
                dx, dz = x - cx, z - cz
                if -r < dx < r and -r < dz < r:
                    q = dx * dx + dz * dz
                    if q < r * r:
                        far = math.isqrt(q)
                        if far == 0:
                            dx = far = 1
                        # rounded up: outside for sure
                        ax, az = (abs(dx) * (r + 2) + far - 1) // far, (abs(dz) * (r + 2) + far - 1) // far
                        x = cx - ax if dx < 0 else cx + ax
                        z = cz - az if dz < 0 else cz + az
                        moved = 1
                        self.hit.add(n)
            if not moved:
                y = self.high(x, z)
                if y < 0:
                    return 0
                self.x, self.z, self.y = x, z, y
                return 1
            self.met = 1
        return 0

    def step(self, turn, walk, aside):
        self.turn = (self.turn + turn * 13) & 65535
        s, c = SINE[self.turn >> 6], SINE[((self.turn >> 6) + 256) & 1023]
        x = self.x + part((walk * s + aside * c) * 98, 14)
        z = self.z + part((walk * c - aside * s) * 98, 14)
        x0, z0, self.met = self.x, self.z, 0
        if not self.place(x, z):        # not there: along one side only, or not at all
            self.stopped += 1
            if not self.place(x, z0):
                self.place(x0, z)
        self.touched += self.met


def inside(things, x, z):
    return any((x - cx) ** 2 + (z - cz) ** 2 < (r + PLAYER) ** 2 for cx, cz, r, _ in things)

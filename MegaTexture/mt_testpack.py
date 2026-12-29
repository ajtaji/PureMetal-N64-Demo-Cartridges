#!/usr/bin/env python3
"""mt_testpack.py - a stand-in picture pack for "PureMetal tech demo: LoD and mega textures".

The idea shown here - mega textures on the Nintendo 64: a picture far larger than the 4 KB texture memory, kept as
mipmap levels cut into pieces that fit it and loaded as the view needs them - was demonstrated on real hardware by
James Lambert in "megatextures", his entry for the 2023 N64brew game jam (video: "How I implemented MegaTextures on
real Nintendo 64 hardware"). This program is an independent implementation in PureMetal, made from the public
description of the idea. It contains none of his code, tools or art.

WHAT IT IS. The demo draws a room from one file, mega.mtx: six large pictures, each kept as mipmap levels cut into
tiles of 32 x 32 texels. This tool writes a file of exactly that form whose tiles show WHERE THEY COME FROM instead of
a picture, so that a wrong tile, a mirrored one or a wrong level can be read off the screen:

  - the tile's ground colour is its level's (0 green, 1 blue, 2 yellow, 3 orange, 4 magenta, 5 cyan, 6 grey);
  - a dark line, 1 texel wide, runs along its border. Neighbours share their edge texels, so the lines meet in one;
  - three lines of white letters: the surface and the level ("0L3": surface 0, level 3), the row ("R07") and the
    column ("C12").

THE FORM (big-endian):
  +0 "PMMT"   +4 version 1   +8 bytes a tile 2048   +12 a tile's side 32   +16 surfaces S   +20 tiles in the file
  +24 the file's bytes   +28 checksum: the sum of all tile bytes as 32-bit words, modulo 2^32
  +32: S records of 64 bytes: +0 W0, +4 H0 (tiles at level 0, powers of two), +8 levels, +12 units a level-0 tile,
       +16 eight offsets from the file's start to level 0 .. 7's first tile (0: no such level), +48 .. +63 zero
  tiles from the next multiple of 2048 on: a level's tiles row by row, a tile's 32 rows of 32 texels, RGBA 5-5-5-1
  Level L of a surface has (W0 >> L) x (H0 >> L) tiles, up to the level whose shorter side is one tile.

USE
  python -I mt_testpack.py OUT.mtx            write the file, then check it
  python -I mt_testpack.py --verify FILE.mtx  check any file of this form: the header, every offset, the size, the
                                              checksum, and that neighbours share their edge texels. Exit 0: right
"""
import array
import struct
import sys

SIDE, TILE = 32, 2048
# the surfaces: name, W0, H0, units a level-0 tile
SURFACES = [("floor", 64, 64, 1), ("ceiling", 32, 32, 2), ("north wall", 64, 16, 1),
            ("east wall", 64, 16, 1), ("south wall", 64, 16, 1), ("west wall", 64, 16, 1)]
LEVEL_RGB = [(40, 130, 60), (40, 80, 190), (170, 140, 20), (200, 90, 20), (160, 40, 150), (20, 140, 150), (110, 110, 110)]
LINE, INK = (16, 16, 16), (255, 255, 255)

# a 5 x 7 letter: seven rows, five bits each, the left texel in bit 4
FONT = {"0": (14, 17, 19, 21, 25, 17, 14), "1": (4, 12, 4, 4, 4, 4, 14), "2": (14, 17, 1, 2, 4, 8, 31),
        "3": (31, 2, 4, 2, 1, 17, 14), "4": (2, 6, 10, 18, 31, 2, 2), "5": (31, 16, 30, 1, 1, 17, 14),
        "6": (6, 8, 16, 30, 17, 17, 14), "7": (31, 1, 2, 4, 8, 8, 8), "8": (14, 17, 17, 14, 17, 17, 14),
        "9": (14, 17, 17, 15, 1, 2, 12), "L": (16, 16, 16, 16, 16, 16, 31), "R": (30, 17, 17, 30, 20, 18, 17),
        "C": (14, 17, 16, 16, 16, 17, 14)}


def rgba(c):
    return ((c[0] >> 3) << 11) | ((c[1] >> 3) << 6) | ((c[2] >> 3) << 1) | 1


def levels_of(w, h):
    n = 1
    while min(w, h) >> n:
        n += 1
    return n


def glyphs():
    """letter -> the texel numbers it covers when its top left is texel 0 of a 32-wide tile"""
    return {ch: [r * SIDE + c for r in range(7) for c in range(5) if rows[r] >> (4 - c) & 1] for ch, rows in FONT.items()}


def ground(level):
    t, line = array.array("H", [rgba(LEVEL_RGB[level])]) * (SIDE * SIDE), rgba(LINE)
    for k in range(SIDE):
        t[k] = t[(SIDE - 1) * SIDE + k] = t[k * SIDE] = t[k * SIDE + SIDE - 1] = line
    return t


def big(a):
    if sys.byteorder == "little":
        a.byteswap()
    return a


def write(path):
    gl, ink, tiles, recs = glyphs(), rgba(INK), array.array("H"), b""
    first = (32 + 64 * len(SURFACES) + TILE - 1) // TILE * TILE
    count = 0
    for s, (_, w0, h0, units) in enumerate(SURFACES):
        n, offs = levels_of(w0, h0), []
        for lv in range(n):
            offs.append(first + count * TILE)
            base = ground(lv)
            for j in range(h0 >> lv):
                for i in range(w0 >> lv):
                    t = base[:]
                    for y, text in ((3, "%dL%d" % (s, lv)), (12, "R%02d" % j), (21, "C%02d" % i)):
                        for k, ch in enumerate(text):
                            at = y * SIDE + 7 + k * 6
                            for p in gl[ch]:
                                t[at + p] = ink
                    tiles.extend(t)
                    count += 1
        recs += struct.pack(">4I8I4I", w0, h0, n, units, *(offs + [0] * (8 - n)), 0, 0, 0, 0)
    body = big(tiles).tobytes()
    head = b"PMMT" + struct.pack(">7I", 1, TILE, SIDE, len(SURFACES), count, first + len(body), checksum(body)) + recs
    with open(path, "wb") as f:
        f.write(head.ljust(first, b"\0"))
        f.write(body)
    print("%s: %d surfaces, %d tiles, %d bytes" % (path, len(SURFACES), count, first + len(body)))


def checksum(body):
    a = array.array("I")
    assert a.itemsize == 4
    a.frombytes(body)
    return sum(big(a)) & 0xFFFFFFFF


def verify(path):
    with open(path, "rb") as f:
        d = f.read()
    bad = []

    def want(ok, what):
        if not ok and len(bad) < 20:
            bad.append(what)

    if len(d) < 32 or d[:4] != b"PMMT":
        print("%s: not a picture pack" % path)
        return 1
    ver, tb, side, ns, nt, size, chk = struct.unpack(">7I", d[4:32])
    want((ver, tb, side) == (1, TILE, SIDE), "version, tile bytes, side: %d %d %d" % (ver, tb, side))
    want(size == len(d), "the header says %d bytes, the file has %d" % (size, len(d)))
    want(ns == len(SURFACES), "%d surfaces, not %d" % (ns, len(SURFACES)))
    at = first = (32 + 64 * ns + TILE - 1) // TILE * TILE
    want(not any(d[32 + 64 * ns:first]), "bytes between the records and the first tile are not 0")
    edges = 0
    for s in range(ns):
        r = struct.unpack(">16I", d[32 + 64 * s:96 + 64 * s])
        w0, h0, n, units, offs = r[0], r[1], r[2], r[3], r[4:12]
        if s < len(SURFACES):
            want((w0, h0, units) == SURFACES[s][1:], "surface %d: %d x %d tiles of %d units" % (s, w0, h0, units))
        want(n == levels_of(w0, h0) and n <= 8, "surface %d: %d levels" % (s, n))
        want(not any(offs[n:]) and not any(r[12:]), "surface %d: fields that must be 0 are not" % s)
        for lv in range(min(n, 8)):
            w, h = w0 >> lv, h0 >> lv
            want(offs[lv] == at, "surface %d level %d starts at %d, not %d" % (s, lv, offs[lv], at))
            if at + w * h * TILE > len(d):
                want(False, "surface %d level %d runs past the file's end" % (s, lv))
                break
            for j in range(h):
                for i in range(w):
                    a = at + (j * w + i) * TILE
                    if i + 1 < w:
                        edges += 1
                        want(all(d[a + 64 * y + 62:a + 64 * y + 64] == d[a + TILE + 64 * y:a + TILE + 64 * y + 2] for y in range(SIDE)),
                             "surface %d level %d: tiles (%d, %d) and (%d, %d) differ along their edge" % (s, lv, i, j, i + 1, j))
                    if j + 1 < h:
                        edges += 1
                        b = a + w * TILE
                        want(d[a + 31 * 64:a + TILE] == d[b:b + 64],
                             "surface %d level %d: tiles (%d, %d) and (%d, %d) differ along their edge" % (s, lv, i, j, i, j + 1))
            at += w * h * TILE
    want(at == len(d) and nt == (len(d) - first) // TILE, "%d tiles in the header, the levels end at %d of %d bytes" % (nt, at, len(d)))
    want(checksum(d[first:len(d) & ~3]) == chk, "the checksum is not the header's")
    for b in bad:
        print("WRONG " + b)
    print("%s: %s (%d surfaces, %d tiles, %d shared edges, %d bytes, checksum %08X)"
          % (path, "WRONG" if bad else "right", ns, nt, edges, len(d), chk))
    return 1 if bad else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == "--verify":
        sys.exit(verify(a[1]))
    if len(a) != 1 or a[0].startswith("-"):
        sys.exit(__doc__)
    write(a[0])
    sys.exit(verify(a[0]))

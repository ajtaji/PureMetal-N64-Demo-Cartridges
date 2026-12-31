#!/usr/bin/env python3
"""nm_room.py - does everything the program loads fit the room it has there?

  python -I nm_room.py <folder>        the folder of a build (build.ps1), after the program is compiled

Reads the rooms from normal_maps.n64 itself, so a room changed there is the room checked here. A file, the finished meshes, or the
program's variables that need more stop the build, with their name.
"""
import os
import re
import struct
import sys


def meshes(path):
    """The bytes the temple's meshes take, as lpm_mesh.n64 lays them out: a head of 80 bytes, 24 a vertex (rounded up to 16 of
    them), 16 a batch, 24 for every 8 triangles of a batch. A batch: 32 triangles at most, in a window of 32 vertices that starts
    at a multiple of 4. And the most places a mesh is looked up at."""
    d = open(path, 'rb').read()
    _, pictures, count, _ = struct.unpack('>4s3i', d[:16])
    total = place = 0
    for k in range(count):
        h = struct.unpack('>8i', d[16 + pictures * 32 + k * 32:][:32])
        tris = [struct.unpack('>3H', d[h[3] + 6 * i:][:6]) for i in range(h[1])]
        batches, now, lo, hi = [], 0, 0, 0
        for t in tris:
            a, b = min(t), max(t)
            low, high = (min(lo, a), max(hi, b)) if now else (a, b)
            if now and (now == 32 or high >= (low & ~3) + 32):
                batches.append(now)
                now, low, high = 0, a, b
            now, lo, hi = now + 1, low, high
        batches.append(now)
        total += (80 + 24 * ((h[0] + 15) & ~15) + 16 * len(batches) + sum((n + 7) // 8 * 24 for n in batches) + 15) & ~15
        place = max(place, h[7])
    return total, place + 1


def main():
    here, out = os.path.dirname(os.path.abspath(__file__)), sys.argv[1]
    src = re.sub(r';.*', '', open(here + '/normal_maps.n64', encoding='utf-8').read())

    def value(text):
        n = 1
        for part in text.split('*'):
            part = part.strip()
            if part.startswith('#'):
                part = re.search(re.escape(part) + r'\s*=\s*(\$?\w+)', src)[1]
            n *= int(part[1:], 16) if part.startswith('$') else int(part)
        return n

    def room(pattern):
        found = re.findall(pattern, src)
        if len(found) != 1:
            raise SystemExit('nm_room: normal_maps.n64 has no single %s' % pattern)
        return value(found[0])

    def size(name):
        return os.path.getsize(os.path.join(out, name))
    made, places = meshes(os.path.join(out, 'nm_scene.bin'))
    end = int(re.search(r'^\s*([0-9A-Fa-f]{8})\s+__bss_end__', open(os.path.join(out, 'NormalMaps.bin.sym')).read(), re.M)[1], 16)
    texels = size('nm_tex.bin')
    font = {n: (room(r'LoadFile\(%d, @font%s\[0\], ([^)]+)\)' % (n, v)), room(r'font%s\.q\[(\d+)\]' % v) * 8) for n, v in ((1, 'A'), (2, 'B'))}
    rows = [
        ('small font', size('nm_small.pmft'), min(font[1])),
        ('title font', size('nm_title.pmft'), min(font[2])),
        ('temple file', size('nm_scene.bin'), min(room(r'LoadFile\(3, f, ([^)]+)\)'), value('#TEXELS') - value('#NORMALS'))),
        ('glow', size('nm_orb.bin'), min(room(r'LoadFile\(5, #GLOW, ([^)]+)\)'), value('#PROG') - value('#GLOW'))),
        ('texels, first part', value('#CUT'), value('#ZBUFFER') - value('#TEXELS')),
        ('texels, second part', texels - value('#CUT'), value('#RDPLISTS') - value('#TEXELS_B')),
        ('RSP program', size('NormalMaps.nm_prog.rspbin'), 0xA01C0000 - value('#PROG')),
        ('meshes', made, value('#MESHES_END') - value('#MESHES')),
        ('mesh places', places, value('#SLOTS')),
        ('program, variables', end - 0x80000400, value('#MESHES') - 0x80000400)]
    bad = [name for name, need, has in rows if need > has]
    for name, need, has in rows:
        print('  %-20s %7d of %7d%s' % (name, need, has, '   DOES NOT FIT' if need > has else ''))
    if texels != value('#TEXELS_BYTES'):
        bad.append('nm_tex.bin has %d bytes, #TEXELS_BYTES says %d' % (texels, value('#TEXELS_BYTES')))
    if bad:
        raise SystemExit('nm_room: does not fit: ' + '; '.join(bad))


if __name__ == '__main__':
    main()

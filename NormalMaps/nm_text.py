#!/usr/bin/env python3
"""nm_text.py - does every text fit its place?

  python -I nm_text.py <nm_small.pmft> <nm_title.pmft> <pmfont.py>

Reads the texts from nm_texts.pmi and lays them out as the program will, with the fonts it will use and the layout that pmfont.py
gives as the library's reference. The lines under the picture are made with the longest numbers they can hold, in every view. One
that does not fit stops the build, with its name.
"""
import importlib.util
import os
import re
import sys

LEFT, RIGHT = 16, 304            # the title card's box, and the most any line may reach
TEXT, FOOT = 42, 214             # normal_maps.n64: #TEXT, #FOOT


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    spec = importlib.util.spec_from_file_location('pmfont', sys.argv[3])
    sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[3])))
    pm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pm)
    small, title = ({0: (pm.PmFont(open(p, 'rb').read()), 0)} for p in sys.argv[1:3])
    src = open(here + '/nm_texts.pmi', encoding='utf-8').read()
    t = {k: v.replace('~', '\n') for k, v in re.findall(r'^#S_(\w+)\$ = "(.*)"', src, re.M)}
    prog = open(here + '/normal_maps.n64', encoding='utf-8').read()
    for name, want in (('TEXT', TEXT), ('FOOT', FOOT)):
        if not re.search(r'^#%s = %d\b' % (name, want), prog, re.M):
            raise SystemExit('nm_text: #%s of normal_maps.n64 is not %d any more' % (name, want))
    bad = []

    def fits(name, fonts, text, left, right, height=0, wrap=0, width=0, spacing=0):
        ents, lines, h = pm.layout(fonts, text.encode(), width, 0, 0, 0, wrap, spacing)
        wide = max(e[0] + e[3] for e in ents)
        ok = left + wide <= right and (height == 0 or h <= height) and (wrap or lines == 1)
        print('  %-28s %3d wide of %3d, %3d high%s, %d lines%s' % (name, wide, right - left, h, ' of %d' % height if height else '', lines, '' if ok else '   DOES NOT FIT'))
        if not ok:
            bad.append(name)
    fits('title page 1, its heading', title, t['HEAD_A'], LEFT, RIGHT)
    fits('title page 2, its heading', title, t['HEAD_B'], LEFT, RIGHT)
    fits('title pages, the foot', small, t['FOOT'], LEFT, RIGHT)
    fits('title page 1', small, t['CARD_A'], LEFT, RIGHT, FOOT - TEXT, 2, RIGHT - LEFT, 1)
    fits('title page 2', small, t['CARD_B'], LEFT, RIGHT, FOOT - TEXT, 2, RIGHT - LEFT, 1)
    for v in range(5):
        fits('view %d, line 1' % v, small, t['VIEW_%d' % v] + t['GAP'] + '16' + t['LIGHTS'] + '20.0' + t['RATE'], 20, RIGHT)
    fits('every view, line 2', small, t['STEP'] + '44.4' + t['SHOWN'] + '144.4' + t['LATE'] + '4444', 20, RIGHT)
    fits('every view, line 3', small, t['LIGHTING'] + '44.4' + t['CPU'] + '44.4' + t['MS'], 20, RIGHT)
    if bad:
        raise SystemExit('nm_text: does not fit: ' + '; '.join(bad))


if __name__ == '__main__':
    main()

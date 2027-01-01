# sv_level.py - what one walks on and round, and what a stick means; for the PureMetal Forge demo SplatGarden
#   main(folder)     writes the files of sm_order.py, then sv_ground.bin, sv_things.bin and sv_sine.bin
import os
import struct
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sl_make as W                      # the ground, the things, the walking
import sm_order as M                     # the splats

LEFT, RIGHT = 2, 1                       # the C buttons that step aside
DEAD = 8                                 # a stick so near its middle is at rest
SIDE_STEP = 60


def hand(buttons, x, y):
    """as Hand of sv_walk.n64: a controller's buttons and stick -> SlStep's turn, walk, aside, each -80 to 80"""
    x, y = [0 if -DEAD < w < DEAD else min(max(w, -80), 80) for w in (x, y)]
    turn = -((x * abs(x) + 40) // 80) if x > 0 else (x * x + 40) // 80          # a small push turns a little; to the right is down in SlStep's turn
    aside = SIDE_STEP * (bool(buttons & LEFT) - bool(buttons & RIGHT))
    return turn, y, aside


def main(out):
    M.main(out)
    heights, things = W.garden()
    for name, data in (("ground", struct.pack(">%dH" % len(heights), *heights)), ("things", b"".join(struct.pack(">4i", *t) for t in things)),
                       ("sine", struct.pack(">1024h", *W.SINE))):
        with open(os.path.join(out, "sv_%s.bin" % name), "wb") as f:
            f.write(data)

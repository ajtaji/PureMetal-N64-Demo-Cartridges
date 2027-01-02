# ho_hand.py - the arithmetic of ho_hand.n64, for the scripts
#   the turn and the heading that it works with, in its whole numbers
import math
import sys

sys.dont_write_bytecode = True
TOUR, VISITOR, BACK, JOIN = range(4)
TOUCH, IDLE, SHOWN, FADE, SHRINK, TURN, STICK, TRIED, SECOND = 16, 15, 5, 10, 40, 546, 51, 10, 60
START, C_LEFT = 0x1000, 2


def wrap(d):
    return (d + 32768 & 65535) - 32768


def part(v, a, b):                       # v x a / b, cut toward 0
    return -(-v * a // b) if v < 0 else v * a // b


def arc(r):
    return r * (8192 + ((1024 - r) * 2848 >> 10)) >> 10


def heading(dx, dz):
    x, z = abs(dx), abs(dz)
    if x == z == 0:
        return 0
    a = arc((x << 10) // z) if x <= z else 16384 - arc((z << 10) // x)
    if dz < 0:
        a = 32768 - a
    return (-a if dx < 0 else a) & 65535


def axis(v):
    return ((v & 255) + 128 & 255) - 128


def word(x, y, buttons=0):
    return buttons << 16 | (x & 255) << 8 | y & 255


def touched(w):
    return w >> 16 != 0 or abs(axis(w >> 8)) >= TOUCH or abs(axis(w)) >= TOUCH



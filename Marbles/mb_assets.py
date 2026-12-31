"""mb_assets.py - the pictures of the marbles demo, worked out here: nothing is downloaded.

    python -I mb_assets.py OUTDIR

writes OUTDIR/mb_art.bin:
    0     the glass: 32 x 128 texels, 4 bits each: one marble from four sides, one below the other
    2048  its palettes, 16 colours each (RGBA 5551): eight colours of glass, then one of clear glass for the views, eight times
    2560  wood: 64 x 64 texels, 4 bits each, and its palette (2080 bytes)
    4640  the squares of the grid's distance test, 256 numbers of 16 bits (mb_grid.n64)
and OUTDIR/mb_art.png to look at.
"""
import sys, os, re
import numpy as np
from PIL import Image, ImageFont


def rgba(c, a=1):
    r, g, b = [int(min(31, max(0, round(v * 31)))) for v in c]
    return r << 11 | g << 6 | b << 1 | a


def pack4(ix):
    ix = ix.reshape(-1, 2)
    return bytes((ix[:, 0] << 4 | ix[:, 1]).astype(np.uint8))


def bayer(h, w):
    m = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0 + 1 / 32
    return np.tile(m, (h // 4, w // 4))


# ---- the glass. Colour numbers: 0 clear, 1 - 6 glass from dark to bright, 7 - 11 the thread in it, 12 - 14 the lamp in it, 15 the edge
LIGHT = np.array([-0.45, 0.68, 0.58])
LIGHT = LIGHT / np.linalg.norm(LIGHT)


def marble(turn, s=4):
    n = 32 * s
    y, x = np.mgrid[0:n, 0:n]
    x = (x + 0.5) / n * 32 - 16
    y = 16 - (y + 0.5) / n * 32
    r2 = (x * x + y * y) / 15.0 ** 2
    inside = r2 < 1
    z = np.sqrt(np.maximum(0, 1 - r2))
    p = np.stack([x / 15.0, y / 15.0, z], -1)
    lam = np.maximum(0, p @ LIGHT)
    far = np.maximum(0, -(p[..., 0] * LIGHT[0] + p[..., 1] * LIGHT[1]))           # the light gathers on the side away from the lamp
    glass = 0.16 + 0.42 * lam + 0.85 * far ** 1.6 * (0.35 + 0.65 * z)
    glass = glass * (0.45 + 0.55 * np.minimum(1, z * 2.4))                          # darker at the edge
    # the thread: two ribbons twisted about an axis, seen through the front half (a little larger, as a lens shows it)
    q = p * np.array([0.8, 0.8, 0.55])
    a, b = np.deg2rad(28), np.deg2rad(turn)
    u = q[..., 0] * np.cos(a) + q[..., 1] * np.sin(a)
    v = -q[..., 0] * np.sin(a) + q[..., 1] * np.cos(a)
    w = q[..., 2]
    v, w = v * np.cos(b) - w * np.sin(b), v * np.sin(b) + w * np.cos(b)
    ang = np.arctan2(w, v) + 2.6 * u
    rad = np.sqrt(v * v + w * w)
    ribbon = np.cos(2 * ang) * np.minimum(1, rad * 3) - 0.35 - 0.9 * np.maximum(0, np.abs(u) - 0.55)
    thread = ribbon > 0
    shade = 0.35 + 0.65 * lam + 0.25 * far
    h = LIGHT + np.array([0, 0, 1.0])
    h = h / np.linalg.norm(h)
    lamp = np.maximum(0, p @ h) ** 70
    out = np.zeros((32, 32), int)
    lv = bayer(32, 32)
    for j in range(32):
        for i in range(32):
            c = (slice(j * s, j * s + s), slice(i * s, i * s + s))
            m = inside[c]
            if m.mean() < 0.5:
                continue
            f = lambda k: k[c][m].mean()
            t = lv[j, i] - 0.5
            if f(lamp) > 0.22:
                out[j, i] = 12 + int(min(2, max(0, np.floor(f(lamp) * 3.2 + t * 0.5))))
            elif r2[c][m].mean() > 0.93:
                out[j, i] = 15
            elif thread[c][m].mean() > 0.5:
                out[j, i] = 7 + int(min(4, max(0, np.floor((f(shade) - 0.35) * 5.6 + t * 0.9 + 0.5))))
            else:
                out[j, i] = 1 + int(min(5, max(0, np.floor(f(glass) * 6.2 + t * 0.9))))
    return out


#        glass, as its brightest; thread
KINDS = [((1.00, 0.20, 0.18), (1.00, 0.86, 0.80)), ((1.00, 0.62, 0.12), (1.00, 0.98, 0.86)), ((0.16, 0.86, 0.34), (0.96, 1.00, 0.62)),
         ((0.20, 0.46, 1.00), (0.90, 0.95, 1.00)), ((0.78, 0.30, 0.95), (1.00, 0.84, 0.35)), ((0.16, 0.84, 0.90), (1.00, 0.50, 0.40)),
         ((0.92, 0.94, 0.98), (0.25, 0.45, 0.95)), ((1.00, 0.42, 0.62), (0.98, 0.98, 1.00))]


def palette(glass, thread):
    g, t = np.array(glass), np.array(thread)
    c = [rgba((0, 0, 0), 0)]
    for k in range(6):
        f = [0.17, 0.32, 0.50, 0.70, 0.90, 1.0][k]
        c.append(rgba(g * f + (0.22 if k == 5 else 0.0)))
    for k in range(5):
        c.append(rgba(t * [0.38, 0.54, 0.70, 0.86, 1.0][k]))
    for k in range(3):
        c.append(rgba(g * [0.35, 0.18, 0.0][k] + [0.65, 0.82, 1.0][k]))
    c.append(rgba(g * 0.12))
    return c


def quantised(img, count, name):
    im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).quantize(count, dither=Image.Dither.FLOYDSTEINBERG)
    p = np.array(im.getpalette()[:count * 3]).reshape(-1, 3) / 255.0
    return np.array(im), [rgba(c) for c in p] + [1] * (16 - len(p))


def noise(n, cells, seed):
    """smooth noise that repeats after n texels"""
    g = np.random.default_rng(seed).random((cells[0], cells[1]))
    y, x = np.mgrid[0:n, 0:n]
    fy, fx = y * cells[0] / n, x * cells[1] / n
    j, i = fy.astype(int), fx.astype(int)
    a, b = fy - j, fx - i
    a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
    v = lambda p, q: g[p % cells[0], q % cells[1]]
    return (v(j, i) * (1 - b) + v(j, i + 1) * b) * (1 - a) + (v(j + 1, i) * (1 - b) + v(j + 1, i + 1) * b) * a


def wood():
    y, x = np.mgrid[0:64, 0:64]
    bend = noise(64, (3, 2), 4) * 9 + noise(64, (6, 3), 5) * 4
    ring = 0.5 + 0.5 * np.sin((y * 2 * np.pi * 7 / 64) + bend)
    grain = noise(64, (32, 4), 6)
    k = 0.52 + 0.30 * ring + 0.22 * (grain - 0.5)
    pores = noise(64, (64, 8), 8) > 0.86
    k = np.where(pores, k * 0.80, k)
    a, b = np.array([0.62, 0.40, 0.22]), np.array([1.0, 0.80, 0.56])
    return a + (b - a) * k[..., None]


def main(out):
    glass = np.concatenate([marble(t) for t in (0, 45, 90, 135)])
    pals = [palette(*k) for k in KINDS]
    clear = [palette((0.92, 0.92, 0.92), (1, 1, 1))] * 8
    w, wp = quantised(wood(), 16, "wood")
    squares = [((k * 8 + 4 - 1024) ** 2) >> 5 for k in range(256)]
    words = lambda l: b"".join(int(v).to_bytes(2, "big") for v in l)
    data = pack4(glass) + b"".join(words(p) for p in pals + clear)
    data += pack4(w) + words(wp) + words(squares)
    assert len(data) == 5152, len(data)
    open(os.path.join(out, "mb_art.bin"), "wb").write(data)
    look = lambda ix, p: np.array([[(v >> 11) * 8, (v >> 6 & 31) * 8, (v >> 1 & 31) * 8] if v & 1 else [40, 46, 60] for v in p], np.uint8)[ix]
    sheet = np.zeros((128, 32 * 9 + 64, 3), np.uint8)
    for k in range(9):
        sheet[:, k * 32:k * 32 + 32] = look(glass, (pals + clear)[k])
    sheet[:64, 288:352] = look(w, wp)
    Image.fromarray(sheet).resize((352 * 3, 128 * 3), 0).save(os.path.join(out, "mb_art.png"))


# ----------------------------------------------------------------------
#  What the build checks, so that no run is needed for it: the texts at their longest against the room they have, and the light's
#  numbers (the library takes 1.0 for full light). A wrong one stops the build.
# ----------------------------------------------------------------------
HERE = os.path.dirname(os.path.abspath(__file__))
SMALL, TITLE = 11, 14                       # the sizes build.ps1 gives tools/pmfont.py
LINES = [                                   # the text, its size, the room from its left edge to 16 pixels before the picture's
    ("The grid: how full   30.0 pictures/s   late 9999", SMALL, 284),
    ("1000 marbles   9999 pairs   2 steps x 2 passes", SMALL, 284),
    ("CPU grid 99.9   RSP steps 99.9   picture 99.9 ms", SMALL, 284),
]


CARDS = [                                   # the title card's two pages, 288 wide, from 40 to above the line at 214
    'Glass marbles pour into a bowl and down steps; an iron ball swings through. Every marble collides with its neighbours.\nThe CPU finds the pairs that may touch in a grid; the RSP\'s vector unit pushes them apart, eight at a time.\nPosition based dynamics as in Mueller, Heidelberger, Hennix and Ratcliff, "Position Based Dynamics", 2007, and Jakobsen, "Advanced Character Physics", 2001.\nMany balls on the N64 came before: Ball Sandbox N64 by jaw201106, 2026; particles on the RSP: sand64 by hermespertti, 2026.',
    '^1Stick^0: swings the ball\n^1B^0: pours again\n^1A^0 or ^1Z^0: the marbles, the grid, the pushes\n^1L^0, ^1R^0: fewer or more marbles\n^1C left, right, up, down^0: the camera\n^1Start^0: the tour from its beginning\n\nThe camera makes its tour until a hand is on the controller, and again after ten seconds without one.\n\nThe font: Lato.',
]
LINE = 14 + 1                               # a line of the small font, and what the page's LpmTextParams puts between two


def width(text, size):                      # as tools/pmfont.py counts: every letter's own advance, in quarters of a pixel
    font = ImageFont.truetype(os.path.join(HERE, "Lato-Regular.ttf"), size)
    return sum(round(font.getlength(c) * 4) for c in text) / 4


def check():
    source = open(os.path.join(HERE, "marbles.n64")).read()
    for text, size, room in LINES:
        w = width(text, size)
        if w > room:
            sys.exit("too long, %.0f of %d pixels: %s" % (w, room, text))
    for page in CARDS:
        rows = 0
        for part in re.sub(r"\^\d", "", page).split("\n"):
            rows, line = rows + 1, ""
            for word in part.split(" "):
                if line and width(line + " " + word, SMALL) > 286:
                    rows, line = rows + 1, word
                else:
                    line = (line + " " + word).strip()
        if rows * LINE > 214 - 40:
            sys.exit("the title card's page has %d lines" % rows)
        if any(p.replace("^0", "").strip() and p.split('"')[0] not in source for p in page.split("\n")):
            sys.exit("the title card in marbles.n64 has other words than here")
    for call in re.findall(r"LpmT3d(?:Ambient|LightDir)\(([^)]*)\)", source):
        if any(abs(float(v)) > 1.0 for v in re.findall(r"-?\d+\.\d+", call)):
            sys.exit("light over 1.0: " + call)


check()
main(sys.argv[1] if len(sys.argv) > 1 else ".")

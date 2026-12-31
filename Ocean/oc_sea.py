"""oc_sea.py - the sea's numbers for the RSP: the wind's spectrum as wave tables, the transform's twiddles

The spectrum is the one Jerry Tessendorf gives in "Simulating Ocean Water" (1999 to 2001), after Phillips:
    P(k) = A exp(-1 / (k L)^2) / k^4 |k . wind|^p        L: the longest wave the wind makes
Every wave gets a random height from it, once, here. Two seas are made: the long one, 80 units square, for the surface, and
a short one, 10 units square, for the small chop on it.

A wave table, for one complex transform of 64 x 64: 16 bytes (the sine's numbers), then 512 records of 96 bytes, a row of eight waves each:
P Q R U (16 bits each), w (turns of a 60th of a second x 65,536), w's next 16 bits. The rows and the columns stand in the order of
the index's base-4 digits reversed, as the transform wants them. oc_wave.n64rsp explains the sums.
"""
import numpy as np

N = 64
G = 9.81
LONG, SHORT = 80.0, 10.0                     # the two seas' sizes in units (metres)
WIND = np.array([0.35, 0.94]) / np.hypot(0.35, 0.94)
HEIGHT = 8192                                # numbers a unit of height; a slope of 1 is 32,768, a sharpness of 1 is 24,576
SINE = (0.5702431, -0.6417118, 0.0714687)    # sin(pi/2 u) = u + u (c0 + c1 u^2 + c2 u^4)
SCALE = 1 / 8                                # what the two directions multiply by together


def digits(i):
    return ((i & 3) << 4) | (i & 12) | (i >> 4)


ORDER = np.array([digits(i) for i in range(N)])


def waves(size):
    n = (np.arange(N) + N // 2) % N - N // 2
    kx, kz = np.meshgrid(2 * np.pi * n / size, 2 * np.pi * n / size)
    return kx, kz, np.hypot(kx, kz)


def spectrum(size, longest, least, most, seed, spread, against, small):
    """The waves' complex heights, [kz][kx]: those with least < k <= most."""
    kx, kz, k = waves(size)
    k0 = np.where(k == 0, 1, k)
    c = (kx * WIND[0] + kz * WIND[1]) / k0
    p = np.exp(-1 / (k0 * longest) ** 2) / k0 ** 4 * np.abs(c) ** spread * np.where(c < 0, against, 1) * np.exp(-(k * small) ** 2)
    p[(k <= least) | (k > most) | (k == 0)] = 0
    p[N // 2, :] = 0
    p[:, N // 2] = 0
    r = np.random.default_rng(seed)
    return (r.normal(size=(N, N)) + 1j * r.normal(size=(N, N))) * np.sqrt(p / 2)


def other(a):                                # the wave that runs against each one
    return np.roll(a[::-1, ::-1], (1, 1), (0, 1))


def seas():
    """The two seas at their greatest wind: the long one with a height of 0.8 in the mean, the short one with a slope of 0.18."""
    a = spectrum(LONG, 7.5, 0, 2 * np.pi * 15 / LONG, 11, 4, 0.05, 0.15)
    a *= 0.8 / np.std(at_moment(a, LONG, 0, lambda x, z, k: 1).real)
    b = spectrum(SHORT, 3.0, 2 * np.pi * 14 / LONG, 12.0, 12, 2, 0.3, 0.05)
    b *= 0.18 / np.std(at_moment(b, SHORT, 0, lambda x, z, k: 1j * z).real)
    return a, b


def at_moment(h, size, t, factor):
    """The reference in floating point: the field(s) at t seconds, [z][x]."""
    kx, kz, k = waves(size)
    w = np.sqrt(G * k)
    f = h * np.exp(-1j * w * t) + np.conj(other(h)) * np.exp(1j * w * t)
    return np.fft.ifft2(f * factor(kx, kz, k)) * N * N


# what each table's transform gives: real part + i x imaginary part
FACTORS = (
    ("long", lambda x, z, k: HEIGHT + 1j * (1j * x) * 32768),        # the height, the slope across
    ("long", lambda x, z, k: 1j * z * 32768 + 1j * k * 24576),       # the slope along, how sharp the crest is
    ("short", lambda x, z, k: 1j * x * 32768 + 1j * (1j * z) * 32768))  # the chop's two slopes


def table(h, size, factor):
    kx, kz, k = waves(size)
    m = factor(kx, kz, k) / SCALE
    a = np.conj(other(h)) * m
    b = h * m
    parts = [a.real + b.real, b.imag - a.imag, a.imag + b.imag, a.real - b.real]
    top = max(np.abs(p).max() for p in parts)
    if top > 32767:
        raise SystemExit("a wave is too high for 16 bits: %d" % top)
    turn = np.sqrt(G * k) / (2 * np.pi) / 60 * 65536 * 65536
    turn = np.round(turn).astype(np.int64)
    parts += [turn >> 16, turn & 0xFFFF]
    out = np.zeros((N, 8, 6, 8), dtype=">u2")
    for i, p in enumerate(parts):
        out[:, :, i] = (np.round(p).astype(np.int64)[ORDER][:, ORDER] & 0xFFFF).reshape(N, 8, 8)
    sine = np.array([16384] + [int(round(c * 32768)) for c in SINE] + [0] * 4, dtype=">i2")
    return sine.tobytes() + out.tobytes()


def twiddles(scale):
    """Three rounds of butterflies of four: c1 s1 c2 s2 c3 s3 -s1 -s2, times the round's scale."""
    q = lambda v: max(-32768, min(32767, int(round(v * 32768))))
    out = []
    for m in (1, 4, 16):
        for j in range(m):
            w = [np.exp(2j * np.pi * j * n / (4 * m)) * scale for n in (1, 2, 3)]
            out += [q(w[0].real), q(w[0].imag), q(w[1].real), q(w[1].imag), q(w[2].real), q(w[2].imag), q(-w[0].imag), q(-w[1].imag)]
    return np.array(out, dtype=">i2").tobytes()


def sea_file():
    """0 and 512 the twiddles of the two directions; from 1,024 the three wave tables, 49,168 bytes each."""
    a, b = seas()
    out = twiddles(0.49998).ljust(512, b"\0") + twiddles(0.99999).ljust(512, b"\0")
    for sea, factor in FACTORS:
        out += table(a, LONG, factor) if sea == "long" else table(b, SHORT, factor)
    return out

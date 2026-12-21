#!/usr/bin/env python3
"""Render this theme's wallpapers natively at 3840x2160.

    python3 scripts/render-backgrounds.py [name ...] [--out DIR]

Needs numpy and Pillow. Accents are read from colors.toml, and every random
choice is seeded, so the same versions give the same picture.
"""
import argparse
import math
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
W, H = 3840, 2160
SS = 3  # supersampling for polygon masks

PALETTE = dict(re.findall(r'^(\w+)\s*=\s*"(#[0-9a-f]{6})"',
                          (ROOT / "colors.toml").read_text(), re.M))


def rgb(c):
    c = PALETTE.get(c, c).lstrip("#")
    return np.array([int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


PURPLE, PINK, CYAN = rgb("blue"), rgb("magenta"), rgb("cyan")
ORANGE, YELLOW, GREEN, RED = rgb("orange"), rgb("yellow"), rgb("green"), rgb("red")
# The wallpaper field: Dracula's background hue, darker and more saturated.
INK, FIELD, LIFT = rgb("#0c0b16"), rgb("#13121f"), rgb("#24213d")

Y, X = np.mgrid[0:H, 0:W].astype(np.float32)


# --- helpers ---------------------------------------------------------------

def step(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ramp(t, *stops):
    """Colour ramp; stops are (position, rgb)."""
    p = [s[0] for s in stops]
    return np.stack([np.interp(t, p, [s[1][i] for s in stops])
                     for i in range(3)], -1).astype(np.float32)


def over(img, colour, a):
    img += (colour - img) * a[..., None]


def glow(img, colour, a):
    """Screen blend, so light never clips."""
    img += (1 - img) * colour * np.clip(a, 0, 1)[..., None]


def blur(a, r):
    """Three box passes, close to a gaussian of about radius r."""
    r = max(1, int(r))
    for axis in (0, 1) * 3:
        pad = [(0, 0), (0, 0)]
        pad[axis] = (r + 1, r)
        c = np.cumsum(np.pad(a, pad, mode="edge"), axis, dtype=np.float64)
        n = c.shape[axis]
        hi, lo = [slice(None)] * 2, [slice(None)] * 2
        hi[axis], lo[axis] = slice(2 * r + 1, n), slice(0, n - 2 * r - 1)
        a = ((c[tuple(hi)] - c[tuple(lo)]) / (2 * r + 1)).astype(np.float32)
    return a


def noise(rng, sx, sy, octaves=5):
    """Fractal value noise in 0..1; sx, sy are the largest feature size."""
    out, amp, total = np.zeros((H, W), np.float32), 1.0, 0.0
    for o in range(octaves):
        gw, gh = int(W / sx * 2 ** o) + 4, int(H / sy * 2 ** o) + 4
        g = Image.fromarray(rng.random((gh, gw)).astype(np.float32))
        out += amp * np.asarray(g.resize((W, H), Image.BICUBIC))
        total, amp = total + amp, amp * 0.5
    return out / total


def mask(draw_fn):
    im = Image.new("L", (W * SS, H * SS))
    d = ImageDraw.Draw(im)
    draw_fn(lambda pts, v=255: d.polygon([(x * SS, y * SS) for x, y in pts], fill=v))
    return np.asarray(im.reduce(SS), np.float32) / 255


def shift(a, dx, dy):
    return np.roll(a, (dy, dx), (0, 1))


def ridge(rng, base, amp, rough=0.55, n=9):
    """Midpoint-displaced skyline."""
    p = np.array([rng.uniform(-1, 1) for _ in range(4)])
    s = 1.0
    for _ in range(n):
        s *= rough
        mid = (p[:-1] + p[1:]) / 2 + rng.uniform(-s, s, len(p) - 1)
        q = np.empty(len(p) * 2 - 1)
        q[::2], q[1::2] = p, mid
        p = q
    return base - amp * np.interp(np.arange(W), np.linspace(0, W, len(p)), p)


def below(line):
    return np.clip(Y - line[None, :].astype(np.float32) + 0.5, 0, 1)


def stars(img, rng, count, area):
    a = np.zeros((H, W), np.float32)
    for _ in range(count):
        x, y = rng.integers(4, W - 4), int(rng.random() ** 1.3 * area) + 4
        r, v = rng.choice([0.8, 1.1, 1.7], p=[.6, .32, .08]), rng.uniform(.15, .75)
        yy, xx = np.mgrid[-4:5, -4:5]
        a[y - 4:y + 5, x - 4:x + 5] += v * np.exp(-(xx ** 2 + yy ** 2) / (2 * r * r))
    return a


def arc_ring(r, radius, width):
    return np.clip(width / 2 - np.abs(r - radius) + .5, 0, 1)


# --- pictures --------------------------------------------------------------

def moonrise():
    """A castle on its crag in front of a pink moon."""
    rng = np.random.default_rng(1897)
    mx, my, mr = 2640, 800, 500
    d = np.hypot(X - mx, Y - my)

    img = ramp(Y / H, (0, INK), (.35, rgb("#161427")), (.72, rgb("#2c2549")), (1, rgb("#1a172c")))
    st = stars(img, rng, 900, 1100) * step(mr + 60, mr + 900, d)
    glow(img, rgb("#d9d2ff"), st)
    glow(img, PURPLE, .42 * np.exp(-np.maximum(d - mr, 0) / 420))
    glow(img, PINK, .22 * np.exp(-np.maximum(d - mr, 0) / 120))

    # Moon: lit from the upper left, with soft maria.
    lit = ((X - mx) * .55 + (Y - my) * .83) / mr
    face = ramp((lit + 1) / 2, (0, rgb("#ffc4e6")), (.45, PINK * .97), (1, rgb("#8f62cf")))
    maria = step(.50, .66, noise(rng, 420, 420, 6))
    face *= (1 - .20 * maria)[..., None]
    for _ in range(26):
        a, q = rng.uniform(0, 2 * math.pi), mr * math.sqrt(rng.random()) * .92
        cx, cy, cr = mx + q * math.cos(a), my + q * math.sin(a), rng.uniform(8, 34)
        e = np.hypot(X - cx, Y - cy) / cr
        face *= (1 - .07 * step(1.1, .5, e))[..., None]
        face += .025 * (np.exp(-((e - 1.05) / .13) ** 2))[..., None]
    over(img, np.clip(face, 0, 1), np.clip(mr - d + .5, 0, 1))

    # Long cloud bars, brighter near the moon.
    band = step(.50, .80, noise(rng, 1900, 210, 6)) * step(260, 700, Y) * step(1500, 1050, Y)
    near = np.exp(-(d / 900) ** 2)[..., None]
    over(img, rgb("#241f3d") * (1 - near) + rgb("#7d4b92") * near, band * (.25 + .5 * near[..., 0]))

    # Ridges: each nearer one darker, with mist lying in the valley before it.
    for base, amp, col, mist in ((1330, 150, "#3a3060", .55), (1500, 130, "#2a2448", .5),
                                 (1680, 110, "#1d1a33", .42)):
        line = ridge(rng, base, amp)
        m = below(line)
        body = rgb(col) + (rgb("#54407f") - rgb(col)) * (step(0, 420, Y - line[None, :]) * mist)[..., None]
        over(img, body, m)
        rim = np.clip(m - shift(m, 0, 4), 0, 1) * np.exp(-((X - mx) / 1000) ** 2)
        glow(img, PINK, rim * .35)
    fog = noise(rng, 1500, 260, 5)
    glow(img, rgb("#6a4d9c"), .42 * step(.35, .8, fog) * np.exp(-((Y - 1640) / 170) ** 2))

    # The crag, as a skyline that rises to a shelf under the castle.
    xs = np.arange(W)
    prof = np.interp(xs, [0, 1750, 1960, 2120, 2290, 2420, 2560, 3180, 3260, 3400, 3560, 3840],
                     [2300, 2130, 1990, 1760, 1600, 1350, 1240, 1240, 1330, 1620, 1800, 1930])
    jag = ridge(np.random.default_rng(6), 0, 60, .68, 10)
    prof = prof + jag * np.interp(xs, [2380, 2600, 3140, 3300], [1, .12, .12, 1])
    lights = []

    def castle(p):
        def box(x, y, w, h):
            p([(x, y), (x + w, y), (x + w, y + h), (x, y + h)])

        def battlement(x, y, w, n):
            u = w / (2 * n - 1)
            for i in range(n):
                box(x + 2 * i * u, y - u * 1.1, u, u * 1.3)

        def tower(cx, top, w, roof, base=1300, corbel=True, flag=False):
            box(cx - w / 2, top, w, base - top)
            c = w * .62 if corbel else w * .54
            p([(cx - w / 2, top + w * .5), (cx - c, top + w * .22), (cx - c, top), (cx + c, top),
               (cx + c, top + w * .22), (cx + w / 2, top + w * .5)])
            k = c * 1.12
            # slightly concave cone
            p([(cx - k, top + 2), (cx - k * .52, top - roof * .36), (cx - k * .2, top - roof * .72),
               (cx, top - roof), (cx + k * .2, top - roof * .72), (cx + k * .52, top - roof * .36),
               (cx + k, top + 2)])
            box(cx - 1.6, top - roof - 34, 3.2, 40)
            if flag:
                y = top - roof - 34
                p([(cx, y), (cx + 46, y + 7), (cx + 30, y + 14), (cx + 48, y + 23), (cx, y + 24)])

        def gable(x, y, w, h):
            p([(x, y), (x + w / 2, y - h), (x + w, y)])

        # curtain wall, halls, keep
        box(2530, 1130, 680, 220); battlement(2530, 1130, 680, 25)
        box(2640, 980, 230, 300); gable(2628, 984, 254, 150)
        box(2850, 900, 270, 400); battlement(2850, 900, 270, 9)
        box(2905, 760, 160, 300); gable(2895, 764, 180, 170)
        for x in (2668, 2724, 2780, 2836):          # hall pinnacles
            p([(x - 7, 985), (x, 900), (x + 7, 985)])
        tower(2985, 610, 92, 300, flag=True)
        tower(2885, 800, 58, 210); tower(3095, 770, 64, 230)
        tower(2700, 890, 62, 230); tower(2612, 1010, 70, 200, flag=True)
        tower(2548, 1090, 56, 150); tower(3178, 980, 74, 210); tower(3222, 1110, 50, 130)
        tower(2802, 1050, 52, 140, corbel=False)
        tower(3040, 700, 30, 130, corbel=False); tower(2934, 730, 28, 120, corbel=False)
        # viaduct: piers and deck running left to the near ridge
        p([(2560, 1262), (2560, 1292), (660, 1579), (660, 1551)])

    def arches(p):
        for i in range(-8, 9):
            x0 = 1560 + i * 106
            deck = 1452 - (x0 + 40 - 1500) * .151 + 14
            pts = [(x0 + 78, 2160), (x0, 2160)]
            pts += [(x0 + 39 - 39 * math.cos(t), deck + 40 - 40 * math.sin(t))
                    for t in np.linspace(0, math.pi, 24)]
            p(pts)

    keep = mask(castle)
    deck = keep * (X < 2500)  # the viaduct's roadway, drawn with its piers
    keep = keep - deck
    span = mask(lambda p: p([(660, 1567), (2560, 1280), (2560, 2160), (660, 2160)]))
    span = np.maximum(span * (1 - mask(arches)), deck)
    rock = np.maximum(below(prof), 0)
    crag = np.maximum(rock, keep)

    # The viaduct stands behind the crag's flank and fades into the mist.
    fade = step(1980, 1500, Y) * step(800, 1900, X)
    over(img, rgb("#1b1830"), span * fade)
    glow(img, PINK, np.clip(span - shift(span, 3, 3), 0, 1) * .25 * fade)
    glow(img, rgb("#6a4d9c"), .30 * np.exp(-((Y - 1780) / 130) ** 2) * step(.3, .75, fog))

    tone = ramp((Y - 500) / 1500, (0, rgb("#120f20")), (.5, rgb("#17142a")), (1, rgb("#100e1c")))
    strata = noise(np.random.default_rng(9), 150, 130, 6)
    facet = np.clip((shift(strata, 7, 7) - strata) * 9, 0, 1) * rock * (1 - keep)
    over(img, tone, crag)
    glow(img, rgb("#7a5bb0"), facet * .26 * step(2100, 1300, Y))
    # Moonlight catches the edges facing it.
    for m, k in ((crag, .75), (keep, .30)):
        side = np.where(X < mx, -4, 4)
        r = np.where(side < 0, np.clip(m - shift(m, -3, 3), 0, 1), np.clip(m - shift(m, 3, 3), 0, 1))
        glow(img, PINK * .7 + PURPLE * .3, r * k * np.exp(-(d / 780) ** 2))

    # Lit windows, in rows on the walls that have them.
    def windows(p):
        def win(x, y, w=7, h=20):
            pts = [(x - w / 2, y + h), (x - w / 2, y), (x, y - w * .9), (x + w / 2, y), (x + w / 2, y + h)]
            p(pts); lights.append((x, y + h / 2))
        for cx, y0, rows, cols, dx in ((2985, 640, 4, 1, 0), (2985, 800, 2, 3, 38), (2985, 945, 4, 5, 46),
                                       (2755, 1020, 2, 5, 38), (2700, 925, 2, 1, 0), (2612, 1045, 2, 1, 0),
                                       (3095, 805, 3, 1, 0), (3178, 1015, 4, 1, 0), (2885, 835, 2, 1, 0),
                                       (2548, 1120, 2, 1, 0), (2870, 1180, 1, 11, 52)):
            for r in range(rows):
                for c in range(cols):
                    if rng.random() < .68:
                        win(cx + (c - (cols - 1) / 2) * dx, y0 + r * 54)
    w = mask(windows)
    over(img, ORANGE * .6 + YELLOW * .4, w * .95)
    glow(img, ORANGE, np.clip(blur(w, 9) * 1.5, 0, .5))
    glow(img, ORANGE, np.clip(blur(w, 34) * 1.2, 0, .3))

    # Foreground: pine slope, lower on the quiet left.
    trng = np.random.default_rng(31)
    ground = ridge(trng, 2090, 26) + np.interp(xs, [0, 500, 1700, 2700, 3840], [-120, -40, 20, 10, -150])

    def pines(p):
        p([(0, H)] + [(int(x), ground[int(x)]) for x in range(0, W, 8)] + [(W, H)])
        x = -20.0
        while x < W + 20:
            g = ground[int(np.clip(x, 0, W - 1))] + 24
            edge = abs(x / W - .45) * 2
            h = trng.uniform(45, 100) * (1 + 1.5 * edge ** 2)
            n, bw = 9, h * .2
            left, right = [], []
            for i in range(n):
                t = (i + 1) / n
                yy = g - h + h * t * .95
                left += [(x - bw * t * trng.uniform(.8, 1.15), yy), (x - bw * t * .45, yy - h * .025)]
                right += [(x + bw * t * trng.uniform(.8, 1.15), yy), (x + bw * t * .45, yy - h * .025)]
            p([(x, g - h)] + right + left[::-1])
            x += trng.uniform(16, 62)
    over(img, rgb("#0b0a14"), mask(pines))

    def bats(p):
        half = [(0, -.10), (.05, -.20), (.09, -.08), (.28, -.26), (.55, -.42), (1, -.20),
                (.80, -.12), (.70, .10), (.50, -.02), (.36, .16), (.20, .04), (.07, .26), (0, .34)]
        for x, y, s, rot in ((2210, 520, 92, -.18), (2070, 660, 54, .12), (2330, 760, 60, .2),
                             (1905, 480, 38, -.1), (2440, 610, 40, -.25), (1790, 610, 26, .1),
                             (2150, 850, 30, -.05), (1660, 505, 20, 0)):
            pts = half + [(-a, b) for a, b in half[::-1]]
            c, q = math.cos(rot), math.sin(rot)
            p([(x + s * (a * c - b * q), y + s * (a * q + b * c)) for a, b in pts])
    over(img, rgb("#0d0b18"), mask(bats))
    return img


def portal():
    """Nested stone rings opening onto light, over still water."""
    rng = np.random.default_rng(7)
    horizon = 1560
    img = ramp(Y / H, (0, INK), (.72, rgb("#1b182e")), (1, INK))
    cx, cy, R = 2680, 1010, 700
    glow(img, PURPLE, .20 * np.exp(-np.hypot(X - cx, (Y - cy) * 1.1) / 620))
    glow(img, rgb("#d9d2ff"), stars(img, rng, 420, 1300) * .7 * step(R, R + 700, np.hypot(X - cx, Y - cy)))

    n = 9
    for i in range(n):
        t = i / (n - 1)
        r = R * (1 - t) ** 1.12 * .80 + R * .20
        x0, y0 = cx + 150 * t, cy + 70 * t
        dx, dy = X - x0, Y - y0
        d = np.hypot(dx, dy)
        inside = np.clip(r - d + .5, 0, 1)
        # soft shadow the ring in front throws into the tunnel
        over(img, INK, inside)
        a = (dx * .62 + dy * .78) / r
        stone = ramp((a + 1) / 2, (0, rgb("#1a172b") * (1 + t * .3)), (.55, rgb("#2b2647") * (1 + t * .55)),
                     (1, (PURPLE * .42 + PINK * .10) * (.55 + t * .75)))
        occl = 1 - .72 * np.exp(-np.maximum(r - d, 0) / (26 + 34 * (1 - t)))
        over(img, stone * occl[..., None], inside)
        edge = np.exp(-((d - r) / 2.2) ** 2)
        lip = np.clip(.18 + .82 * step(-.3, 1, a), 0, 1)
        mix = step(-.8, .8, dx / r)[..., None]
        glow(img, PURPLE * (1 - mix) + PINK * mix, edge * lip * (.85 + .15 * t))
        glow(img, PURPLE * (1 - mix) + PINK * mix, np.exp(-np.abs(d - r) / 26) * lip * .24)
    # light at the end
    r, x0, y0 = R * .20, cx + 150, cy + 70
    d = np.hypot(X - x0, Y - y0)
    core = ramp((Y - y0) / r * .5 + .5, (0, rgb("#e9d9ff")), (.5, rgb("#ffc0e4")), (1, PINK))
    over(img, core, np.clip(r * .80 - d + .5, 0, 1))
    glow(img, PINK, .60 * np.exp(-np.maximum(d - r * .8, 0) / 70))
    glow(img, PURPLE, .30 * np.exp(-np.maximum(d - r * .8, 0) / 260))

    # Water: mirror the picture, with ripples widening toward the viewer.
    dep = np.maximum(Y - horizon, 0)
    wob = noise(rng, 900, 26, 4) - .5
    sx = np.clip(X + wob * dep * .55, 0, W - 1).astype(int)
    sy = np.clip(horizon - dep * 1.15 + wob * dep * .75, 0, H - 1).astype(int)
    refl = img[sy, sx]
    refl = refl * (.62 * np.exp(-dep / 420))[..., None] + INK * (1 - np.exp(-dep / 420))[..., None]
    over(img, refl, (Y >= horizon).astype(np.float32))
    glow(img, PURPLE, .55 * np.exp(-((Y - horizon) / 1.6) ** 2) * np.exp(-((X - cx) / 1100) ** 2))
    glow(img, PURPLE, .12 * np.exp(-np.abs(Y - horizon) / 40) * np.exp(-((X - cx) / 1000) ** 2))
    return img


def phases():
    """An astrolabe of moon phases."""
    img = ramp(np.hypot((X - 2600) / 2600, (Y - 1080) / 1700), (0, rgb("#1e1b33")), (1, INK))
    cx, cy = 2600, 1080
    d, th = np.hypot(X - cx, Y - cy), np.arctan2(Y - cy, X - cx)
    line = rgb("#8f86c4")
    for r, w, a in ((250, 2, .55), (372, 1.5, .30), (520, 1.5, .22), (668, 1.5, .30), (690, 1.5, .5),
                    (800, 2, .55), (1010, 1.5, .16), (1290, 1.5, .11), (1640, 1.5, .08), (2060, 1.5, .06)):
        over(img, line, arc_ring(d, r, w) * a)
    # graduated scale between 690 and 800
    for n, r0, r1, w, a in ((240, 700, 716, 1.6, .38), (48, 700, 734, 2, .6), (8, 700, 790, 2.6, .85)):
        off = np.abs((th * n / (2 * math.pi) + .5) % 1 - .5) * 2 * math.pi / n * d
        over(img, line, np.clip(w / 2 - off + .5, 0, 1) * np.clip(d - r0, 0, 1) * np.clip(r1 - d, 0, 1) * a)
    # one bright arc on the outer band
    sweep = (th + math.pi * .75) % (2 * math.pi) / (math.pi * .9)
    a = np.where(sweep < 1, sweep, 0).astype(np.float32)
    col = ramp(sweep, (0, PURPLE), (1, PINK))
    over(img, col, arc_ring(d, 800, 7) * a)
    glow(img, col, np.exp(-np.abs(d - 800) / 26) * a * .30)

    def moon(x, y, r, phase, tint, lit=1.0):
        """phase 0 new, .5 full; lit limb on the right while waxing."""
        dx, dy = (X - x) / r, (Y - y) / r
        q = np.hypot(dx, dy)
        disc = np.clip((1 - q) * r + .5, 0, 1)
        over(img, rgb("#1a1730"), disc)
        z = np.sqrt(np.clip(1 - q * q, 0, 1))
        ang = phase * 2 * math.pi
        light = dx * math.sin(ang) - z * math.cos(ang)
        shade = np.clip(light * r / 5, 0, 1) * (.55 + .45 * np.clip(light, 0, 1))
        over(img, np.clip(tint, 0, 1), disc * shade * lit)
        over(img, line, arc_ring(q * r, r, 2) * .55)

    for i in range(8):
        ang = -math.pi / 2 + i * math.pi / 4
        t = .5 - .5 * math.cos(2 * math.pi * i / 8)
        moon(cx + 520 * math.cos(ang), cy + 520 * math.sin(ang), 74, i / 8, PURPLE * (1 - t) + PINK * t)
    glow(img, PURPLE, .30 * np.exp(-np.maximum(d - 190, 0) / 150))
    moon(cx, cy, 190, .36, ramp((Y - cy) / 380 + .5, (0, rgb("#d6acff")), (1, PINK)))
    # small bodies out on the wide orbits, in the remaining accents
    for r, ang, s, c in ((1010, 2.62, 13, CYAN), (1290, 3.42, 10, GREEN), (1290, -.52, 9, YELLOW),
                         (1640, 2.86, 9, ORANGE), (1010, .62, 9, RED)):
        q = np.hypot(X - cx - r * math.cos(ang), Y - cy - r * math.sin(ang))
        glow(img, c, .28 * np.exp(-q / 26))
        over(img, c, np.clip(s - q + .5, 0, 1))
        over(img, c, arc_ring(q, s + 14, 1.8) * .5)
    return img


def cape():
    """Folds of heavy cloth, lit along their edges."""
    img = ramp((X * .75 + Y * .35) / W, (0, INK), (.5, FIELD), (1, rgb("#1d1930")))
    n = 9
    for i in range(n):
        t = i / (n - 1)
        # each fold's edge as x(y); nearer folds sit further right and lower
        v = Y / H
        ex = (1500 + 2150 * t ** .92
              + (520 - 250 * t) * np.sin(v * 2.5 + .55 * t * 3 + 2.6)
              + 120 * np.sin(v * 5.2 + i * .9) * (1 - .4 * t) - 520 * (v - .5))
        slope = np.gradient(ex, axis=0)
        q = (X - ex) / np.sqrt(1 + slope ** 2)   # distance from the edge
        body = np.clip(q + .5, 0, 1)
        shadow = np.exp(np.minimum(q, 0) / (60 + 50 * t)) * (q < 0)
        over(img, INK * .7, shadow * .62)
        w = 190 + 190 * (1 - t)
        hue = np.clip(v * 1.15 - .1 + .16 * math.sin(i * 1.7), 0, 1)
        edge = ramp(hue, (0, rgb("#7450b8")), (.55, rgb("#a05cc0")), (1, rgb("#d25fa6")))
        cloth = ramp(q / (w * 2.4), (0, rgb("#40356c")), (.4, rgb("#231e3c")), (1, rgb("#12101e")))
        sheen = np.exp(-np.maximum(q, 0) / w)[..., None]
        calm = (.30 + .70 * np.exp(-((v - .52) / .30) ** 2))[..., None]
        over(img, cloth + (edge - cloth) * sheen * .62 * calm, body)
        lip = PURPLE + (PINK - PURPLE) * hue[..., None]
        glow(img, lip, np.exp(-((q - 2) / 2.2) ** 2) * .75 * calm[..., 0])
    return img


PICTURES = {"0-moonrise": moonrise, "1-portal": portal, "2-phases": phases, "3-cape": cape}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*", metavar="name", help=", ".join(PICTURES))
    ap.add_argument("--out", type=Path, default=ROOT / "backgrounds")
    args = ap.parse_args()
    if unknown := set(args.names) - set(PICTURES):
        ap.error(f"unknown: {', '.join(sorted(unknown))}")
    args.out.mkdir(parents=True, exist_ok=True)
    for name in args.names or PICTURES:
        img = PICTURES[name]()
        # About one level of grain breaks up banding in the dark gradients.
        img += np.random.default_rng(0).triangular(-1.4, 0, 1.4, (H, W, 1)).astype(np.float32) / 255
        out = args.out / f"{name}.webp"
        Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8)).save(
            out, "WEBP", quality=90, method=6)
        print(f"{out}  {out.stat().st_size / 1024:.0f}KB")


if __name__ == "__main__":
    main()

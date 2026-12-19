"""Pixel canvas, palette, dithering, text and beat clock. Every pixel is a palette index.
PIX_SIZE=WxH overrides the 320x180 canvas (covers use it)."""
import json, math, os
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = (int(v) for v in os.environ.get('PIX_SIZE', '320x180').split('x'))
FPS = 24
HERE = Path(__file__).parent
PROJECT = json.loads((HERE / 'project.json').read_text()) if (HERE / 'project.json').exists() else {}

# The palette is the song's colour script: change the hex values per song, keep the names
# (actors.py and the overlay refer to them).
PAL_HEX = dict(
    ink='0b0e1a', night='141a2e', deep='1e2a45', dusk='2a3d5e', steel='3b5578', slate='52719a',
    sky='6f93b8', ice='93b6d4', frost='b9d6ea', pale='dcecf6', snow='f4fbff',
    teal0='1f5e5a', teal='2f8f7a', mint='58c49a', mint2='a6ecc0',
    plum0='3a2a55', plum='6a3f7a', rose='b0609a',
    blood='3a1414', wine='6b1f24', red='a8302e', ember='d9552f', orange='f08a3c', gold='f7c065', cream0='fff0b8',
    skin='f2c9a6', skin2='d89a78', skin3='9c6650',
    hair='2a1f24', hair2='4a3530',
    pine='27452c', leaf='3f7a3a', grass='76b04a', lime='b8dc6a',
    bark='5a3c2a', wood='8a5a3a', tan='c08a55',
    grey0='4a4e5a', grey='7c8290', grey2='b3b8c2',
    blue='7ec4ec', blue2='bfe6f7', pink='f29ab0', pink2='ffd2dc',
    coat='efe4d2', coat2='cdbca6', mustard='d6a03e', mustard2='a0702c',
)
NAMES = list(PAL_HEX)
PAL = np.array([[int(h[i:i + 2], 16) for i in (0, 2, 4)] for h in PAL_HEX.values()], np.uint8)
N = len(PAL)


class _K:
    pass


K = _K()
for i, n in enumerate(NAMES):
    setattr(K, n, i)


def _nearest(rgb, exclude=None):
    d = ((PAL.astype(float) - rgb) ** 2 * [0.3, 0.59, 0.11]).sum(1)
    if exclude is not None:
        d[exclude] = 1e9
    return int(np.argmin(d))


def _map(fn, avoid_self=False):
    return np.array([_nearest(np.clip(fn(PAL[i].astype(float)), 0, 255), i if avoid_self else None) for i in range(N)], np.uint8)


DARK = _map(lambda c: c * 0.62 + np.array([2, 4, 14]), True)
DARK[K.ink] = K.ink
LIGHT = _map(lambda c: c * 1.2 + 34, True)
LIGHT[K.snow] = K.snow
FROST = _map(lambda c: np.array([0.78, 0.9, 1.0]) * (c.mean() * 0.75 + c * 0.25) + np.array([10, 26, 48]))
WARM = _map(lambda c: c * np.array([1.12, 0.95, 0.72]) + np.array([30, 12, 0]))
NIGHT = _map(lambda c: c * np.array([0.42, 0.48, 0.66]) + np.array([4, 8, 22]))
WHITE = np.full(N, K.snow, np.uint8)
GREY = _map(lambda c: np.full(3, c.mean()) * 0.9 + 12)

_b = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], float)
BAYER4 = (_b + 0.5) / 16
BAYER = np.tile(BAYER4, (H // 4 + 1, W // 4 + 1))[:H, :W]
YY, XX = np.mgrid[0:H, 0:W]


def canvas(col=0):
    return np.full((H, W), col, np.uint8)


def clipbox(x, y, w, h):
    x0, y0 = max(0, int(x)), max(0, int(y))
    x1, y1 = min(W, int(x) + int(w)), min(H, int(y) + int(h))
    return x0, y0, x1, y1


def rect(img, x, y, w, h, col):
    x0, y0, x1, y1 = clipbox(x, y, w, h)
    if x1 > x0 and y1 > y0:
        img[y0:y1, x0:x1] = col


def px(img, x, y, col):
    x, y = int(x), int(y)
    if 0 <= x < W and 0 <= y < H:
        img[y, x] = col


def pts(img, xs, ys, col):
    xs = np.asarray(xs).astype(int); ys = np.asarray(ys).astype(int)
    ok = (xs >= 0) & (xs < W) & (ys >= 0) & (ys < H)
    if np.ndim(col):
        img[ys[ok], xs[ok]] = np.asarray(col)[ok]
    else:
        img[ys[ok], xs[ok]] = col


def mask_box(img, x0, y0, m, col):
    """Paint boolean mask m with top-left at (x0, y0)."""
    x0, y0 = int(x0), int(y0)
    h, w = m.shape
    sx0, sy0 = max(0, -x0), max(0, -y0)
    sx1, sy1 = min(w, W - x0), min(h, H - y0)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    sub = img[y0 + sy0:y0 + sy1, x0 + sx0:x0 + sx1]
    mm = m[sy0:sy1, sx0:sx1]
    if np.ndim(col) == 2:
        sub[mm] = col[sy0:sy1, sx0:sx1][mm]
    else:
        sub[mm] = col


def disc(img, cx, cy, r, col):
    if r <= 0:
        return
    R = int(math.ceil(r)) + 1
    yy, xx = np.mgrid[-R:R + 1, -R:R + 1]
    m = xx ** 2 + yy ** 2 <= r * r + r * 0.6
    mask_box(img, int(cx) - R, int(cy) - R, m, col)


def ellipse(img, cx, cy, rx, ry, col):
    Rx, Ry = int(rx) + 1, int(ry) + 1
    yy, xx = np.mgrid[-Ry:Ry + 1, -Rx:Rx + 1]
    m = (xx / max(rx, .5)) ** 2 + (yy / max(ry, .5)) ** 2 <= 1 + 0.6 / max(rx, ry, 1)
    mask_box(img, int(cx) - Rx, int(cy) - Ry, m, col)


def ring(img, cx, cy, r, col, t=1):
    R = int(r) + 2
    yy, xx = np.mgrid[-R:R + 1, -R:R + 1]
    d = np.sqrt(xx ** 2 + yy ** 2)
    mask_box(img, int(cx) - R, int(cy) - R, (d <= r + 0.5) & (d > r + 0.5 - t), col)


def line(img, x0, y0, x1, y1, col, w=1):
    x0, y0, x1, y1 = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err = dx + dy
    while True:
        if w == 1:
            px(img, x0, y0, col)
        else:
            rect(img, x0 - (w - 1) // 2, y0 - (w - 1) // 2, w, w, col)
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy; x0 += sx
        if e2 <= dx:
            err += dx; y0 += sy


def poly(img, P, col):
    P = np.asarray(P, float)
    x0, y0 = int(max(0, np.floor(P[:, 0].min()))), int(max(0, np.floor(P[:, 1].min())))
    x1, y1 = int(min(W, np.ceil(P[:, 0].max()) + 1)), int(min(H, np.ceil(P[:, 1].max()) + 1))
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1] + 0.5
    inside = np.zeros(xx.shape, bool)
    j = len(P) - 1
    for i in range(len(P)):
        xi, yi = P[i]; xj, yj = P[j]
        c = ((yi > yy) != (yj > yy)) & (xx < (xj - xi) * (yy - yi) / (yj - yi + 1e-9) + xi)
        inside ^= c
        j = i
    img[y0:y1, x0:x1][inside] = col


def apply(img, MAP, amount=1.0, mask=None):
    """Remap colours through MAP with ordered-dither coverage `amount` (scalar or HxW)."""
    m = BAYER < amount if np.ndim(amount) else (BAYER < amount)
    if mask is not None:
        m = m & mask
    img[m] = MAP[img[m]]


def dither_fill(img, level, col, mask=None):
    m = BAYER < level
    if mask is not None:
        m &= mask
    img[m] = col


def vgrad(img, y0, y1, cols, x0=0, x1=W):
    """Vertical dithered gradient through a list of palette indices."""
    y0, y1 = int(y0), int(y1)
    if y1 <= y0:
        return
    ys = np.arange(max(0, y0), min(H, y1))
    if len(ys) == 0:
        return
    f = (ys - y0) / max(1, (y1 - y0 - 1)) * (len(cols) - 1)
    i = np.clip(np.floor(f).astype(int), 0, len(cols) - 2)
    fr = f - i
    ca = np.array(cols)[i][:, None]; cb = np.array(cols)[i + 1][:, None]
    sub = BAYER[ys, x0:x1] < fr[:, None]
    img[ys[0]:ys[-1] + 1, x0:x1] = np.where(sub, cb, ca)


def glow(img, cx, cy, r, MAP=LIGHT, strength=1.0, mask=None):
    d = np.sqrt((XX - cx) ** 2 + (YY - cy) ** 2) / max(r, 1)
    apply(img, MAP, np.clip((1 - d) * strength, 0, 1), mask)


def shift(img, dx, dy, fill=None):
    out = np.roll(img, (int(dy), int(dx)), (0, 1))
    if fill is not None:
        if dy > 0: out[:dy] = fill
        if dy < 0: out[dy:] = fill
        if dx > 0: out[:, :dx] = fill
        if dx < 0: out[:, dx:] = fill
    return out


# ---------- sprites from ASCII ----------
@lru_cache(None)
def _parse(art):
    rows = [r for r in art.strip('\n').split('\n')]
    w = max(len(r) for r in rows)
    return np.array([list(r.ljust(w, '.')) for r in rows])


def sprite(img, art, x, y, cmap, flip=False, anchor='tl'):
    a = _parse(art)
    if flip:
        a = a[:, ::-1]
    h, w = a.shape
    if anchor == 'bc':
        x, y = x - w // 2, y - h
    elif anchor == 'c':
        x, y = x - w // 2, y - h // 2
    for ch, col in cmap.items():
        m = a == ch
        if m.any():
            mask_box(img, x, y, m, col)
    return w, h


@lru_cache(None)
def heart_mask(size):
    s = size
    yy, xx = np.mgrid[0:s, 0:s]
    X = (xx - (s - 1) / 2) / max((s - 1) / 2, 1) * 1.18
    Y = 1.26 - yy / max(s - 1, 1) * 2.3
    return (X ** 2 + Y ** 2 - 1) ** 3 - X ** 2 * Y ** 3 <= 0


def heart(img, cx, cy, size, col, outline=None, shine=None):
    m = heart_mask(int(size))
    x0, y0 = int(cx) - m.shape[1] // 2, int(cy) - m.shape[0] // 2
    if outline is not None:
        o = np.zeros((m.shape[0] + 2, m.shape[1] + 2), bool)
        for dy in (0, 1, 2):
            for dx in (0, 1, 2):
                o[dy:dy + m.shape[0], dx:dx + m.shape[1]] |= m
        mask_box(img, x0 - 1, y0 - 1, o, outline)
    mask_box(img, x0, y0, m, col)
    if shine is not None and size >= 7:
        s = int(size)
        rect(img, x0 + s // 4, y0 + s // 4, max(1, s // 7), max(1, s // 7), shine)
    return x0, y0


# ---------- text ----------
FONT12 = str(HERE / 'fonts/fusion-pixel-12px-proportional-zh_hans.ttf')
FONT8 = str(HERE / 'fonts/fusion-pixel-8px-proportional-zh_hans.ttf')


@lru_cache(None)
def text_mask(s, size=12, spacing=0):
    font = ImageFont.truetype(FONT12 if size >= 12 else FONT8, size)
    w = int(sum(font.getlength(c) for c in s) + spacing * len(s) + 4)
    im = Image.new('L', (w, size * 2), 0)
    d = ImageDraw.Draw(im)
    d.fontmode = '1'
    x = 0
    for c in s:
        d.text((x, size // 2), c, font=font, fill=255)
        x += font.getlength(c) + spacing
    a = np.array(im) > 127
    ys, xs = np.nonzero(a)
    if len(xs) == 0:
        return np.zeros((1, 1), bool)
    return a[ys.min():ys.max() + 1, :xs.max() + 1]


def text(img, s, x, y, col, size=12, scale=1, align='c', shadow=None, outline=None, spacing=0, reveal=None):
    m = text_mask(s, size, spacing)
    if scale > 1:
        m = m.repeat(scale, 0).repeat(scale, 1)
    if reveal is not None:
        m = m.copy(); m[:, int(m.shape[1] * reveal):] = False
    h, w = m.shape
    x0 = int(x - w // 2) if align == 'c' else (int(x - w) if align == 'r' else int(x))
    y0 = int(y - h // 2)
    if outline is not None:
        o = np.zeros((h + 2, w + 2), bool)
        for dy in (0, 1, 2):
            for dx in (0, 1, 2):
                o[dy:dy + h, dx:dx + w] |= m
        mask_box(img, x0 - 1, y0 - 1, o, outline)
    if shadow is not None:
        mask_box(img, x0 + 1, y0 + 1, m, shadow)
    mask_box(img, x0, y0, m, col)
    return w, h


# ---------- beat clock (audio.json / audio_env.npz come from analyze.py) ----------
if (HERE / 'audio.json').exists():
    AUDIO = json.load(open(HERE / 'audio.json'))
    _ENV = np.load(HERE / 'audio_env.npz')
    ENV = {k: _ENV[k] for k in _ENV.files}
else:
    AUDIO = dict(beats=list(np.arange(0.5, 600, 0.5)), downbeats=list(np.arange(0.5, 600, 2.0)), duration=600.0)
    ENV = {k: np.zeros(600 * FPS, np.float32) for k in ('rms', 'low', 'high', 'onset', 'loud')}
BEATS = np.array(AUDIO['beats'])
SPB = float(np.diff(BEATS).mean())
DOWN = np.array(AUDIO['downbeats'])
BAR0 = DOWN[0] - 4 * SPB  # bar 0 is one bar before the first tracked downbeat
DUR = AUDIO['duration']


def bar(n):
    """Start time of bar n (fractional bars allowed)."""
    n = float(n)
    k = int(math.floor(n))
    i = k - 1
    if 0 <= i < len(DOWN) - 1:
        return DOWN[i] + (n - k) * (DOWN[i + 1] - DOWN[i])
    return BAR0 + n * 4 * SPB


def beat_info(t):
    i = np.searchsorted(BEATS, t, 'right') - 1
    if i < 0:
        return -1, (t - (BEATS[0] - SPB)) / SPB
    if i >= len(BEATS) - 1:
        return i, (t - BEATS[-1]) / SPB
    return int(i), (t - BEATS[i]) / (BEATS[i + 1] - BEATS[i])


def pulse(t, k=6.0):
    """1 on each beat, decaying exponentially."""
    _, ph = beat_info(t)
    return math.exp(-k * max(ph, 0))


def env(name, t):
    i = int(min(max(t * FPS, 0), len(ENV[name]) - 1))
    return float(ENV[name][i])


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def ease_in(x):
    x = min(max(x, 0.0), 1.0)
    return x ** 3


def lerp(a, b, x):
    return a + (b - a) * x


def step(t, fps=12):
    """Quantise animation time to pixel-animation frame rate."""
    return math.floor(t * fps) / fps


def rng(seed):
    return np.random.default_rng(seed)


@lru_cache(None)
def _flakes(seed, n):
    r = rng(seed)
    return (r.random(n) * (W + 40) - 20, r.random(n) * (H + 20), 0.6 + r.random(n), r.random(n) * 6.28, r.random(n))


def snow(img, t, n=120, seed=1, speed=14, wind=0.0, cols=(K.snow, K.frost), big=0.25, sway=4, area=None):
    x0, y0, sp, ph, sz = _flakes(seed, n)
    y = (y0 + t * speed * sp) % (H + 20) - 10
    x = (x0 + t * wind * sp + sway * np.sin(t * 1.3 * sp + ph)) % (W + 40) - 20
    xi, yi = np.round(x).astype(int), np.round(y).astype(int)
    if area is not None:
        ok = area[np.clip(yi, 0, H - 1), np.clip(xi, 0, W - 1)]
        xi, yi, sz = xi[ok], yi[ok], sz[ok]
    near = sz < big
    col = np.where(sz < 0.5, cols[0], cols[1])
    pts(img, xi, yi, col)
    for dx, dy in ((1, 0), (0, 1), (1, 1)):
        pts(img, xi[near] + dx, yi[near] + dy, cols[0])


def streak_snow(img, t, n=90, seed=3, speed=260, cols=(K.snow, K.frost), length=6, dy=0.25):
    x0, y0, sp, ph, sz = _flakes(seed, n)
    x = (x0 - t * speed * sp) % (W + 40) - 20
    y = (y0 + t * speed * dy * sp) % (H + 20) - 10
    for k in range(length):
        pts(img, np.round(x + k).astype(int), np.round(y - k * dy).astype(int), np.where(sz < .5, cols[0], cols[1]))


@lru_cache(None)
def starfield(seed, n):
    r = rng(seed)
    return r.integers(0, W, n), r.integers(0, H, n), r.random(n) * 6.28, r.random(n)


def stars(img, t, n=70, seed=7, ymax=H, cols=(K.pale, K.sky, K.slate), mask=None):
    x, y, ph, b = starfield(seed, n)
    ok = y < ymax
    tw = np.sin(t * 2.2 + ph * 3) > -0.3
    col = np.where(b < 0.15, cols[0], np.where(tw, cols[1], cols[2]))
    if mask is not None:
        ok &= mask[y, x]
    pts(img, x[ok], y[ok], col[ok])


def to_rgb(img):
    return PAL[img]

"""Shared scene helpers: shot clock, layers, fading text, landscape pieces, lyric cues."""
from engine import *
from actors import *


class S:
    """Shot clock handed to every scene: t (song time), lt (time into shot), T (shot length),
    k (0..1 progress), b (beats into shot), bi/ph (beat index / phase), p (beat pulse)."""
    def __init__(s, t, t0, t1, lt=None):
        s.t = t
        s.lt = (t - t0) if lt is None else lt
        s.T = t1 - t0
        s.k = min(max(s.lt / s.T, 0), 1)
        s.b = s.lt / SPB
        s.bi = int(math.floor(s.b))
        s.ph = s.b - s.bi
        s.p = math.exp(-6 * s.ph)


def layer():
    return np.full((H, W), T_, np.uint8)


def paste(img, L, dx=0, dy=0, MAP=None, amount=1.0):
    src = shift(L, int(dx), int(dy), fill=T_) if (dx or dy) else L
    m = src != T_
    if MAP is not None and np.max(amount) > 0:
        src = src.copy()
        mm = m & (BAYER < amount)
        src[mm] = MAP[src[mm]]
    img[m] = src[m]


def fade_text(img, s, x, y, col, alpha, **kw):
    if alpha <= 0:
        return
    L = layer()
    text(L, s, x, y, col, **kw)
    m = (L != T_) & (BAYER < alpha)
    img[m] = L[m]


def cue(t, phrase, k, default):
    """Song time of the k-th sung char of `phrase` in the current lyric line (default if absent).
    Use it to land story beats exactly on the word that names them."""
    from lyrics import phrase_times
    ts = phrase_times(t, phrase)
    return ts[k] if ts else default


def hill_y(x, cx, top, rx, ry):
    d = min(1.0, abs(x - cx) / rx)
    return int(round(top + ry - ry * math.sqrt(1 - d * d)))


def hill(img, cx, top, rx, ry, col, rim=None, rim2=None):
    ellipse(img, cx, top + ry, rx, ry, col)
    if rim is not None:
        xs = np.arange(max(0, int(cx - rx + 1)), min(W, int(cx + rx)))
        ys = np.round(top + ry - ry * np.sqrt(np.clip(1 - ((xs - cx) / rx) ** 2, 0, 1))).astype(int)
        pts(img, xs, ys, rim)
        if rim2 is not None:
            pts(img, xs, ys + 1, rim2)


def cloud(img, x, y, s=1.0, col=K.snow, col2=K.blue2):
    for dx, dy, r in ((0, 1, 5), (7, -3, 7), (15, -1, 6), (22, 2, 4)):
        disc(img, x + dx * s, y + dy * s, r * s, col)
    rect(img, x - 4 * s, y + 3 * s, 30 * s, 3 * s, col2)


@lru_cache(None)
def _ridge(seed, n):
    r = rng(seed)
    return r.random(n), r.random(n)


def mountains(img, seed, base, height, col, cap=None, ox=0, n=10, capcol=K.snow):
    a, b = _ridge(seed, n)
    span = W + 160
    P = [(-80 + ox, base)]
    peaks = []
    for i in range(n):
        x = -80 + ox + (i + 0.5) * span / n + (a[i] - 0.5) * 20
        y = base - height * (0.45 + 0.55 * b[i])
        P.append((x, y)); peaks.append((x, y))
        if i < n - 1:
            P.append((x + span / n / 2, base - height * 0.3 * (0.5 + a[i])))
    P.append((W + 80 + ox, base))
    poly(img, P, col)
    if cap is not None:
        for (x, y) in peaks:
            ch = cap * height
            poly(img, [(x - ch * 0.9, y + ch), (x, y), (x + ch * 0.9, y + ch), (x + ch * 0.3, y + ch * 0.7), (x - ch * 0.2, y + ch * 0.85)], capcol)


def snow_ground(img, y, cols=(K.pale, K.snow, K.snow)):
    vgrad(img, y, H, list(cols))
    rect(img, 0, y, W, 1, K.frost)


def night_sky(img, t, hz=150, aur=0.0, star_n=80, cols=(K.ink, K.night, K.deep, K.dusk), y0=34):
    vgrad(img, 0, hz, list(cols))
    stars(img, t, star_n, ymax=hz - 8)
    if aur > 0:
        aurora(img, t, y0=y0, amp=9, strength=aur)


def flash(img, a):
    if a > 0:
        apply(img, LIGHT, min(1, a))
        if a > 0.6:
            apply(img, WHITE, (a - 0.6) * 2.5)


def water_surface(t, base, amp=1.5):
    xs = np.arange(W)
    return np.round(base + amp * np.sin(xs * 0.11 + t * 2.6) + 0.8 * np.sin(xs * 0.043 - t * 1.7)).astype(int)


def ripple(img, x, y, age, rmax=14, col=K.ice):
    if not 0 <= age < 1:
        return
    rad = 2 + age * rmax
    rr = ((XX - x) / rad) ** 2 + ((YY - y) / max(rad * 0.28, 1)) ** 2
    m = (np.abs(rr - 1) < 0.22) & (BAYER < 1 - age)
    img[m] = col


TINY_HOUSE = """
...rr....
..rrrr.c.
.rrrrrrc.
rrrrrrrrr
.wwwwwww.
.wgwwwdw.
.wwwwwdw."""


def tiny_house(img, x, y, light=True):
    sprite(img, TINY_HOUSE, x, y, {'r': K.wine, 'w': K.wood, 'g': K.gold if light else K.deep, 'd': K.bark, 'c': K.grey0}, anchor='bc')
    rect(img, x - 4, y - 8, 7, 1, K.snow)
    if light:
        glow(img, x - 2, y - 2, 10, WARM, 0.5)

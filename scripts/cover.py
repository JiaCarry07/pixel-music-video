"""Covers in the MV's palette and pixel density.
python3 cover.py 3x4 | 4x3  ->  ../<title>_封面_<fmt>.png (1440x1920 or 1920x1440) + _cover_preview_<fmt>.png

Generic parts: LAYOUTS (canvas per aspect, upscaled 8x by nearest neighbour), title() (big
3x pixel title with outline, shadow and a two-tone fill), credit(), draw() order, export.
Song-specific part: the composition functions between sky() and lovers() below paint the
"冰河时代" cover (aurora sky, frozen lake, two lovers across a crack, a heart frozen in the ice
sheet). For a new song, replace them with that song's single strongest image and keep the
three-band reading order: title / story / focal object + artist."""
import os, sys

LAYOUTS = {
    '3x4': dict(size=(180, 240), title_y=20, hz=124, edge=158, bot=206, heart=29, credit_y=226, icicle=10, gap=30,
                shore=()),
    '4x3': dict(size=(240, 180), title_y=12, hz=88, edge=115, bot=153, heart=27, credit_y=170, icicle=8, gap=36,
                shore=((12, 11), (21, 8), (30, 13), (212, 12), (222, 9), (231, 14), (199, 'house'))),
}
FMT = sys.argv[1] if len(sys.argv) > 1 else '3x4'
LY = LAYOUTS[FMT]
os.environ['PIX_SIZE'] = '%dx%d' % LY['size']

from scenekit import *
from PIL import Image

SCALE = 8
OUT = HERE.parent / f"{PROJECT.get('title', 'cover')}_封面_{FMT}.png"
T = 3.0
HZ = LY['hz']        # horizon
EDGE = LY['edge']    # front edge of the ice sheet
BOT = LY['bot']      # underside of the ice sheet
SLAB = BOT - EDGE
CX = W // 2          # crack / heart axis
HEART = (CX, EDGE + int(round(SLAB * 0.54)), LY['heart'])
HK = LY['heart'] / 29   # heart detail scale, 1.0 on the 3:4 cover


def sky(img):
    vgrad(img, 0, HZ, [K.ink, K.ink, K.night, K.night, K.deep, K.dusk, K.steel])
    stars(img, T, 90, seed=21, ymax=HZ - 30)
    aurora(img, T, y0=HZ - 20, amp=7, strength=0.9, seed=1.3)
    mountains(img, 4, HZ, 22, K.dusk, cap=0.35, capcol=K.ice, n=round(6 * W / 180))
    mountains(img, 9, HZ + 1, 11, K.steel, cap=0.42, ox=18, capcol=K.frost, n=round(7 * W / 180))
    for x, h in LY['shore']:
        if h == 'house':
            tiny_house(img, x, HZ, light=True)
        else:
            pine(img, x, HZ, h, 0.8, col=K.deep)


def title(img):
    m = text_mask(PROJECT['title'], 12, 1)
    sc = 3 if m.shape[1] * 3 <= W - 24 else 2           # long titles drop to 2x
    m = m.repeat(sc, 0).repeat(sc, 1)
    h, w = m.shape
    x0, y0 = (W - w) // 2, LY['title_y']
    o = np.zeros((h + 4, w + 4), bool)
    for dy in range(5):
        for dx in range(5):
            if abs(dx - 2) + abs(dy - 2) <= 3:
                o[dy:dy + h, dx:dx + w] |= m
    mask_box(img, x0 - 2, y0, o, K.night)
    mask_box(img, x0 - 2, y0 - 2, o, K.ink)
    fill = np.full(m.shape, K.snow, np.uint8)
    rows = np.repeat(np.arange(h)[:, None] / h, w, 1)
    b4 = BAYER4[np.arange(h)[:, None] % 4, np.arange(w)[None, :] % 4]
    fill[rows > 0.52] = K.pale
    fill[(rows > 0.68) & (b4 < (rows - 0.68) * 4)] = K.blue2
    mask_box(img, x0, y0, m, fill)
    # icicles hanging from the lower edges of the strokes
    r = rng(77)
    below = m & ~np.vstack([m[1:], np.zeros((1, w), bool)])
    ys, xs = np.nonzero(below)
    keep = r.random(len(xs)) < 0.22
    for y, x in zip(ys[keep], xs[keep]):
        ln = int(r.integers(1, 5))
        for k in range(1, ln + 1):
            px(img, x0 + x, y0 + y + k, K.pale if k < ln else K.blue)
    hi = m & ~np.vstack([np.zeros((1, w), bool), m[:-1]])
    mask_box(img, x0, y0, hi & (rows < 0.5), K.snow)


def surface(img):
    vgrad(img, HZ, EDGE, [K.slate, K.sky, K.ice, K.frost, K.pale])
    r = rng(31)
    for i in range(round(46 * W * (EDGE - HZ) / (180 * 34))):
        y = HZ + 2 + int((r.random() ** 1.5) * (EDGE - HZ - 4))
        x = int(r.integers(-6, W))
        ln = 3 + int((y - HZ) * 0.35)
        rect(img, x, y, ln, 1, K.pale if (y - HZ) < 14 else K.snow)
    rect(img, 0, HZ, W, 1, K.ice)


def crack_x(y):
    return CX + int(round(1.6 * math.sin(y * 0.55) + 0.8 * math.sin(y * 1.7 + 1)))


def crack(img):
    y0 = HZ + 6
    for y in range(y0, EDGE + 1):
        f = (y - y0) / (EDGE - y0)
        c = crack_x(y)
        px(img, c, y, K.deep if f < 0.3 else K.night)
        if f > 0.55:
            px(img, c + 1, y, K.night)
            px(img, c - 1, y, K.snow)
            px(img, c + 2, y, K.sky)
    for (sy, d, n) in ((EDGE - 18, -1, 10), (EDGE - 11, 1, 13), (EDGE - 5, -1, 15)):
        x, y = crack_x(sy), sy
        for k in range(n):
            x += d
            if k % 4 == 3:
                y += 1
            px(img, x, y, K.slate if k < n * 0.6 else K.sky)


def lovers(img):
    feet = EDGE - 9
    for x, who, facing in ((CX - LY['gap'], 'she', 1), (CX + LY['gap'] + 1, 'he', -1)):
        L = layer()
        person(L, x, feet, who, facing, T, wind=0.8 if who == 'she' else 0, scarf_len=4)
        refl = np.full_like(L, T_)
        h = EDGE - feet
        refl[feet:EDGE] = L[feet - 1:feet - 1 - h:-1]
        apply(img, DARK, 0.5, mask=(refl != T_))
        ellipse(img, x, feet, 6, 1, K.ice)
        paste(img, L)
    breath(img, CX - LY['gap'] + 4, feet - 15, 1.2, 1)


def ice_sheet(img):
    r = rng(41)
    bottom = BOT + np.round(1.5 * np.sin(np.arange(W) * 0.31) + r.random(W) * 1.5).astype(int)
    for x in range(0, W, 1):
        if r.random() < 0.13:
            ln = int(r.integers(3, LY['icicle']))
            bottom[x] += ln
            if x + 1 < W:
                bottom[x + 1] = max(bottom[x + 1], BOT + ln // 2)
    face = (YY > EDGE) & (YY <= bottom[None, :])
    sheet = canvas()
    vgrad(sheet, EDGE, BOT + 10, [K.frost, K.ice, K.ice, K.sky, K.slate, K.steel])
    img[face] = sheet[face]
    for f in (0.19, 0.42, 0.69):
        y = EDGE + int(round(SLAB * f))
        ys = y + np.round(np.sin(np.arange(W) * 0.09 + y) * 1.4).astype(int)
        ok = r.random(W) < 0.7
        pts(img, np.arange(W)[ok], ys[ok], K.frost if f < 0.52 else K.ice)
    for k in range(round(9 * W / 180)):
        x = int(r.integers(0, W))
        if abs(x - CX) < 20:
            continue
        y0 = EDGE + 2 + int(r.integers(0, 6))
        ln = int(r.integers(5, 16))
        stripe = (XX == x) & (YY >= y0) & (YY < y0 + ln) & face
        apply(img, LIGHT, 0.4, stripe)
    tips = (YY > bottom[None, :] - 3) & face
    apply(img, LIGHT, 0.6, tips)
    rect(img, 0, EDGE, W, 1, K.snow)
    rect(img, 0, EDGE + 1, W, 1, K.pale)
    return face


def frozen_heart(img, face):
    hx, hy, hs = HEART
    k9, k10 = int(round(9 * HK)), int(round(10 * HK))
    glow(img, hx, hy, 40 * HK, WARM, 0.42, mask=face)
    glow(img, hx, hy, 22 * HK, WARM, 0.5, mask=face)
    L = layer()
    heart(L, hx, hy, hs, K.red, outline=K.wine, shine=K.pink2)
    hm = L != T_
    shade = hm & ((XX - hx) + (YY - hy) > 6 * HK) & (L == K.red)
    L[shade & (BAYER < 0.55)] = K.wine
    rim = hm & ((XX - hx) + (YY - hy) < -9 * HK) & (L == K.red)
    L[rim & (BAYER < 0.5)] = K.ember
    paste(img, L, MAP=FROST, amount=0.16)
    rect(img, hx - k9, hy - k9, 3, 2, K.pink2)
    px(img, hx - k10, hy - k9 + 2, K.pink2)
    # crack in the ice reaching down toward the heart
    P = crack_path(8, CX, EDGE + 1, CX - 1, hy - hs // 2 + 4, 7, 1.2)
    draw_path(img, P, K.snow)
    draw_path(img, [(x + 1, y) for x, y in P], K.ice)
    for (i, d) in ((2, -1), (4, 1)):
        x, y = P[i]
        line(img, x, y, x + 5 * d, y + 3, K.pale)
    for gx0, n in ((W - 24, 14), (W - 18, 8)):
        for k in range(int(round(n * SLAB / 48))):
            x, y = gx0 - k // 2, EDGE + 3 + k
            px(img, x, y, K.snow)
            px(img, x + 1, y, K.pale)
    for (dx, dy, rr) in ((-20, -14, 1), (22, -8, 1), (-30, 8, 0), (31, 14, 1), (14, -18, 0), (-14, 16, 0)):
        bx, by = hx + int(round(dx * HK)), hy + int(round(dy * HK))
        if rr:
            ring(img, bx, by, rr, K.pale)
        else:
            px(img, bx, by, K.snow)


def water(img):
    vgrad(img, BOT - 6, H, [K.deep, K.night, K.night, K.ink, K.ink])
    for k in range(W // 60):
        x0 = 30 + k * 60
        shaft = (np.abs((XX - x0) - (YY - BOT) * 0.35) < 5) & (YY > BOT)
        apply(img, LIGHT, np.clip(0.3 - (YY - BOT) / 90, 0, 1), shaft)
    hx, hy, _ = HEART
    glow(img, hx, BOT + 4, 34 * HK, WARM, 0.35, mask=(YY > BOT - 6))
    r = rng(53)
    for k in range(7):
        bx = hx + int(r.integers(-14, 15))
        by = BOT + 6 + int(r.integers(0, min(22, H - BOT - 8)))
        ring(img, bx, by, int(k % 2), K.steel)
    xs = r.integers(0, W, 30); ys = r.integers(BOT + 4, H, 30)
    pts(img, xs, ys, K.dusk)


def credit(img):
    text(img, PROJECT['artist'], W // 2, LY['credit_y'], K.frost, shadow=K.ink)


def draw():
    img = canvas()
    sky(img)
    title(img)
    water(img)
    surface(img)
    crack(img)
    face = ice_sheet(img)
    frozen_heart(img, face)
    lovers(img)
    snow(img, T, 70, seed=12, speed=10, wind=-3, area=(YY < EDGE))
    credit(img)
    return img


if __name__ == '__main__':
    rgb = to_rgb(draw())
    Image.fromarray(rgb).resize((W * SCALE, H * SCALE), Image.NEAREST).save(OUT)
    Image.fromarray(rgb).resize((W * 3, H * 3), Image.NEAREST).save(HERE / f'_cover_preview_{FMT}.png')
    print(OUT, W * SCALE, H * SCALE)

"""Characters and props, all drawn procedurally on the palette grid."""
import math
from functools import lru_cache
import numpy as np
from engine import *

T_ = 255  # transparent sentinel in local buffers

LOOK = {
    'she': dict(hair=K.hair, hair2=K.hair2, skin=K.skin, skin2=K.skin2, eye=K.ink, blush=K.pink,
                coat=K.coat, coat2=K.coat2, scarf=K.red, scarf2=K.wine, legs=K.hair, boots=K.wine,
                s_top=K.pale, s_top2=K.frost, s_bot=K.red, s_bot2=K.wine),
    'he': dict(hair=K.hair2, hair2=K.hair, skin=K.skin, skin2=K.skin2, eye=K.ink, blush=K.skin2,
               coat=K.mustard, coat2=K.mustard2, hat=K.steel, hat2=K.slate, legs=K.deep, boots=K.bark,
               s_top=K.blue2, s_top2=K.blue, s_bot=K.steel, s_bot2=K.dusk),
}

HEADS = {
    ('she', 'front', 'winter'): """
..hhhh..
.hhhhhh.
hhhhhhhh
hhsssshh
hsessesh
hksssskh
h.ssss.h""",
    ('she', 'side', 'winter'): """
..hhhh..
.hhhhhh.
hhhhhhhh
hhhhhsss
hhhssess
hhhsksss
hh..sss.""",
    ('he', 'front', 'winter'): """
...pp...
..bbbb..
.bbbbbb.
BBBBBBBB
hsessesh
hssssssh
.ssssss.""",
    ('he', 'side', 'winter'): """
..pp....
..bbbb..
.bbbbbb.
BBBBBBBB
hhsssess
hhssssss
.hsssss.""",
    ('he', 'front', 'summer'): """
..hhhh..
.hhhhhh.
hhhhhhhh
hssssssh
hsessesh
.ssssss.
..ssss..""",
    ('he', 'side', 'summer'): """
..hhhh..
.hhhhhh.
hhhhhhhh
hhhsssss
hhsssess
.hssssss
..sssss.""",
}
HEADS[('she', 'front', 'summer')] = HEADS[('she', 'front', 'winter')]
HEADS[('she', 'side', 'summer')] = HEADS[('she', 'side', 'winter')]


def _bline(b, x0, y0, x1, y1, col, w=1):
    x0, y0, x1, y1 = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
    n = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(n + 1):
        x = round(x0 + (x1 - x0) * i / n); y = round(y0 + (y1 - y0) * i / n)
        for dx in range(w):
            if 0 <= y < b.shape[0] and 0 <= x + dx < b.shape[1]:
                b[y, x + dx] = col


def person(img, x, y, who='she', facing=1, t=0.0, walk=None, arms=None, sit=0, crouch=0, blink=None,
           wind=0.0, outfit='winter', bob=0, remap=None, solid=None, scarf=True, scarf_len=3, frozen=0.0):
    """Feet bottom-centre at (x, y). facing: 1 right, -1 left, 0 front.
    walk: phase in cycles (None = standing). arms: (near, far) angles in degrees, 0 = down, 90 = forward."""
    L = LOOK[who]
    ox, gy = 15, 31          # local feet centre / ground row
    view = 'front' if facing == 0 else 'side'
    summer = outfit == 'summer'
    coat, coat2 = (L['s_top'], L['s_top2']) if summer else (L['coat'], L['coat2'])
    legc = L['s_bot'] if (summer and who == 'he') else L['legs']
    if summer and who == 'she':
        legc = L['skin']
    lower = 4 if sit else int(round(2 * crouch))
    lift = 0
    if walk is not None:
        lift = 1 if (walk * 2) % 1 < 0.5 else 0
    by = gy + lower - lift + bob   # body baseline: torso bottom sits at by - 6
    B = np.full((38, 30), T_, np.uint8)
    # ---- legs ----
    hip = by - 5
    d = facing if facing else 1
    if sit:
        _bline(B, ox - 1, gy - 1, ox - 1 + d * 5, gy - 1, legc, 2)
        _bline(B, ox - 1 + d * 5, gy - 2, ox - 1 + d * 5, gy - 1, L['boots'], 2)
    elif view == 'front':
        for c in (-2, 1):
            B[hip + 1:gy, ox + c] = legc
            B[gy - 1, ox + c] = L['boots']
    else:
        if walk is not None:
            s = math.sin(walk * 2 * math.pi)
            sw = [round(2.6 * s), round(-2.6 * s)]
        else:
            sw = [1 if crouch > .3 else 0, -1 if crouch > .3 else 0]
        for k, dd in enumerate(sw):
            col = legc if k == 0 else (DARK[legc] if legc != K.skin else K.skin2)
            fxp = ox - 1 + dd * facing
            if crouch > .3:
                _bline(B, ox - 1, hip + 1, ox - 1 + facing * 3, hip + 2, col, 2)
                _bline(B, ox - 1 + facing * 3, hip + 2, fxp, gy - 1, col, 2)
            else:
                _bline(B, ox - 1, hip + 1, fxp, gy - 1, col, 2)
            B[gy - 1, max(0, min(29, fxp)):max(0, min(29, fxp + 2))] = L['boots']
            bx = fxp + (2 if facing > 0 else -1)
            if 0 <= bx < 30:
                B[gy - 1, bx] = L['boots']
    # ---- long hair behind ----
    top = by - 5 - 7 - 1 - 7    # head top row
    chin = top + 6
    if who == 'she':
        if view == 'front':
            B[chin + 1:chin + 4, ox - 4] = L['hair']; B[chin + 1:chin + 4, ox + 3] = L['hair']
        else:
            bx = ox - 4 if facing > 0 else ox + 2
            B[chin + 1:chin + 5, bx:bx + 2] = L['hair']
    # ---- torso ----
    t0 = chin + 1
    for r in range(8):
        yy = t0 + r
        wdt = 6
        if who == 'she' and not summer and r >= 5:
            wdt = 8
        if who == 'she' and summer and r >= 5:
            wdt = 8
        xa = ox - wdt // 2
        col = coat
        if who == 'she' and summer and r >= 5:
            col = L['s_bot']
        B[yy, xa:xa + wdt] = col
        if view == 'side':
            sx = xa if facing > 0 else xa + wdt - 1
            B[yy, sx] = DARK[col] if col != coat else coat2
        if r == 7 and not (who == 'she'):
            B[yy, xa:xa + wdt] = coat2
    if who == 'he' and not summer:
        B[t0 + 1:t0 + 7, ox - 1 + (1 if facing > 0 else 0)] = coat2 if view == 'side' else coat
        if view == 'front':
            B[t0 + 1:t0 + 7, ox - 1] = coat2
    # scarf / collar
    if who == 'she' and not summer and scarf:
        B[t0, ox - 3:ox + 3] = L['scarf']
        B[t0 + 1, ox - 3:ox + 3] = L['scarf2'] if view == 'side' else L['scarf']
        if wind > 0 and view == 'side':
            for k in range(scarf_len + 2):
                wy = t0 + round(math.sin(t * 14 + k * 1.3) * min(1.5, wind) * (k / 3))
                wx = ox - 4 - k if facing > 0 else ox + 3 + k
                if 0 <= wx < 30:
                    B[wy, wx] = L['scarf'] if k % 3 else L['scarf2']
                    if k < 2:
                        B[wy + 1, wx] = L['scarf']
        else:
            tx = ox - 2 if view == 'front' else (ox + 1 if facing > 0 else ox - 2)
            B[t0 + 2:t0 + 2 + scarf_len, tx] = L['scarf']
    if who == 'he' and not summer:
        B[t0, ox - 3:ox + 3] = L['hat2']
    # ---- arms ----
    if arms is None:
        if walk is not None:
            a = 35 * math.sin(walk * 2 * math.pi)
            arms = (-a, a)
        else:
            arms = (0, 0)
    sh_y = t0 + 1
    if view == 'front':
        for k, side in enumerate((-1, 1)):
            ang = math.radians(arms[k])
            sx = ox - 4 if side < 0 else ox + 3
            ex = sx + side * round(5 * math.sin(abs(ang))) * (1 if arms[k] >= 0 else 1)
            ey = sh_y + round(5 * math.cos(ang))
            _bline(B, sx, sh_y, ex, ey, coat2)
            if 0 <= ey + 1 < 38:
                B[min(37, ey + 1), max(0, min(29, ex))] = L['skin']
    else:
        for k, ang_d in enumerate((arms[1], arms[0])):   # far arm first
            ang = math.radians(ang_d)
            sx = ox - 1 if facing > 0 else ox
            ex = sx + facing * 5 * math.sin(ang)
            ey = sh_y + 5 * math.cos(ang)
            col = coat2 if k == 0 else (DARK[coat2] if summer else coat2)
            if k == 0:
                col = DARK[coat2]
            _bline(B, sx, sh_y, ex, ey, col)
            hx, hy = int(round(ex + facing * 0.6 * math.sin(ang))), int(round(ey + 0.6 * math.cos(ang) + 0.5))
            if 0 <= hy < 38 and 0 <= hx < 30:
                B[hy, hx] = L['skin']
    # ---- head ----
    art = HEADS[(who, view, outfit)]
    a = np.array([list(r) for r in art.strip('\n').split('\n')])
    if view == 'side' and facing < 0:
        a = a[:, ::-1]
    hb = top - (1 if who == 'he' and not summer else 0)
    if blink is None:
        blink = (t * 0.37 + (0.5 if who == 'he' else 0)) % 1 < 0.045
    cmap = {'h': L['hair'], 'H': L['hair2'], 's': L['skin'], 'k': L.get('blush', L['skin']),
            'e': (L['skin2'] if blink else L['eye']), 'b': L.get('hat', L['hair']), 'B': L.get('hat2', L['hair']),
            'p': L.get('hat2', L['hair'])}
    for ch, col in cmap.items():
        m = a == ch
        ys, xs = np.nonzero(m)
        B[ys + hb, xs + ox - 4] = col
    # ---- composite ----
    m = B != T_
    if solid is not None:
        B[m] = solid
    elif remap is not None:
        B[m] = remap[B[m]]
    if frozen > 0:
        sub = B.copy(); sub[m] = FROST[B[m]]
        fm = m & (BAYER4[np.arange(38)[:, None] % 4, np.arange(30)[None, :] % 4] < frozen)
        B[fm] = sub[fm]
    mask_box(img, int(x) - ox, int(y) - gy, m, B)
    return int(y) - gy + hb


def breath(img, x, y, t, facing=1, period=2.2, seed=0):
    """Little fog puffs drifting from the mouth."""
    ph = (t / period + seed * 0.37) % 1
    if ph > 0.6:
        return
    k = ph / 0.6
    cx = x + facing * (2 + 7 * k)
    cy = y - 2 * k
    r = 1 + 2.2 * k
    tmp = canvas(0)
    disc(tmp, cx, cy, r, 1)
    disc(tmp, cx + facing * 2, cy - 1, r * 0.7, 1)
    m = (tmp == 1) & (BAYER < (1 - k) * 0.8)
    img[m] = K.pale


# ---------- portrait close-up ----------
def portrait(img, cx, cy, who='she', t=0.0, mouth=0, eyes='open', look=(0, 0), tear=0.0, blink=None,
             frost=0.0, remap=None, breath_on=False, smile=0):
    L = LOOK[who]
    tmp = np.full((H, W), T_, np.uint8)
    # shoulders / coat
    poly(tmp, [(cx - 40, cy + 100), (cx - 26, cy + 30), (cx - 10, cy + 22), (cx + 10, cy + 22), (cx + 26, cy + 30), (cx + 40, cy + 100)], L['coat'])
    poly(tmp, [(cx + 10, cy + 22), (cx + 26, cy + 30), (cx + 40, cy + 100), (cx + 22, cy + 100)], L['coat2'])
    if who == 'she':
        # long hair behind
        poly(tmp, [(cx - 20, cy - 6), (cx - 23, cy + 30), (cx - 14, cy + 34), (cx - 12, cy + 4)], L['hair'])
        poly(tmp, [(cx + 20, cy - 6), (cx + 23, cy + 30), (cx + 14, cy + 34), (cx + 12, cy + 4)], L['hair'])
    rect(tmp, cx - 5, cy + 14, 10, 10, L['skin2'])
    # face
    ellipse(tmp, cx, cy, 16, 18, L['skin'])
    sh = ((XX - cx + 4) ** 2 / 15 ** 2 + (YY - cy) ** 2 / 18 ** 2 > 1) & (tmp == L['skin']) & (XX > cx + 6)
    tmp[sh] = L['skin2']
    # hair cap
    if who == 'she':
        ellipse(tmp, cx, cy - 10, 19, 13, L['hair'])
        poly(tmp, [(cx - 19, cy - 10), (cx - 18, cy + 8), (cx - 14, cy + 2), (cx - 12, cy - 6)], L['hair'])
        poly(tmp, [(cx + 19, cy - 10), (cx + 18, cy + 8), (cx + 14, cy + 2), (cx + 12, cy - 6)], L['hair'])
        # bangs
        poly(tmp, [(cx - 14, cy - 8), (cx - 6, cy - 3), (cx - 2, cy - 9), (cx + 4, cy - 2), (cx + 14, cy - 8), (cx + 12, cy - 14), (cx - 12, cy - 14)], L['hair'])
        for k in (-9, -3, 6, 11):
            line(tmp, cx + k, cy - 20, cx + k + 2, cy - 12, L['hair2'])
    else:
        ellipse(tmp, cx, cy - 12, 18, 11, L['hair'])
        poly(tmp, [(cx - 16, cy - 10), (cx - 8, cy - 5), (cx + 2, cy - 9), (cx + 12, cy - 5), (cx + 16, cy - 10), (cx + 14, cy - 16), (cx - 14, cy - 16)], L['hair'])
        # beanie
        ellipse(tmp, cx, cy - 18, 19, 12, L['hat'])
        rect(tmp, cx - 19, cy - 14, 39, 5, L['hat2'])
        for k in range(-18, 20, 3):
            px(tmp, cx + k, cy - 12, L['hat'])
        disc(tmp, cx, cy - 31, 4, L['hat2'])
    # eyes
    if blink is None:
        blink = (t * 0.31) % 1 < 0.04
    for side in (-1, 1):
        ex = cx + side * 7 + look[0]
        ey = cy + 1 + look[1]
        if blink or eyes == 'closed':
            line(tmp, ex - 2, ey + 1, ex + 2, ey + 1, L['hair'])
        else:
            rect(tmp, ex - 2, ey - 2, 4, 5, L['eye'])
            px(tmp, ex - 1, ey - 1, K.snow)
            px(tmp, ex, ey - 1, K.snow)
            if eyes == 'sad':
                line(tmp, ex - 3 * side, ey - 6, ex + 2 * side, ey - 5, L['hair2'])
            else:
                line(tmp, ex - 3, ey - 5, ex + 2, ey - 5, L['hair2'])
    # blush
    for side in (-1, 1):
        bx = cx + side * 10
        m = (abs(XX - bx) <= 2) & (abs(YY - (cy + 7)) <= 0) & (tmp == L['skin'])
        tmp[m] = L['blush'] if who == 'she' else L['skin2']
    px(tmp, cx + 1, cy + 6, L['skin2'])
    # mouth
    my = cy + 11
    if mouth > 0.5:
        rect(tmp, cx - 2, my - 1, 4, 3, K.wine)
        rect(tmp, cx - 1, my, 2, 1, K.blood)
    elif smile:
        line(tmp, cx - 3, my - 1, cx - 2, my, K.wine); line(tmp, cx - 1, my, cx + 1, my, K.wine); line(tmp, cx + 2, my, cx + 3, my - 1, K.wine)
    else:
        line(tmp, cx - 2, my, cx + 1, my, K.wine)
    # scarf
    if who == 'she':
        poly(tmp, [(cx - 18, cy + 20), (cx + 18, cy + 20), (cx + 20, cy + 30), (cx - 20, cy + 30)], L['scarf'])
        for k in range(-16, 18, 4):
            line(tmp, cx + k, cy + 21, cx + k + 1, cy + 29, L['scarf2'])
        poly(tmp, [(cx + 6, cy + 28), (cx + 14, cy + 28), (cx + 13, cy + 48), (cx + 6, cy + 48)], L['scarf'])
        line(tmp, cx + 9, cy + 30, cx + 9, cy + 47, L['scarf2'])
    else:
        poly(tmp, [(cx - 14, cy + 20), (cx + 14, cy + 20), (cx + 18, cy + 28), (cx - 18, cy + 28)], L['coat2'])
    # tear
    if tear > 0:
        ty = cy + 4 + int(tear * 14)
        tx = cx - 8 + look[0]
        rect(tmp, tx, ty, 1, 2, K.blue2)
        px(tmp, tx, ty - 1, K.blue)
    m = tmp != T_
    if remap is not None:
        tmp[m] = remap[tmp[m]]
    if frost > 0:
        fm = m & (BAYER < frost)
        tmp[fm] = FROST[tmp[fm]]
    img[m] = tmp[m]
    if breath_on:
        breath(img, cx + 3, cy + 12, t, 1, 2.0)


# ---------- props ----------
def cabin(img, x, y, snow_h=0, light=1.0, t=0.0, smoke=True, remap=None):
    """Bottom-centre (x, y). 44 px wide."""
    tmp = np.full((H, W), T_, np.uint8)
    rect(tmp, x - 18, y - 18, 36, 18, K.wood)
    for r in range(y - 16, y, 3):
        rect(tmp, x - 18, r, 36, 1, K.bark)
    rect(tmp, x - 18, y - 18, 2, 18, K.bark); rect(tmp, x + 16, y - 18, 2, 18, K.bark)
    poly(tmp, [(x - 23, y - 17), (x, y - 36), (x + 23, y - 17)], K.wine)
    poly(tmp, [(x - 23, y - 17), (x, y - 36), (x + 2, y - 34), (x - 19, y - 17)], K.red)
    rect(tmp, x + 9, y - 37, 5, 10, K.grey0)
    # window
    wc = K.gold if light > 0.66 else (K.orange if light > 0.33 else (K.wine if light > 0.05 else K.deep))
    rect(tmp, x - 13, y - 13, 9, 8, K.bark)
    rect(tmp, x - 12, y - 12, 7, 6, wc)
    rect(tmp, x - 9, y - 12, 1, 6, K.bark); rect(tmp, x - 12, y - 9, 7, 1, K.bark)
    rect(tmp, x + 3, y - 12, 7, 12, K.bark)
    px(tmp, x + 8, y - 6, K.gold)
    # roof snow
    if snow_h >= 0:
        sh = 2 + int(snow_h * 0.4)
        poly(tmp, [(x - 24, y - 17), (x, y - 37 - sh), (x + 24, y - 17), (x + 20, y - 19), (x, y - 35), (x - 20, y - 19)], K.snow)
        rect(tmp, x + 9, y - 38 - sh // 2, 5, 1 + sh // 2, K.snow)
    m = tmp != T_
    if remap is not None:
        tmp[m] = remap[tmp[m]]
    img[m] = tmp[m]
    if light > 0.05:
        glow(img, x - 8, y - 9, 22 * light, WARM, 0.6 * light)
    if smoke:
        for k in range(5):
            ph = (t * 0.35 + k / 5) % 1
            sx = x + 11 + math.sin(ph * 6 + k) * 3 + ph * 14
            sy = y - 40 - ph * 30
            if BAYER4[k % 4, int(t * 12) % 4] < 1 - ph:
                disc(img, sx, sy, 1 + ph * 2.5, K.grey2 if ph < .5 else K.ice)
    # ground snow piling
    if snow_h > 0:
        hh = int(snow_h)
        for xx in range(x - 30, x + 31):
            bump = int(hh + 1.5 * math.sin(xx * 0.4) - abs(xx - x) * 0.05)
            if bump > 0:
                rect(img, xx, y - bump, 1, bump, K.snow if (xx + bump) % 7 else K.pale)


def pine(img, x, y, h=24, snowy=0.0, col=K.pine, col2=None, remap=None):
    col2 = col2 if col2 is not None else LIGHT[col]
    tiers = 3 if h < 30 else 4
    rect(img, x - 1, y - 3, 3, 3, K.bark if remap is None else remap[K.bark])
    for i in range(tiers):
        ty = y - 3 - i * (h - 4) // tiers
        tw = int((tiers - i) * h / tiers / 2.2) + 2
        th = int((h - 4) / tiers * 1.5)
        c1, c2 = (col, col2) if remap is None else (remap[col], remap[col2])
        poly(img, [(x - tw, ty), (x + 0.5, ty - th), (x + tw + 1, ty)], c1)
        poly(img, [(x - tw, ty), (x + 0.5, ty - th), (x - tw // 3, ty)], c2)
        if snowy > 0:
            sw = int(tw * snowy)
            poly(img, [(x - sw * 0.7, ty - th * 0.55), (x + 0.5, ty - th - 1), (x + sw * 0.7 + 1, ty - th * 0.55)], K.snow)
            rect(img, x - tw, ty - 1, 2 * tw + 2, 1, K.snow if snowy > .5 else K.pale)


def round_tree(img, x, y, season='summer', t=0.0, size=1.0, sway=0.0):
    trunk = K.bark
    rect(img, x - 1, int(y - 16 * size), 3, int(16 * size), trunk)
    line(img, x, y - 10 * size, x - 6 * size, y - 16 * size, trunk)
    line(img, x + 1, y - 12 * size, x + 7 * size, y - 18 * size, trunk)
    if season == 'bare':
        line(img, x, y - 16 * size, x - 3 * size, y - 24 * size, trunk)
        line(img, x + 1, y - 16 * size, x + 4 * size, y - 25 * size, trunk)
        return
    cols = dict(summer=(K.leaf, K.grass, K.pine), autumn=(K.ember, K.orange, K.wine), snow=(K.pale, K.snow, K.ice))[season]
    s = size
    o = sway * math.sin(t * 2)
    for (dx, dy, r, c) in ((-6, -20, 8, 2), (6, -21, 8, 2), (0, -26, 9, 0), (-7, -22, 6, 0), (7, -23, 6, 0), (-2, -29, 6, 1), (3, -24, 5, 1)):
        disc(img, x + dx * s + o * (-dy / 26), y + dy * s, r * s, cols[c])


def mammoth(img, x, y, t=0.0, col=K.ink, facing=1, s=1.0, tusk=K.coat):
    """Silhouette mammoth, feet at y."""
    f = facing
    ph = t * 2.2
    body = [(x - 14 * s * f, y - 12 * s), (x - 15 * s * f, y - 22 * s), (x - 6 * s * f, y - 29 * s), (x + 6 * s * f, y - 30 * s),
            (x + 13 * s * f, y - 26 * s), (x + 17 * s * f, y - 18 * s), (x + 16 * s * f, y - 10 * s), (x - 12 * s * f, y - 9 * s)]
    poly(img, body, col)
    disc(img, x + 12 * s * f, y - 24 * s, 7 * s, col)
    disc(img, x + 9 * s * f, y - 32 * s, 3.5 * s, col)
    # trunk
    for k in range(10):
        tx = x + (18 + k * 0.6) * s * f
        ty = y - (20 - k * 1.4) * s + math.sin(ph + k * 0.3) * 0.6
        disc(img, tx, ty, max(1, (2.4 - k * 0.15) * s), col)
    # tusk
    for k in range(9):
        a = k / 8
        px(img, x + (17 + 6 * a) * s * f, y - (16 - 3 * a * a) * s + 3 * a * s, tusk)
        px(img, x + (17 + 6 * a) * s * f, y - (15 - 3 * a * a) * s + 3 * a * s, tusk)
    # legs walking
    for k, lx in enumerate((-10, -5, 7, 12)):
        sw = math.sin(ph * math.pi + (k % 2) * math.pi + (k > 1) * 0.6) * 2 * s
        rect(img, x + (lx * s + sw) * f - 2 * s, y - 11 * s, 4 * s, 11 * s, col)
    # fur fringe
    for k in range(-12, 16, 2):
        px(img, x + k * s * f, y - 8 * s + (k % 4 == 0), col)


def campfire(img, x, y, t, k=1.0):
    rect(img, x - 6, y - 2, 12, 2, K.bark)
    line(img, x - 6, y - 3, x + 5, y, K.wood); line(img, x - 5, y, x + 6, y - 3, K.wood)
    r = rng(int(t * 12) % 64)
    hh = int(10 * k)
    for i in range(hh):
        wdt = max(1, int((hh - i) * 0.55))
        jitter = int(r.integers(-1, 2))
        col = K.gold if i < hh * 0.35 else (K.orange if i < hh * 0.7 else K.ember)
        rect(img, x - wdt // 2 + jitter * (i > 2), y - 3 - i, wdt, 1, col)
    rect(img, x - 1, y - 4, 2, 2, K.cream0)


def sparks(img, x, y, t, n=10, seed=5, rate=1.0, height=40, col=(K.gold, K.orange, K.ember)):
    r = rng(seed)
    ph0 = r.random(n); dx = r.normal(0, 4, n); sp = 0.6 + r.random(n)
    ph = (t * 0.6 * rate * sp + ph0) % 1
    xs = x + dx * ph * 3 + np.sin(ph * 9 + ph0 * 6) * 2
    ys = y - ph * height
    c = np.where(ph < 0.3, col[0], np.where(ph < 0.65, col[1], col[2]))
    pts(img, np.round(xs).astype(int), np.round(ys).astype(int), c)


def bubble(img, x, y, w, h, fill=K.snow, edge=K.ink, tail=1, tail_x=None):
    """Speech bubble with top-left at (x, y)."""
    rect(img, x + 1, y, w - 2, h, edge); rect(img, x, y + 1, w, h - 2, edge)
    rect(img, x + 1, y + 1, w - 2, h - 2, fill)
    tx = (x + 3 if tail < 0 else x + w - 6) if tail_x is None else tail_x
    poly(img, [(tx, y + h - 1), (tx + 4, y + h - 1), (tx + (0 if tail < 0 else 4), y + h + 3)], edge)
    poly(img, [(tx + 1, y + h - 2), (tx + 3, y + h - 2), (tx + (1 if tail < 0 else 3), y + h + 1)], fill)


ICON = {
    'note': """
..##
..#.
..#.
###.
##..""",
    'star': """
..#..
.###.
#####
.#.#.""",
    'sun': """
#.#.#
.###.
##.##
.###.
#.#.#""",
    'dots': """
#.#.#""",
}


def icon(img, name, x, y, col):
    if name == 'heart':
        heart(img, x + 2, y + 2, 6, col)
        return
    sprite(img, ICON[name], x, y, {'#': col})


def ice_block(img, x, y, w, h, t=0.0, glint=None):
    rect(img, x, y, w, h, K.ice)
    rect(img, x + 1, y + 1, w - 2, h - 2, K.frost)
    m = (XX >= x + 1) & (XX < x + w - 1) & (YY >= y + 1) & (YY < y + h - 1)
    apply(img, LIGHT, np.clip(1 - ((XX - x) + (YY - y)) / (w + h) * 2.2, 0, .6), m)
    rect(img, x, y + h - 2, w, 2, K.sky)
    rect(img, x + w - 2, y, 2, h, K.sky)
    rect(img, x + 2, y + 2, 1, max(1, h // 3), K.snow)
    rect(img, x + 2, y + 2, max(1, w // 4), 1, K.snow)
    if glint is not None:
        gx = x + int(glint * (w + h))
        for k in range(h):
            xx = gx - k
            if x <= xx < x + w:
                px(img, xx, y + k, K.snow)
                px(img, xx + 1, y + k, K.pale)


def phone(img, x, y, on=True, flip=False):
    rect(img, x, y, 3, 5, K.ink)
    if on:
        rect(img, x, y + 1, 3, 3, K.blue2)


@lru_cache(None)
def frost_tree(seed, n_seeds=6, branches=900, edge='corners'):
    """Branching frost crystals: list of (x, y, arrival_time)."""
    r = rng(seed)
    P = []
    if edge == 'corners':
        starts = [(0, 0), (W - 1, 0), (0, H - 1), (W - 1, H - 1), (W // 2, 0), (W // 2, H - 1), (0, H // 2), (W - 1, H // 2)][:n_seeds]
    else:
        starts = [(r.integers(0, W), r.integers(0, H)) for _ in range(n_seeds)]
    stack = []
    for sx, sy in starts:
        a0 = math.atan2(H / 2 - sy, W / 2 - sx)
        for k in range(3):
            stack.append((sx, sy, a0 + (k - 1) * 0.7, 0.0, 90 + r.integers(0, 50), 0))
    while stack and len(P) < 60000:
        x, y, a, tt, length, depth = stack.pop()
        for i in range(int(length)):
            x += math.cos(a); y += math.sin(a); tt += 1
            a += r.normal(0, 0.06)
            xi, yi = int(x), int(y)
            if not (0 <= xi < W and 0 <= yi < H):
                break
            P.append((xi, yi, tt))
            if depth < 4 and r.random() < 0.08:
                side = 1 if r.random() < .5 else -1
                stack.append((x, y, a + side * (1.0 + r.random() * 0.2), tt, length * (0.25 + r.random() * 0.35), depth + 1))
    A = np.array(P, float)
    A[:, 2] /= A[:, 2].max()
    return A


def frost_grow(img, k, seed=11, cols=(K.snow, K.pale, K.frost), edge='corners', n_seeds=6):
    A = frost_tree(seed, n_seeds, edge=edge)
    sel = A[A[:, 2] <= k]
    if len(sel) == 0:
        return
    xi, yi = sel[:, 0].astype(int), sel[:, 1].astype(int)
    age = k - sel[:, 2]
    col = np.where(age < 0.03, cols[0], np.where(age < 0.15, cols[1], cols[2]))
    pts(img, xi, yi, col)


def crack_path(seed, x0, y0, x1, y1, n=18, jag=4):
    r = rng(seed)
    P = [(x0, y0)]
    for i in range(1, n):
        a = i / n
        P.append((x0 + (x1 - x0) * a + r.normal(0, jag), y0 + (y1 - y0) * a + r.normal(0, jag * 0.5)))
    P.append((x1, y1))
    return P


def draw_path(img, P, col, upto=1.0, w=1):
    n = len(P) - 1
    seg = upto * n
    for i in range(n):
        if i >= seg:
            break
        a = min(1, seg - i)
        x0, y0 = P[i]; x1, y1 = P[i + 1]
        line(img, x0, y0, x0 + (x1 - x0) * a, y0 + (y1 - y0) * a, col, w)


def aurora(img, t, y0=20, amp=10, cols=(K.teal0, K.teal, K.mint, K.mint2), strength=1.0, mask=None, seed=0):
    xs = np.arange(W)
    for band in range(3):
        base = y0 + band * 9 + np.sin(xs * 0.021 + t * 0.5 + band * 1.7 + seed) * amp + np.sin(xs * 0.057 - t * 0.8 + band) * amp * 0.4
        height = 26 + 10 * np.sin(xs * 0.033 + t * 0.6 + band)
        for xx in range(0, W):
            yb = int(base[xx]); hh = int(height[xx] * strength)
            if hh <= 0:
                continue
            ys = np.arange(max(0, yb - hh), min(H, yb))
            if len(ys) == 0:
                continue
            f = (yb - ys) / hh          # 0 at bottom edge, 1 at top
            lvl = (1 - f) ** 1.6 * (0.55 + 0.45 * math.sin(xx * 0.11 + t * 1.3 + band)) * strength
            ci = np.clip((lvl * (len(cols) - 0.01)).astype(int), 0, len(cols) - 1)
            ok = BAYER[ys, xx] < lvl * 1.4
            if mask is not None:
                ok &= mask[ys, xx]
            img[ys[ok], xx] = np.array(cols)[ci[ok]]


def footprints(img, pts_list, upto, col=K.ice, col2=K.frost, filled=0.0):
    n = int(len(pts_list) * upto)
    for i, (x, y) in enumerate(pts_list[:n]):
        age = (n - i) / max(1, len(pts_list))
        if BAYER4[i % 4, (i // 4) % 4] < filled * (0.5 + age):
            continue
        rect(img, x, y, 2, 1, col)
        px(img, x, y + 1, col2)

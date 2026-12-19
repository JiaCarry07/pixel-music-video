"""Scenes for this song. Starter shots only: they let the pipeline run end to end before the
storyboard exists. Replace sing_line / sing_half with one scene per lyric image.

A scene is fn(img, s): draw into the 320x180 palette-index canvas `img` using the shot clock `s`
(see scenekit.S). Animate on s.lt / s.b, scale nominal beat counts by the real shot length
(s.T / SPB) when a scene is reused, and use cue(s.t, '词', k, default) to land an event on a sung word."""
from scenekit import *
from lyrics import LINES

FIRST_VOCAL = LINES[0].t0 if LINES else 12.0


def intro(img, s):
    t = s.t
    night_sky(img, t, 126, aur=0.85, y0=40)
    mountains(img, 4, 126, 26, K.dusk, cap=0.35, capcol=K.ice)
    mountains(img, 9, 128, 14, K.steel, cap=0.4, ox=30, capcol=K.frost)
    snow_ground(img, 128, (K.ice, K.frost, K.pale, K.snow))
    snow(img, t, 90, seed=2, speed=10, wind=-6, sway=3)
    out = min(9.4, FIRST_VOCAL - 1.8)                    # titles are gone before the first word
    a1 = ease((t - 1.5) / 1.2) * (1 - ease((t - out) / 1.4))
    fade_text(img, PROJECT.get('title', ''), W // 2, 58, K.snow, a1, scale=3, shadow=K.night)
    a2 = ease((t - 3.0) / 1.0) * (1 - ease((t - out) / 1.4))
    fade_text(img, PROJECT.get('artist', ''), W // 2, 92, K.frost, a2, shadow=K.night)
    if t < 1.5:
        apply(img, np.full(N, K.ink, np.uint8), 1 - ease(t / 1.5))


def sing_line(img, s):
    t = s.t
    night_sky(img, t, 140, star_n=50)
    snow_ground(img, 140)
    walk = s.lt * 1.2
    person(img, 120 + int(s.k * 30), 152, 'she', 1, t, walk=walk)
    person(img, 210, 152, 'he', -1, t)
    snow(img, t, 70, seed=14, speed=10, wind=-3)


def sing_half(img, s):
    t = s.t
    vgrad(img, 0, H, [K.ink, K.night, K.deep, K.dusk])
    portrait(img, 160, 80, 'she', t, eyes='sad', look=(0, 1))
    snow(img, t, 40, seed=21, speed=8, wind=-2)


def end_card(img, s):
    t = s.t
    vgrad(img, 0, H, [K.snow, K.snow, K.pale])
    snow(img, t, 70, seed=191, speed=6, wind=-2, cols=(K.frost, K.ice))
    fade_text(img, PROJECT.get('title', ''), W // 2, 70, K.dusk, ease((s.lt - 0.4) / 1.2), scale=3)
    fade_text(img, PROJECT.get('artist', ''), W // 2, 104, K.steel, ease((s.lt - 1.8) / 1.0))
    fade_text(img, PROJECT.get('credit', '像素动画 · Claude Opus 5.5 逐帧代码绘制'), W // 2, 156, K.sky,
              ease((s.lt - 3.2) / 1.0), size=8)
    if s.T - s.lt < 2.0:
        apply(img, np.full(N, K.ink, np.uint8), ease((2.0 - (s.T - s.lt)) / 2.0))

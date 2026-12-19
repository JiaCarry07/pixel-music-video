"""Objective lyric/audio sync check. Run after align.py and again after the final render.
python3 check_sync.py
For every line: share of its sung-word time where the isolated vocal is actually sounding
(aligned vs. official timing), and the nearest shot cut. Aim for >= 0.9 on every line;
verse lines with gaps between phrases are the ones that expose an offset."""
import numpy as np
from lyrics import LINES, raw_rows, _DIR

F = np.load(_DIR / 'vocal_feat.npz')
act, fps = F['act'], float(F['fps']) if 'fps' in F.files else 100.0


def voiced(chars):
    m = np.zeros(len(act), bool)
    for ch, t0, d in chars:
        if ch != ' ':
            m[int(t0 * fps):int((t0 + d) * fps)] = True
    return act[m].mean() if m.any() else 0.0


try:
    from render import ENTRIES
    cuts = {round(e['t0'], 2): e['fn'].__name__ for e in ENTRIES}
except Exception as e:                                   # no timeline yet
    cuts = {}
raw = raw_rows()
new, old, weak = [], [], []
print('line  start    end   voiced  official  nearest cut')
for i, l in enumerate(LINES):
    a, b = voiced(l.chars), voiced(raw[i])
    new.append(a); old.append(b)
    cut = ''
    if cuts:
        near = min(cuts, key=lambda c: abs(c - l.t0))
        cut = f'{near:7.2f} ({near - l.t0:+.2f}) {cuts[near]}'
    print(f'L{i:2d} {l.t0:7.2f} {l.end:7.2f}   {a:.2f}    {b:.2f}    {cut}')
    if a < 0.85:
        weak.append(i)
print(f'mean voiced: aligned {np.mean(new):.3f}   official timing {np.mean(old):.3f}')
print('check these lines in align_show.py:', weak if weak else 'none')

"""Vocal spectrogram with the current word boxes (after align.json) drawn underneath.
python3 align_show.py out.png 190-202 140-150 ...
Each row is one time span. Cyan boxes are sung chars (alternating shades), labels are line
indices. Use it to place lines that align.py flags: a word box should sit under the start
of its harmonic stack, and a held note shows as long horizontal bands."""
import sys, wave
import numpy as np
from PIL import Image, ImageDraw
from lyrics import LINES, _DIR

w = wave.open(str(_DIR / 'vocals.wav'))
sr = w.getframerate()
v = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32).reshape(-1, w.getnchannels()).mean(1)
hop, nfft, PXS = 220, 2048, 110
win = np.hanning(nfft)
rows = []
for a, b in [tuple(map(float, s.split('-'))) for s in sys.argv[2:]]:
    seg = v[int(a * sr):int(b * sr)]
    fr = np.lib.stride_tricks.sliding_window_view(seg, nfft)[::hop] * win
    S = np.log1p(np.abs(np.fft.rfft(fr, axis=1))[:, 4:200] * 20).T[::-1]   # ~86-4300 Hz
    S = np.clip(S / np.percentile(S, 99.5), 0, 1)
    im = Image.fromarray((S * 255).astype(np.uint8)).resize((int((b - a) * PXS), 200)).convert('RGB')
    row = Image.new('RGB', (im.width, 250), 'black')
    row.paste(im, (0, 0))
    d = ImageDraw.Draw(row)
    for t in np.arange(np.ceil(a * 2) / 2, b, 0.5):
        X = (t - a) * PXS
        d.line([(X, 230), (X, 236 if t % 1 else 240)], fill=(160, 160, 160))
        if t % 1 == 0:
            d.text((X + 2, 238), f'{t:.0f}', fill=(255, 255, 0))
    for i, l in enumerate(LINES):
        k = 0
        for ch, t0, du in l.chars:
            if ch == ' ':
                continue
            if a <= t0 < b:
                X0, X1 = (t0 - a) * PXS, (t0 + du - a) * PXS
                d.rectangle([X0, 204, max(X0 + 1, X1 - 2), 212], fill=(0, 200, 255) if k % 2 == 0 else (0, 120, 200))
                if k == 0:
                    d.text((X0, 214), f'L{i}', fill=(0, 220, 255))
                else:
                    d.text((X0, 214), str(k), fill=(0, 140, 200))
            k += 1
    rows.append(row)
img = Image.new('RGB', (max(r.width for r in rows), 252 * len(rows)), (20, 20, 20))
for i, r in enumerate(rows):
    img.paste(r, (0, i * 252))
img.save(sys.argv[1])
print('saved', sys.argv[1])

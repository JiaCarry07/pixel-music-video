"""Measure where each lyric line is actually sung in this recording.
python3 align.py  ->  _lyrics/vocal_feat.npz, _lyrics/align.json
Needs _lyrics/vocals.wav from separate.py. Fitting against the full mix is ambiguous (the
same groove repeats every bar), so everything here runs on the isolated vocal.
Hand-set "start" / "fix" entries already in align.json are kept."""
import json, wave
from pathlib import Path
import numpy as np
import lyrics as LY

D = Path(__file__).parent / '_lyrics'
MAX_LINE_DEV = 0.13      # a per-line fit further than this from the global offset is distrusted


def load_vocals():
    w = wave.open(str(D / 'vocals.wav'))
    assert w.getsampwidth() == 2, 'vocals.wav must be PCM16'
    sr = w.getframerate()
    v = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32).reshape(-1, w.getnchannels()).mean(1)
    return v / 32768, sr


def band_spec(v, sr, hop, nfft=2048):
    f = np.fft.rfftfreq(nfft, 1 / sr)
    band = (f > 100) & (f < 5000)
    win = np.hanning(nfft).astype(np.float32)
    vp = np.pad(v, (nfft // 2, nfft // 2 + hop))
    view = np.lib.stride_tricks.sliding_window_view(vp, nfft)
    n = 1 + len(v) // hop
    out = np.empty((n, band.sum()), np.float32)
    for s in range(0, n, 4096):
        idx = np.arange(s, min(n, s + 4096))
        out[idx] = np.abs(np.fft.rfft(view[idx * hop] * win, axis=1))[:, band]
    return out


def flux_of(S, lag=1):
    L = np.log1p(S * 50)
    fl = np.zeros(len(L), np.float32)
    fl[lag:] = np.clip(L[lag:] - L[:-lag], 0, None).sum(1)
    return fl / (np.percentile(fl, 99.5) + 1e-6)


def maxfilt(x, k):
    return np.maximum.reduce([np.roll(x, j) for j in range(-k, k + 1)])


v, sr = load_vocals()
S10 = band_spec(v, sr, sr // 100)
fps = sr / (sr // 100)
db = 20 * np.log10(S10.sum(1) + 1e-6)
db -= np.percentile(db, 99)
act = np.clip((db + 40) / 30, 0, 1)                     # 0 below -40 dB, 1 above -10 dB
flux = flux_of(S10)
np.savez(D / 'vocal_feat.npz', act=act, flux=flux, db=db, fps=fps)
S5 = band_spec(v, sr, sr // 200)
fps5 = sr / (sr // 200)
F5 = maxfilt(flux_of(S5, 2), 4)                          # onsets, +-20 ms tolerance
Om = maxfilt(flux, 3)
cs = np.concatenate([[0], np.cumsum(act)])

rows = LY.raw_rows()
chars = [np.array([(c[1], c[2]) for c in r if c[0] != ' ']) for r in rows]
good = [i for i, r in enumerate(rows) if not LY.is_placeholder(r)]
N = len(act)


def global_score(g):
    a_sum = a_len = o_sum = n = 0
    for i in good:
        c = chars[i]
        i0 = np.clip(((c[:, 0] + g) * fps).astype(int), 0, N)
        i1 = np.clip(((c[:, 0] + c[:, 1] + g) * fps).astype(int), 0, N)
        a_sum += (cs[i1] - cs[i0]).sum(); a_len += (i1 - i0).sum()
        o_sum += Om[np.minimum(i0, N - 1)].sum(); n += len(c)
    return a_sum / max(a_len, 1) + 0.5 * o_sum / max(n, 1)


coarse = [(global_score(g), g) for g in np.arange(-6, 10, 0.05)]
g0 = max(coarse)[1]
fine = sorted(((global_score(g), g) for g in np.arange(g0 - 0.1, g0 + 0.1, 0.005)), reverse=True)
G = round(float(fine[0][1]), 3)
rival = max(s for s in coarse if abs(s[1] - G) > 0.5)
mask = np.zeros(N, bool)
for i in good:
    for t0, d in chars[i]:
        mask[int((t0 + G) * fps):int((t0 + d + G) * fps)] = True
print(f'global offset {G:+.3f}s  score {fine[0][0]:.3f}  (next peak {rival[1]:+.2f}s scores {rival[0]:.3f})')
print(f'voice inside sung words {act[mask].mean():.2f}, outside {act[~mask].mean():.2f}')

cfg = LY.align_config()
shift, flags = {}, []
for i in good:
    c = chars[i]
    cand = np.arange(G - 0.4, G + 0.4001, 0.005)
    sc = [F5[np.clip(((c[:, 0] + x) * fps5).astype(int), 0, len(F5) - 1)].sum() for x in cand]
    best = float(cand[int(np.argmax(sc))])
    if abs(best - G) > MAX_LINE_DEV:
        flags.append(f'line {i}: onset fit {best:+.3f} disagrees with global, kept {G:+.3f}; check with align_show.py')
        best = G
    shift[str(i)] = round(best, 3)
for i, r in enumerate(rows):
    if LY.is_placeholder(r) and str(i) not in cfg.get('start', {}):
        guess = chars[i][0, 0] + G - 0.35
        flags.append(f'line {i}: placeholder timing upstream; set start["{i}"] by eye in align_show.py '
                     f'(melody repeats / bar rhythm), guess {guess:.2f}')
voc_on = np.flatnonzero(maxfilt(act, 20) > 0.6)
last_voice = voc_on[-1] / fps if len(voc_on) else 0
for i in good:
    for k, (t0, d) in enumerate(chars[i]):
        t0 += shift[str(i)]
        a = act[int(t0 * fps):max(int((t0 + d) * fps), int(t0 * fps) + 1)].mean() if t0 * fps < N else 0
        if a < 0.25 and f'{i}:{k}' not in cfg.get('fix', {}):
            flags.append(f'line {i} char {k}: almost no voice at {t0:.2f}s (act {a:.2f})'
                         + ('  — after the vocal ends' if t0 > last_voice else '') + '; set fix["%d:%d"]' % (i, k))
print(f'vocal ends ~{last_voice:.2f}s')
out = dict(offset=G, shift=shift, start=cfg.get('start', {}), fix=cfg.get('fix', {}), flags=flags)
(D / 'align.json').write_text(json.dumps(out, indent=1, ensure_ascii=False))
print('per-line shift:', ' '.join(f'{k}:{v:+.3f}' for k, v in shift.items()))
print('\n'.join(['FLAGS:'] + flags) if flags else 'no flags')

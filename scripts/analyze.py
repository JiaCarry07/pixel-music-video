"""Beat, section and envelope analysis for the MV timeline. NumPy only.
python3 analyze.py  ->  _work/audio.wav (44.1 kHz s16 copy of project.json "audio"), audio.json,
audio_env.npz, audio_overview.png"""
import wave, json, sys, subprocess as sp, warnings
from pathlib import Path
import numpy as np

warnings.filterwarnings('ignore', category=RuntimeWarning)   # spurious matmul warnings from macOS Accelerate
import imageio_ffmpeg
from PIL import Image, ImageDraw

HERE = Path(__file__).parent
PROJECT = json.loads((HERE / 'project.json').read_text())
SRC = HERE / '_work' / 'audio.wav'
FPS = 24

SRC.parent.mkdir(exist_ok=True)
sp.run([imageio_ffmpeg.get_ffmpeg_exe(), '-v', 'error', '-y', '-i', str((HERE / PROJECT['audio']).resolve()),
        '-ac', '2', '-ar', '44100', '-sample_fmt', 's16', str(SRC)], check=True)

with wave.open(str(SRC)) as w:
    sr, n, ch = w.getframerate(), w.getnframes(), w.getnchannels()
    x = np.frombuffer(w.readframes(n), np.int16).reshape(-1, ch).astype(np.float32) / 32768
mono = x.mean(1)
dur = len(mono) / sr

NFFT, HOP = 2048, 441          # 10 ms hop
frames = 1 + (len(mono) - NFFT) // HOP
win = np.hanning(NFFT).astype(np.float32)
freqs = np.fft.rfftfreq(NFFT, 1 / sr)
mel_edges = 700 * (10 ** (np.linspace(2595 * np.log10(1 + 30 / 700), 2595 * np.log10(1 + 16000 / 700), 42) / 2595) - 1)
fb = np.zeros((40, len(freqs)), np.float32)
for i in range(40):
    lo, c, hi = mel_edges[i:i + 3]
    fb[i] = np.clip(np.minimum((freqs - lo) / (c - lo), (hi - freqs) / (hi - c)), 0, None)
chroma_map = np.zeros((12, len(freqs)), np.float32)
ok = (freqs > 60) & (freqs < 4000)
pc = np.round(12 * np.log2(freqs[ok] / 440)).astype(int) % 12
chroma_map[pc, np.nonzero(ok)[0]] = 1

mel = np.empty((frames, 40), np.float32)
chroma = np.empty((frames, 12), np.float32)
low = np.empty(frames, np.float32); high = np.empty(frames, np.float32); rms = np.empty(frames, np.float32)
B = 4096
for s in range(0, frames, B):
    idx = np.arange(s, min(frames, s + B))
    seg = np.lib.stride_tricks.as_strided(mono[s * HOP:], (len(idx), NFFT), (HOP * 4, 4)) * win
    mag = np.abs(np.fft.rfft(seg, axis=1)).astype(np.float32)
    p = mag ** 2
    mel[idx] = p @ fb.T
    chroma[idx] = p @ chroma_map.T
    low[idx] = p[:, (freqs > 30) & (freqs < 140)].sum(1)
    high[idx] = p[:, freqs > 5000].sum(1)
    rms[idx] = np.sqrt((seg ** 2).mean(1))

lm = np.log1p(mel * 10)
flux = np.clip(np.diff(lm, axis=0, prepend=lm[:1]), 0, None).sum(1)
def smooth(v, k):
    k = np.hanning(k * 2 + 1); k /= k.sum()
    return np.convolve(v, k, 'same')
onset = flux - smooth(flux, 40)
onset = np.clip(onset, 0, None); onset /= onset.max()

# tempo from onset autocorrelation, weighted toward 120 BPM
oc = onset - onset.mean()
ac = np.correlate(oc, oc, 'full')[len(oc) - 1:][:400]
lags = np.arange(len(ac))
bpm_of = 6000 / np.maximum(lags, 1)
weight = np.exp(-0.5 * (np.log2(bpm_of / 120) / 0.9) ** 2)
cand = (bpm_of > 60) & (bpm_of < 200)
best_lag = lags[cand][np.argmax((ac * weight)[cand])]
# refine with parabolic interpolation
a, b, c = ac[best_lag - 1:best_lag + 2]
period = best_lag + 0.5 * (a - c) / (a - 2 * b + c)
bpm = 6000 / period

# dynamic-programming beat tracker (Ellis 2007)
alpha = 400
score = onset.copy(); back = -np.ones(len(onset), int)
for i in range(len(onset)):
    lo, hi = int(i - 2 * period), int(i - period / 2)
    if lo < 0: continue
    prev = np.arange(lo, hi)
    pen = -alpha * np.log((i - prev) / period) ** 2
    j = np.argmax(score[prev] + pen)
    score[i] += score[prev][j] + pen[j]; back[i] = prev[j]
tail = np.arange(len(onset) - int(period * 2), len(onset))
i = tail[np.argmax(score[tail])]
beats = []
while i >= 0:
    beats.append(i); i = back[i]
beats = np.array(beats[::-1]) * HOP / sr + NFFT / 2 / sr

# downbeat phase: beat position in bar with the most low-end
bl = np.array([low[int((t - NFFT / 2 / sr) * sr / HOP)] for t in beats])
phase = int(np.argmax([np.log1p(bl[p::4] * 100).mean() for p in range(4)]))
downbeats = beats[phase::4]

# sections: beat-synchronous features -> self-similarity novelty
idx = ((beats - NFFT / 2 / sr) * sr / HOP).astype(int)
def sync(F):
    return np.array([F[a:b].mean(0) for a, b in zip(idx[:-1], idx[1:])])
feat = np.hstack([sync(lm) / 3, sync(chroma / (chroma.sum(1, keepdims=True) + 1e-9)) * 2])
feat = (feat - feat.mean(0)) / (feat.std(0) + 1e-6)
feat /= np.linalg.norm(feat, axis=1, keepdims=True)
S = feat @ feat.T
K = 16
g = np.exp(-0.5 * (np.linspace(-2, 2, 2 * K)) ** 2)
ker = np.outer(g, g) * np.outer(np.r_[-np.ones(K), np.ones(K)], np.r_[-np.ones(K), np.ones(K)])
nov = np.zeros(len(S))
for i in range(K, len(S) - K):
    nov[i] = (S[i - K:i + K, i - K:i + K] * ker).sum()
nov = np.clip(nov, 0, None); nov /= nov.max()
peaks = [i for i in range(1, len(nov) - 1) if nov[i] >= nov[i - 1] and nov[i] > nov[i + 1] and nov[i] > 0.2]
sections = [float(beats[i]) for i in peaks]

# per-video-frame envelopes
t_hop = np.arange(frames) * HOP / sr + NFFT / 2 / sr
tv = np.arange(int(dur * FPS) + 1) / FPS
def env(v, k=3):
    v = smooth(v, k); v = np.interp(tv, t_hop, v); return v / np.percentile(v, 99.5)
loud = smooth(rms, 100); loud = np.interp(tv, t_hop, loud); loud /= loud.max()
envs = dict(rms=env(rms), low=env(np.log1p(low * 50)), high=env(np.log1p(high * 500)), onset=env(onset, 2), loud=loud)
np.savez(HERE / 'audio_env.npz', **{k: v.astype(np.float32) for k, v in envs.items()})

strong = [float(t_hop[i]) for i in range(2, frames - 2)
          if onset[i] == onset[i - 2:i + 3].max() and onset[i] > 0.35]
json.dump(dict(duration=dur, bpm=float(bpm), beats=[round(float(b), 4) for b in beats],
               downbeats=[round(float(b), 4) for b in downbeats], sections=sections,
               strong_onsets=[round(t, 3) for t in strong]), open(HERE / 'audio.json', 'w'), indent=0)

print(f'duration {dur:.2f}s  bpm {bpm:.2f}  beats {len(beats)}  downbeat phase {phase}')
print('section boundaries:', ' '.join(f'{s:.1f}' for s in sections))
print('first beats:', np.round(beats[:8], 2), 'first strong onset', strong[:3])

# overview plot
W, H = 2000, 520
im = Image.new('RGB', (W, H), (18, 18, 22)); d = ImageDraw.Draw(im)
def X(t): return t / dur * W
for k, (col, v, y0) in enumerate([((90, 160, 220), loud, 170), ((230, 120, 70), envs['low'], 300), ((200, 200, 200), envs['high'], 430)]):
    pts = [(X(t), y0 - 150 * min(vv, 1.2) / 1.2) for t, vv in zip(tv[::6], v[::6])]
    d.line(pts, fill=col, width=2)
nt = beats[:-1]
d.line([(X(t), 510 - 70 * v) for t, v in zip(nt, nov[:len(nt)])], fill=(120, 220, 140), width=2)
for s in sections: d.line([(X(s), 0), (X(s), H)], fill=(255, 220, 90), width=1); d.text((X(s) + 3, 2), f'{s:.1f}', fill=(255, 220, 90))
for t in range(0, int(dur), 10): d.text((X(t) + 2, H - 12), str(t), fill=(150, 150, 150)); d.line([(X(t), H - 16), (X(t), H)], fill=(150, 150, 150))
im.save(HERE / 'audio_overview.png')

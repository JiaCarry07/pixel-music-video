"""Isolate the lead vocal with Demucs (htdemucs) so lyrics can be aligned against singing only.
Runs in the Demucs venv, not system python:
    TORCH_HOME=$PWD/.torch .venv/bin/python separate.py
Reads _work/audio.wav (written by analyze.py), writes _lyrics/vocals.wav (PCM16)."""
from pathlib import Path
import numpy as np, soundfile as sf, torch
from demucs.pretrained import get_model
from demucs.apply import apply_model
from demucs.audio import convert_audio

HERE = Path(__file__).parent
x, sr = sf.read(HERE / '_work' / 'audio.wav', dtype='float32', always_2d=True)
model = get_model('htdemucs')
model.eval()
wav = convert_audio(torch.tensor(x.T), sr, model.samplerate, model.audio_channels)[None]
ref = wav.mean(1)
wav = (wav - ref.mean()) / ref.std()
with torch.no_grad():
    out = apply_model(model, wav, device='cpu', split=True, overlap=0.25, progress=True)[0]
out = out * ref.std() + ref.mean()
voc = out[model.sources.index('vocals')].numpy().T
(HERE / '_lyrics').mkdir(exist_ok=True)
sf.write(HERE / '_lyrics' / 'vocals.wav', np.clip(voc, -1, 1), model.samplerate, subtype='PCM_16')
print('saved _lyrics/vocals.wav', voc.shape, model.samplerate)

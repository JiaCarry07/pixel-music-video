#!/bin/bash
# One shared Demucs environment for every MV project (~500 MB): ~/.cache/pixel-mv/{venv,torch}.
# Afterwards, from a work dir:
#   TORCH_HOME=~/.cache/pixel-mv/torch ~/.cache/pixel-mv/venv/bin/python separate.py
set -euo pipefail
C="$HOME/.cache/pixel-mv"
mkdir -p "$C/torch/hub/checkpoints"
if [ ! -x "$C/venv/bin/python" ]; then
  python3 -m venv "$C/venv"
  "$C/venv/bin/pip" install -q --upgrade pip
  "$C/venv/bin/pip" install -q demucs soundfile
fi
# Fetch the htdemucs weights ourselves: torch.hub's own download can stop early and then fails
# its hash check. curl -C - resumes a partial file.
W="$C/torch/hub/checkpoints/955717e8-8726e21a.th"
curl -fL -C - --retry 5 -o "$W" https://dl.fbaipublicfiles.com/demucs/hybrid_transformer/955717e8-8726e21a.th || true
"$C/venv/bin/python" -c "import demucs, torch, soundfile; print('demucs', demucs.__version__, 'torch', torch.__version__)"
ls -la "$W"

#!/bin/zsh
# Stage 3 provisional Run A0: joint LoRA (Panda + Dragon + style + two-shots) on the 40 cleaned
# published-comic crops only (no synthetic data yet). FLUX.2 klein base 4B, 512^2, r16, q8, 1200 steps.
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
while pgrep -f 'gen_batch|cleanup_crops|mflux-train' >/dev/null; do sleep 60; done
~/.venvs/comic-workflow/bin/python scripts/licence_gate.py --train-config train/configs/A0-flux2-base4b-crops.json || exit 1  # licence gate before outputs are deleted
rm -rf train/out-A0
( sleep 90; R=$(/bin/ls -d runs/*train-A0-* | tail -1); $PY scripts/train_loss.py $R train/out-A0 --follow ) &
$PY scripts/run.py --project dpvd-lora --group runA --name train-A0-flux2-base4b-crops-512-r16 \
  --tag model=flux2-klein-base-4b --tag q=8 --tag res=512 --tag rank=16 --tag steps=1200 --tag data=published-crops-40 \
  --watch-dir train/out-A0 --stall-timeout 900 \
  --note "Run A0 (provisional): joint LoRA on cleaned published crops only; baseline before synthetic data" \
  -- ~/.venvs/comic-workflow/bin/mflux-train --config train/configs/A0-flux2-base4b-crops.json --mlx-cache-limit-gb 8
echo "[queueA0] exit=$?"; wait
R=$(/bin/ls -d runs/*train-A0-* | tail -1); /bin/cp -f train/configs/A0-flux2-base4b-crops.json $R/; /bin/cp -Rf train/out-A0/preview $R/ 2>/dev/null

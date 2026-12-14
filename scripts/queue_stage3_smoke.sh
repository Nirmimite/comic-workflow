#!/bin/zsh
# Stage 3 feasibility smoke test: does FLUX.2 klein base 4B LoRA training fit on 24 GB at 512^2?
# ~30 steps on the 10 reference crops (not a real LoRA). Runs after Stage 2 GPU work.
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
while pgrep -f 'queue_stage1|queue_stage2' >/dev/null; do sleep 60; done
while [[ ! -f runs/.fetched/black-forest-labs--FLUX.2-klein-base-4B ]]; do sleep 60; done
$PY scripts/run.py --project dpvd-lora --group smoke --name train-smoke-flux2-base4b-512-r16 \
  --tag model=flux2-klein-base-4b --tag q=8 --tag res=512 --tag rank=16 --tag grad_ckpt=yes --tag low_ram=yes \
  --watch-dir train/out-smoke --stall-timeout 900 \
  --note "Stage 3 smoke: memory/speed feasibility of local LoRA training on 24 GB" \
  -- ~/.venvs/comic-workflow/bin/mflux-train --config train/configs/smoke-flux2-base4b.json --mlx-cache-limit-gb 8
echo "[queue3] smoke exit=$?"

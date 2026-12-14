#!/bin/zsh
# Text-only (no reference images) on distilled FLUX.2 klein 4B: with the A0 LoRA vs without (prompt-only floor).
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
while pgrep -f 'gen_batch|mflux-train|cleanup_crops' >/dev/null; do sleep 60; done
LORA=train/loras/A0-step0001200.safetensors
for variant in lora nolora; do
  extra=(); [[ $variant == lora ]] && extra=(--lora $LORA)
  $PY scripts/run.py --project dpvd-lora --group runA-eval --watch-dir '{run_dir}/out' \
    --name A0-flux2-4b-q8-norefs-$variant --tag model=flux2-klein-4b --tag q=8 --tag mode=norefs --tag lora=$variant \
    --note "Text-only eval set ($variant): does the LoRA alone carry identity?" \
    -- $PY scripts/gen_batch.py --model flux2-4b -q 8 --refs-per-char-zero $extra --out '{run_dir}/out'
  echo "[norefs] $variant exit=$?"
  nice $PY eval/score.py $(/bin/ls -d runs/*A0-flux2-4b-q8-norefs-$variant | tail -1) | tail -1
done

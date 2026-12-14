#!/bin/zsh
# Evaluate Run A0 on the held-out eval set with distilled FLUX.2 klein 4B (4 steps) + the LoRA:
#   (1) LoRA + 2 refs/char (compare to flux2-4b-q8-refs)   (2) LoRA only, no refs (does the LoRA carry identity?)
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
while pgrep -f 'queue_stage3_A0.sh|mflux-train' >/dev/null; do sleep 60; done
CK=$(/bin/ls train/out-A0/checkpoints/*_checkpoint.zip(N) | tail -1)
[[ -z $CK ]] && { echo "[A0eval] no checkpoint, skipping"; exit 1; }
STEP=${${CK:t}%%_*}; mkdir -p train/loras
LORA=train/loras/A0-step$STEP.safetensors
unzip -p $CK "${STEP}_adapter.safetensors" > $LORA; echo "[A0eval] lora=$LORA ($(du -h $LORA | cut -f1))"
for mode in refs norefs; do
  extra=(); [[ $mode == norefs ]] && extra=(--refs-per-char-zero)
  $PY scripts/run.py --project dpvd-lora --group runA-eval --watch-dir '{run_dir}/out' \
    --name A0-step$STEP-flux2-4b-q8-$mode --tag model=flux2-klein-4b --tag q=8 --tag lora=A0-step$STEP --tag mode=$mode \
    --note "Run A0 LoRA on distilled 4B, eval set, $mode" \
    -- $PY scripts/gen_batch.py --model flux2-4b -q 8 --lora $LORA $extra --out '{run_dir}/out'
  echo "[A0eval] $mode exit=$?"
done
for R in $(/bin/ls -d runs/*A0-step$STEP-*); do nice $PY eval/score.py $R | tail -1; done

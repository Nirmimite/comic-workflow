#!/bin/zsh
# Run A1: joint LoRA on the 70 approved images (40 cleaned published crops + 30 local FLUX 3 fill),
# then the same eval as A0 (with refs, and text-only) so A0 -> A1 isolates the effect of the fill data.
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
while pgrep -f 'gen_batch|mflux-train|cleanup_crops|queue_stage3_norefs' >/dev/null; do sleep 60; done
~/.venvs/comic-workflow/bin/python scripts/licence_gate.py --train-config train/configs/A1-flux2-base4b-approved.json || exit 1  # licence gate before outputs are deleted
rm -rf train/out-A1
( sleep 90; R=$(/bin/ls -d runs/*train-A1-* | tail -1); $PY scripts/train_loss.py $R train/out-A1 --follow ) &
$PY scripts/run.py --project dpvd-lora --group runA --name train-A1-flux2-base4b-approved70-512-r16 \
  --tag model=flux2-klein-base-4b --tag q=8 --tag res=512 --tag rank=16 --tag steps=1540 --tag data=approved-70 \
  --watch-dir train/out-A1 --stall-timeout 900 \
  --note "Run A1: joint LoRA on 70 approved images (data/manifest.jsonl)" \
  -- ~/.venvs/comic-workflow/bin/mflux-train --config train/configs/A1-flux2-base4b-approved.json --mlx-cache-limit-gb 8
echo "[A1] train exit=$?"; wait
R=$(/bin/ls -d runs/*train-A1-* | tail -1)
/bin/cp -f train/configs/A1-flux2-base4b-approved.json data/manifest.jsonl $R/; /bin/cp -Rf train/out-A1/preview $R/ 2>/dev/null
CK=$(/bin/ls train/out-A1/checkpoints/*_checkpoint.zip(N) | tail -1); [[ -z $CK ]] && { echo "[A1] no checkpoint"; exit 1; }
STEP=${${CK:t}%%_*}; LORA=train/loras/A1-step$STEP.safetensors
unzip -p $CK "${STEP}_adapter.safetensors" > $LORA; echo "[A1] lora=$LORA"
for mode in refs norefs; do
  extra=(); [[ $mode == norefs ]] && extra=(--refs-per-char-zero)
  $PY scripts/run.py --project dpvd-lora --group runA-eval --watch-dir '{run_dir}/out' \
    --name A1-step$STEP-flux2-4b-q8-$mode --tag model=flux2-klein-4b --tag q=8 --tag lora=A1-step$STEP --tag mode=$mode \
    --note "Run A1 LoRA on distilled 4B, eval set, $mode" \
    -- $PY scripts/gen_batch.py --model flux2-4b -q 8 --lora $LORA $extra --out '{run_dir}/out'
  echo "[A1] eval $mode exit=$?"
  nice $PY eval/score.py $(/bin/ls -d runs/*A1-step$STEP-flux2-4b-q8-$mode | tail -1) | tail -1
done

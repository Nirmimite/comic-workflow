#!/bin/zsh
# Run A4: A3 images (365) with captions that name visible props (VLM audit) + 40 published crops repeated 3x
# (445 files; published share 11% -> 27%). Same recipe; 3 epochs = 1335 steps; eval @1320 with short2 prompts.
# Waits for the A3 eval queue (one GPU job at a time).
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
while pgrep -f 'gen_batch|mflux-train|preview_guidance_probe|queue_stage3_A3' >/dev/null; do sleep 60; done
~/.venvs/comic-workflow/bin/python scripts/licence_gate.py --train-config train/configs/A4-flux2-base4b-clean.json || exit 1  # licence gate before outputs are deleted
rm -rf train/out-A4
( sleep 90; R=$(/bin/ls -d runs/*train-A4-* | tail -1); $PY scripts/train_loss.py $R train/out-A4 --follow ) &
for attempt in 1 2; do
  $PY scripts/run.py --project dpvd-lora --group runA --name train-A4-flux2-base4b-clean445-512-r16 \
    --tag model=flux2-klein-base-4b --tag q=8 --tag res=512 --tag rank=16 --tag steps=1335 --tag data=clean-445-pub3x-props \
    --watch-dir train/out-A4 --stall-timeout 900 \
    --note "Run A4: A3 data with prop captions + published crops 3x (445 files)" \
    -- ~/.venvs/comic-workflow/bin/mflux-train --config train/configs/A4-flux2-base4b-clean.json --mlx-cache-limit-gb 8
  code=$?; echo "[A4] train attempt $attempt exit=$code"
  [[ -f train/out-A4/checkpoints/0001320_checkpoint.zip ]] && break
done
wait
R=$(/bin/ls -d runs/*train-A4-* | tail -1)
/bin/cp -f train/configs/A4-flux2-base4b-clean.json data/manifest.jsonl $R/; /bin/cp -Rf train/out-A4/preview $R/ 2>/dev/null
STEP=0001320; CK=train/out-A4/checkpoints/${STEP}_checkpoint.zip; LORA=train/loras/A4-step$STEP.safetensors
[[ -f $CK ]] || { echo "[A4] no step-1320 checkpoint"; exit 1; }
unzip -p $CK "${STEP}_adapter.safetensors" > $LORA; [[ -s $LORA ]] || { echo "[A4] extract failed"; exit 1; }
for L in A4; do for mode in norefs refs; do
  extra=(); [[ $mode == norefs ]] && extra=(--refs-per-char-zero)
  for attempt in 1 2; do
    $PY scripts/run.py --project dpvd-lora --group runA-eval-short --watch-dir '{run_dir}/out' \
      --name $L-step$STEP-flux2-4b-q8-short2-$mode --tag lora=$L-step$STEP --tag mode=$mode --tag prompt=short2 \
      --note "$L@1320, eval set, short prompt + 'no speech bubbles, no logos', $mode" \
      -- $PY scripts/gen_batch.py --model flux2-4b -q 8 --lora train/loras/$L-step$STEP.safetensors --short-prompt $extra --out '{run_dir}/out'
    code=$?; echo "[A4q] $L $mode attempt $attempt exit=$code"; (( code == 0 )) && break
  done
  nice $PY eval/score.py $(/bin/ls -d runs/*$L-step$STEP-flux2-4b-q8-short2-$mode | tail -1) | tail -1
done; done
$PY scripts/build_gallery.py
echo "[A4] all done"

#!/bin/zsh
# Run A3: A2 data (161) + 204 approved batch-05 cells (NB3 108, Hunyuan 96) = 365 images. Same recipe as A1/A2
# (512², r16, q8, LR 1e-4); 4 epochs = 1460 steps; previews now at CFG 3.5 / 28 steps (guidance only affects previews).
# Eval at step 1320 (equal steps vs A1/A2) with short prompts (now ending "no text, no speech bubbles, no logos"),
# text-only + refs. A2@1320 is re-run with the same short2 prompt so the comparison is like for like.
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
while pgrep -f 'gen_batch|mflux-train|preview_guidance_probe' >/dev/null; do sleep 60; done
~/.venvs/comic-workflow/bin/python scripts/licence_gate.py --train-config train/configs/A3-flux2-base4b-approved-teacher2.json || exit 1  # licence gate before outputs are deleted
rm -rf train/out-A3
( sleep 90; R=$(/bin/ls -d runs/*train-A3-* | tail -1); $PY scripts/train_loss.py $R train/out-A3 --follow ) &
for attempt in 1 2; do
  $PY scripts/run.py --project dpvd-lora --group runA --name train-A3-flux2-base4b-approved365-512-r16 \
    --tag model=flux2-klein-base-4b --tag q=8 --tag res=512 --tag rank=16 --tag steps=1460 --tag data=approved-365-teacher2 \
    --watch-dir train/out-A3 --stall-timeout 900 \
    --note "Run A3: A2 data + 204 approved batch-05 cells (NB3 + Hunyuan); previews cfg 3.5" \
    -- ~/.venvs/comic-workflow/bin/mflux-train --config train/configs/A3-flux2-base4b-approved-teacher2.json --mlx-cache-limit-gb 8
  code=$?; echo "[A3] train attempt $attempt exit=$code"
  [[ -f train/out-A3/checkpoints/0001320_checkpoint.zip ]] && break
done
wait
R=$(/bin/ls -d runs/*train-A3-* | tail -1)
/bin/cp -f train/configs/A3-flux2-base4b-approved-teacher2.json data/manifest.jsonl $R/; /bin/cp -Rf train/out-A3/preview $R/ 2>/dev/null
STEP=0001320; CK=train/out-A3/checkpoints/${STEP}_checkpoint.zip; LORA=train/loras/A3-step$STEP.safetensors
[[ -f $CK ]] || { echo "[A3] no step-1320 checkpoint"; exit 1; }
unzip -p $CK "${STEP}_adapter.safetensors" > $LORA; [[ -s $LORA ]] || { echo "[A3] extract failed"; exit 1; }
for L in A3 A2; do for mode in norefs refs; do
  extra=(); [[ $mode == norefs ]] && extra=(--refs-per-char-zero)
  for attempt in 1 2; do
    $PY scripts/run.py --project dpvd-lora --group runA-eval-short --watch-dir '{run_dir}/out' \
      --name $L-step$STEP-flux2-4b-q8-short2-$mode --tag lora=$L-step$STEP --tag mode=$mode --tag prompt=short2 \
      --note "$L@1320, eval set, short prompt + 'no speech bubbles, no logos', $mode" \
      -- $PY scripts/gen_batch.py --model flux2-4b -q 8 --lora train/loras/$L-step$STEP.safetensors --short-prompt $extra --out '{run_dir}/out'
    code=$?; echo "[A3q] $L $mode attempt $attempt exit=$code"; (( code == 0 )) && break
  done
  nice $PY eval/score.py $(/bin/ls -d runs/*$L-step$STEP-flux2-4b-q8-short2-$mode | tail -1) | tail -1
done; done
$PY scripts/build_gallery.py
echo "[A3] all done"

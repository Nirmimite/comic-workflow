#!/bin/zsh
# Run A2: A1's 70 images + 91 approved teacher-model cells (Hunyuan 3.5 / Nano Banana 3 / Seedream 5.5 / FLUX 3.1),
# same recipe as A1 (512², r16, q8, LR 1e-4). 161 imgs x 9 epochs = 1449 steps; eval at step 1320 = A1's chosen
# checkpoint, so A1@1320 vs A2@1320 isolates the teacher data at equal step count. refs + text-only.
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
while pgrep -f 'gen_batch|mflux-train|queue_A1_1320' >/dev/null; do sleep 60; done
~/.venvs/comic-workflow/bin/python scripts/licence_gate.py --train-config train/configs/A2-flux2-base4b-approved-teacher.json || exit 1  # licence gate before outputs are deleted
rm -rf train/out-A2
( sleep 90; R=$(/bin/ls -d runs/*train-A2-* | tail -1); $PY scripts/train_loss.py $R train/out-A2 --follow ) &
for attempt in 1 2; do
  $PY scripts/run.py --project dpvd-lora --group runA --name train-A2-flux2-base4b-approved161-512-r16 \
    --tag model=flux2-klein-base-4b --tag q=8 --tag res=512 --tag rank=16 --tag steps=1449 --tag data=approved-161-teacher \
    --watch-dir train/out-A2 --stall-timeout 900 \
    --note "Run A2: A1 data + 91 approved teacher cells (OpenRouter batch-02/03)" \
    -- ~/.venvs/comic-workflow/bin/mflux-train --config train/configs/A2-flux2-base4b-approved-teacher.json --mlx-cache-limit-gb 8
  code=$?; echo "[A2] train attempt $attempt exit=$code"
  [[ -f train/out-A2/checkpoints/0001320_checkpoint.zip ]] && break
done
wait
R=$(/bin/ls -d runs/*train-A2-* | tail -1)
/bin/cp -f train/configs/A2-flux2-base4b-approved-teacher.json data/manifest.jsonl $R/; /bin/cp -Rf train/out-A2/preview $R/ 2>/dev/null
STEP=0001320; CK=train/out-A2/checkpoints/${STEP}_checkpoint.zip; LORA=train/loras/A2-step$STEP.safetensors
[[ -f $CK ]] || { echo "[A2] no step-1320 checkpoint"; exit 1; }
unzip -p $CK "${STEP}_adapter.safetensors" > $LORA; [[ -s $LORA ]] || { echo "[A2] extract failed"; exit 1; }
echo "[A2] lora=$LORA"
for mode in refs norefs; do
  extra=(); [[ $mode == norefs ]] && extra=(--refs-per-char-zero)
  for attempt in 1 2; do
    $PY scripts/run.py --project dpvd-lora --group runA-eval --watch-dir '{run_dir}/out' \
      --name A2-step$STEP-flux2-4b-q8-$mode --tag model=flux2-klein-4b --tag q=8 --tag lora=A2-step$STEP --tag mode=$mode \
      --note "Run A2 (teacher data) checkpoint 1320 on distilled 4B, eval set, $mode" \
      -- $PY scripts/gen_batch.py --model flux2-4b -q 8 --lora $LORA $extra --out '{run_dir}/out'
    code=$?; echo "[A2] eval $mode attempt $attempt exit=$code"; (( code == 0 )) && break
  done
  nice $PY eval/score.py $(/bin/ls -d runs/*A2-step$STEP-flux2-4b-q8-$mode | tail -1) | tail -1
done
$PY scripts/build_gallery.py
echo "[A2] all done"

#!/bin/zsh
# Run A5: data-A5 (scripts/build_data_A5.py): anatomy-flagged teacher cells dropped (98), coarse views recaptioned from the
# VLM audit (53), class nouns after triggers; published crops 3x. 347 files, 4 epochs = 1388 steps; eval @1320 short3
# (= short2 + class nouns). One GPU job at a time.
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
while pgrep -f 'gen_batch|mflux-train|preview_guidance_probe|queue_stage3_A4' >/dev/null; do sleep 60; done
~/.venvs/comic-workflow/bin/python scripts/licence_gate.py --train-config train/configs/A5-flux2-base4b-recaptioned.json || exit 1  # licence gate before outputs are deleted
rm -rf train/out-A5
( sleep 90; R=$(/bin/ls -d runs/*train-A5-* | tail -1); $PY scripts/train_loss.py $R train/out-A5 --follow ) &
for attempt in 1 2; do
  $PY scripts/run.py --project dpvd-lora --group runA --name train-A5-flux2-base4b-recap347-512-r16 \
    --tag model=flux2-klein-base-4b --tag q=8 --tag res=512 --tag rank=16 --tag steps=1388 --tag data=recap-347-viewfix-classnouns \
    --watch-dir train/out-A5 --stall-timeout 900 \
    --note "Run A5: anatomy-flagged teacher cells dropped, views recaptioned from audit, class nouns (347 files)" \
    -- ~/.venvs/comic-workflow/bin/mflux-train --config train/configs/A5-flux2-base4b-recaptioned.json --mlx-cache-limit-gb 8
  code=$?; echo "[A5] train attempt $attempt exit=$code"
  [[ -f train/out-A5/checkpoints/0001320_checkpoint.zip ]] && break
done
wait
R=$(/bin/ls -d runs/*train-A5-* | tail -1)
/bin/cp -f train/configs/A5-flux2-base4b-recaptioned.json data/manifest.jsonl $R/; /bin/cp -Rf train/out-A5/preview $R/ 2>/dev/null
STEP=0001320; CK=train/out-A5/checkpoints/${STEP}_checkpoint.zip; LORA=train/loras/A5-step$STEP.safetensors
[[ -f $CK ]] || { echo "[A5] no step-1320 checkpoint"; exit 1; }
unzip -p $CK "${STEP}_adapter.safetensors" > $LORA; [[ -s $LORA ]] || { echo "[A5] extract failed"; exit 1; }
for L in A5; do for mode in norefs refs; do
  extra=(); [[ $mode == norefs ]] && extra=(--refs-per-char-zero)
  for attempt in 1 2; do
    $PY scripts/run.py --project dpvd-lora --group runA-eval-short --watch-dir '{run_dir}/out' \
      --name $L-step$STEP-flux2-4b-q8-short3-$mode --tag lora=$L-step$STEP --tag mode=$mode --tag prompt=short3 \
      --note "$L@1320, eval set, short prompt with class nouns, $mode" \
      -- $PY scripts/gen_batch.py --model flux2-4b -q 8 --lora train/loras/$L-step$STEP.safetensors --short-prompt --class-nouns $extra --out '{run_dir}/out'
    code=$?; echo "[A5q] $L $mode attempt $attempt exit=$code"; (( code == 0 )) && break
  done
  nice $PY eval/score.py $(/bin/ls -d runs/*$L-step$STEP-flux2-4b-q8-short3-$mode | tail -1) | tail -1
done; done
$PY scripts/build_gallery.py
echo "[A5] all done"

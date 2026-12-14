#!/bin/zsh
# 1) Run A1 earlier checkpoint (step 1320) on the eval set, refs + text-only, to compare with step 1540
#    (previews suggested 1100-1320 hold rear views better and have less shoulder clutter).
# 2) Re-score every run with CLIPScore added (CPU; after GPU work so memory stays free), then rebuild the gallery.
# Runs after the FLUX 3 two-shot queue (one GPU job at a time).
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
while pgrep -f 'queue_twoshots_flux3|gen_batch|mflux-train' >/dev/null; do sleep 60; done
STEP=0001320; CK=train/out-A1/checkpoints/${STEP}_checkpoint.zip; LORA=train/loras/A1-step$STEP.safetensors
[[ -f $LORA ]] || unzip -p $CK "${STEP}_adapter.safetensors" > $LORA
[[ -s $LORA ]] || { echo "[1320] adapter extract failed"; exit 1; }
echo "[1320] lora=$LORA"
for mode in refs norefs; do
  extra=(); [[ $mode == norefs ]] && extra=(--refs-per-char-zero)
  for attempt in 1 2; do
    $PY scripts/run.py --project dpvd-lora --group runA-eval --watch-dir '{run_dir}/out' \
      --name A1-step$STEP-flux2-4b-q8-$mode --tag model=flux2-klein-4b --tag q=8 --tag lora=A1-step$STEP --tag mode=$mode \
      --note "Run A1 checkpoint 1320 on distilled 4B, eval set, $mode (checkpoint choice vs 1540)" \
      -- $PY scripts/gen_batch.py --model flux2-4b -q 8 --lora $LORA $extra --out '{run_dir}/out'
    code=$?; echo "[1320] eval $mode attempt $attempt exit=$code"; (( code == 0 )) && break
  done
  nice $PY eval/score.py $(/bin/ls -d runs/*A1-step$STEP-flux2-4b-q8-$mode | tail -1) | tail -1
done
echo "[clip] rescoring all runs with CLIPScore"
nice $PY eval/score.py --all --no-trackio | tail -20
$PY scripts/build_gallery.py
echo "[1320] all done"

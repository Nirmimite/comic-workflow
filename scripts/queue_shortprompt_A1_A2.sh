#!/bin/zsh
# Eval A1@1320 vs A2@1320 with training-caption-style prompts (--short-prompt), text-only and refs.
# Probe showed the long canon prompt hides the LoRA's view control (rear views appear with short prompts).
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
while pgrep -f 'gen_batch|mflux-train' >/dev/null; do sleep 60; done
for L in A1 A2; do for mode in norefs refs; do
  extra=(); [[ $mode == norefs ]] && extra=(--refs-per-char-zero)
  for attempt in 1 2; do
    $PY scripts/run.py --project dpvd-lora --group runA-eval-short --watch-dir '{run_dir}/out' \
      --name $L-step0001320-flux2-4b-q8-short-$mode --tag lora=$L-step0001320 --tag mode=$mode --tag prompt=short \
      --note "$L@1320, eval set with short caption-style prompts, $mode" \
      -- $PY scripts/gen_batch.py --model flux2-4b -q 8 --lora train/loras/$L-step0001320.safetensors --short-prompt $extra --out '{run_dir}/out'
    code=$?; echo "[short] $L $mode attempt $attempt exit=$code"; (( code == 0 )) && break
  done
  nice $PY eval/score.py $(/bin/ls -d runs/*$L-step0001320-flux2-4b-q8-short-$mode | tail -1) | tail -1
done; done
$PY scripts/build_gallery.py
echo "[short] all done"

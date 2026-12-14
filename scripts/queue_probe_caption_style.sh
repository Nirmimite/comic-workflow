#!/bin/zsh
# Probe: are A2's view failures a prompt-format mismatch? Short training-style captions, text-only, A1 vs A2 @1320.
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
for L in A1 A2; do
  $PY scripts/run.py --project dpvd-lora --group probe --watch-dir '{run_dir}/out' \
    --name probe-capstyle-$L-step0001320 --tag lora=$L-step0001320 --tag mode=norefs \
    --note "caption-style prompts (training format), text-only, $L@1320" \
    -- $PY scripts/gen_batch.py --model flux2-4b -q 8 --lora train/loras/$L-step0001320.safetensors \
       --refs-per-char-zero --prompts data/prompts/probe/caption-style.jsonl --seeds 7 42 --out '{run_dir}/out'
  echo "[probe] $L exit=$?"
done

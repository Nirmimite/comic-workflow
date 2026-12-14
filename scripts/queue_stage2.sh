#!/bin/zsh
# Stage 2 GPU work, after all Stage 1 baselines. One GPU job at a time.
# Local dataset fill: FLUX 3 (best Stage 1 two-shot behaviour so far) on prompt pack batch-01, 2 seeds.
# Output lands in runs/<id>/fill and is copied to data/incoming/flux/ for human approval.
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
while pgrep -f 'queue_stage1' >/dev/null; do sleep 60; done
$PY scripts/run.py --project dpvd-data --group fill-batch-01 --name flux3-q8-fill-b01 \
  --tag model=flux3-image-klein --tag q=8 --tag pack=batch-01 --watch-dir '{run_dir}/fill' \
  --note "Stage 2: local coverage fill for batch-01 cells (15 prompts x 2 seeds); human approval required" \
  -- $PY scripts/gen_batch.py --model flux3 -q 8 --prompts data/prompts/batch-01.jsonl --seeds 1 2 --out '{run_dir}/fill'
code=$?; echo "[queue2] fill exit=$code"
R=$(/bin/ls -d runs/*flux3-q8-fill-b01 | tail -1)
mkdir -p data/incoming/flux && /bin/cp -f $R/fill/*.png $R/fill/*.json data/incoming/flux/ 2>/dev/null
echo "[queue2] copied $(/bin/ls data/incoming/flux/*.png 2>/dev/null | wc -l | tr -d ' ') images to data/incoming/flux"

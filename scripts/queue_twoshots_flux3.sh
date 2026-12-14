#!/bin/zsh
# Two-shot track: FLUX 3 Klein + refs + bounding boxes on all 10 two-shot scenarios (e07-e16), 3 seeds,
# plus the no-bbox control on the 6 new scenarios. Runs after Run A1 (GPU one job at a time).
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
while pgrep -f 'queue_stage3_A1|gen_batch|mflux-train' >/dev/null; do sleep 60; done
DUO=(e07 e08 e09 e10 e11 e12 e13 e14 e15 e16)
$PY scripts/run.py --project dpvd-baselines --group twoshots --watch-dir '{run_dir}/out' \
  --name flux3-q8-refs-bbox-duo10-3seeds --tag model=flux3-image-klein --tag q=8 --tag bbox=yes --tag seeds=3 \
  --note "Two-shot track: FLUX 3 + refs + bboxes, 10 two-shot scenarios x seeds 7/42/123" \
  -- $PY scripts/gen_batch.py --model flux3 -q 8 --bbox --only $DUO --seeds 7 42 123 --out '{run_dir}/out'
echo "[twoshots] bbox exit=$?"
nice $PY eval/score.py $(/bin/ls -d runs/*flux3-q8-refs-bbox-duo10-3seeds | tail -1) | tail -1
$PY scripts/run.py --project dpvd-baselines --group twoshots --watch-dir '{run_dir}/out' \
  --name flux3-q8-refs-nobbox-duo-v2 --tag model=flux3-image-klein --tag q=8 --tag bbox=no \
  --note "Control: FLUX 3 + refs without bboxes on the 6 new two-shot scenarios" \
  -- $PY scripts/gen_batch.py --model flux3 -q 8 --only e11 e12 e13 e14 e15 e16 --seeds 7 42 123 --out '{run_dir}/out'
echo "[twoshots] nobbox exit=$?"
nice $PY eval/score.py $(/bin/ls -d runs/*flux3-q8-refs-nobbox-duo-v2 | tail -1) | tail -1

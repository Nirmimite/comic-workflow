#!/bin/zsh
# FLUX.2 klein 9B baseline: last in the GPU line, whenever its (slow) download completes.
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
while [[ ! -f runs/.fetched/black-forest-labs--FLUX.2-klein-9B ]]; do sleep 60; done
while pgrep -f 'queue_stage1|queue_stage2|queue_stage3' >/dev/null; do sleep 60; done
$PY scripts/run.py --project dpvd-baselines --group stage1 --watch-dir '{run_dir}/out' \
    --name flux2-9b-q6-refs --tag model=flux2-klein-9b --tag q=6 --tag bbox=no \
    --note "Stage 1: no training; q6 because q8 9B + 8B encoder risks swap on 24 GB" \
    -- $PY scripts/gen_batch.py --model flux2-9b -q 6 --out '{run_dir}/out'
echo "[queue9b] exit=$?"

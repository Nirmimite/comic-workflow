#!/bin/zsh
# Stage 1 baseline queue: waits for model downloads, then runs models one at a time (24 GB can't hold two).
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
wait_for() { while [[ ! -f runs/.fetched/$1 ]]; do sleep 30; done; }
run() { $PY scripts/run.py --project dpvd-baselines --group stage1 --watch-dir '{run_dir}/out' "$@"; echo "[queue] $2 exit=$?"; }
wait_for black-forest-labs--FLUX.2-klein-4B
run --name flux2-4b-q8-refs --tag model=flux2-klein-4b --tag q=8 --tag bbox=no \
    --note "Stage 1: no training, 2 refs/char, 10 held-out scenarios x 2 seeds" \
    -- $PY scripts/gen_batch.py --model flux2-4b -q 8 --out '{run_dir}/out'
wait_for black-forest-labs--flux-3-image-klein
run --name flux3-q8-refs --tag model=flux3-image-klein --tag q=8 --tag bbox=no \
    --note "Stage 1: no training, 2 refs/char, 10 held-out scenarios x 2 seeds" \
    -- $PY scripts/gen_batch.py --model flux3 -q 8 --out '{run_dir}/out'
run --name flux3-q8-refs-bbox --tag model=flux3-image-klein --tag q=8 --tag bbox=yes \
    --note "Stage 1: FLUX 3 two-shots with bounding boxes in the prompt" \
    -- $PY scripts/gen_batch.py --model flux3 -q 8 --bbox --only e07 e08 e09 e10 --out '{run_dir}/out'
echo "[queue] stage1 done"

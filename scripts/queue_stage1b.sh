#!/bin/zsh
# Stage 1b: Qwen-Image-2.1 baseline right after Stage 1 (its weights are already local).
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
while pgrep -f 'queue_stage1.sh' >/dev/null; do sleep 30; done
while [[ ! -f runs/.fetched/Qwen--Qwen-Image-2.1 ]]; do sleep 30; done
$PY scripts/run.py --project dpvd-baselines --group stage1 --watch-dir '{run_dir}/out' \
    --name qwen21-q4-refs --tag model=qwen-image-2.1 --tag q=4 --tag bbox=no \
    --note "Stage 1: no training, base model default steps, guidance 1; q4 per ~14 GB estimate" \
    -- $PY scripts/gen_batch.py --model qwen21 -q 4 --out '{run_dir}/out'
echo "[queue] qwen21-q4-refs exit=$?"

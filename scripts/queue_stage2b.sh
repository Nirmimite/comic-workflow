#!/bin/zsh
# Stage 2b GPU: remove bubbles/lettering from all published-comic crops (FLUX 3 edit). After Stage 2 fill.
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
while pgrep -f 'queue_stage1|queue_stage2.sh' >/dev/null; do sleep 60; done
for try in 1 2 3; do   # cleanup_crops.py skips finished images, so a retry resumes where it stopped
  $PY scripts/run.py --project dpvd-data --group cleanup --name flux3-q8-cleanup-crops-try$try \
    --tag model=flux3-image-klein --tag q=8 --tag kind=cleanup --watch-dir data/crops_clean \
    --note "Stage 2b: strip bubbles/text from 43 published-comic crops; originals untouched" \
    -- $PY scripts/cleanup_crops.py -q 8
  code=$?; echo "[queue2b] cleanup try=$try exit=$code"; (( code == 0 )) && break
done

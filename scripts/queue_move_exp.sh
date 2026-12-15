#!/bin/bash
# fixes-2 issue 1: two-shot move/resize, old blend vs remove-then-paste (plan-loop-fixes-2.md, Codex 2026-12-15)
cd "$(dirname "$0")/.."
PY=~/.venvs/comic-workflow/bin/python
P3=runs/007-finish-v3/tone/007-p3-duo-new-paradigm__s1__op-s1__op-s1__tone.png
for M in ${METHODS:-blend remove-paste}; do
  $PY scripts/run.py --project dpvd-loop --group move-exp --name "duo-p3-$M" \
    --note "two-shot move/resize via $M, 4 seeds x 1 round, independent, restore" -- \
    $PY scripts/iterate.py --start $P3 --chars panda --chars dragon --candidates 4 --rounds 1 \
      --independent --restore --move-method $M --out runs/move-exp/$M \
      --instruct "move the panda to the left" --instruct "move the dragon to the right" \
      --instruct "make the panda a little smaller"
done

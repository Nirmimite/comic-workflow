#!/bin/bash
# Layered panels Phase 2 (notes/plan-layered-panels.md + Codex revision 6): blend vs layer moves from the SAME locked start
# (Phase 1 composite plate-flux3__s1__none, coherent in the blind Phase 1 sheet). Same 3 instructions as move-exp,
# same dx/scale (candidates()), 1 round, independent, restore, judge = LOOP_JUDGE.
# Codex (codex-review-layers-phase2.md): blend has 4 candidates vs 1 for deterministic layers-none -> report the
# per-candidate good rate (primary), blend seed 101 alone vs layers-none (1 vs 1), and blend best-of-4 separately.
cd "$(dirname "$0")/.."
PY=~/.venvs/comic-workflow/bin/python
C=runs/layers/phase1/compose
S=$C/plate-flux3__s1__none.png
M=$C/plate-flux3__s1__layers.json
run() { name=$1; shift
  $PY scripts/run.py --project dpvd-loop --group layers --name "phase2-$name" --note "layered P3 start, move method $name" -- \
    $PY scripts/iterate.py --start $S --chars panda --chars dragon --rounds 1 --independent --restore \
      --out runs/layers/phase2/$name "$@" \
      --instruct "move the panda to the left" --instruct "move the dragon to the right" \
      --instruct "make the panda a little smaller" || exit 1; }
run blend --move-method blend --candidates 4
run layers-none --move-method layers --layers $M --candidates 1
run layers-band --move-method layers --layers $M --layer-harmonize band --candidates 4

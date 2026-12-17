#!/bin/bash
# Layered panels Phase 3 v2 (notes/plan-layers-phase3.md "v2", Codex-reviewed): layers arm only, expressions + gesture,
# character-pixel tone + gesture keeps the face. Blend candidates are reused from v1.
cd "$(dirname "$0")/.."
PY=~/.venvs/comic-workflow/bin/python
run() { scene=$1 start=$2; shift 2
  M=${start%__none.png}__layers.json
  $PY scripts/run.py --project dpvd-loop --group layers --name "phase3v2-$scene-layers" --note "Phase 3 v2 $scene layers (char tone)" -- \
    $PY scripts/iterate.py --start $start --chars panda --chars dragon --rounds 1 --independent --restore --candidates 4 \
      --out runs/layers/phase3/$scene/layers-v2 --move-method layers --layers $M --layer-edit-version 2 "$@" || exit 1
  $PY scripts/check_layer_exact.py runs/layers/phase3/$scene/layers-v2 $M > runs/layers/phase3/$scene/exactness-v2.log || exit 1; }
# step numbers must match v1 (3 = smile, 4 = surprised, 5 = gesture): steps 1-2 are the deterministic removals, unchanged
I=(--instruct "remove the panda" --instruct "remove the dragon" --instruct "make the panda smile" --instruct "make the dragon look surprised")
run p3 runs/layers/phase1/compose/plate-flux3__s1__none.png "${I[@]}"
run s2 runs/layers/s2/compose/plate-flux3__s1__none.png "${I[@]}" --instruct "make the panda point up at the screen"

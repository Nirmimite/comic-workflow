#!/bin/bash
# Layered panels Phase 3 (notes/plan-layers-phase3.md, Codex-reviewed): layer-local removals / expressions (+ one
# exploratory gesture on S2) vs blend, same starts as Phase 2. Sequential, one model in memory at a time.
cd "$(dirname "$0")/.."
PY=~/.venvs/comic-workflow/bin/python
run() { scene=$1 start=$2 arm=$3; shift 3
  M=${start%__none.png}__layers.json
  if [ "$arm" = layers ]; then extra=(--move-method layers --layers $M); else extra=(--move-method blend); fi
  $PY scripts/run.py --project dpvd-loop --group layers --name "phase3-$scene-$arm" --note "Phase 3 $scene, $arm arm" -- \
    $PY scripts/iterate.py --start $start --chars panda --chars dragon --rounds 1 --independent --restore --candidates 4 \
      --out runs/layers/phase3/$scene/$arm "${extra[@]}" "$@" || exit 1; }
I=(--instruct "remove the panda" --instruct "remove the dragon" --instruct "make the panda smile" --instruct "make the dragon look surprised")
P3S=runs/layers/phase1/compose/plate-flux3__s1__none.png
S2S=runs/layers/s2/compose/plate-flux3__s1__none.png
run p3 $P3S layers "${I[@]}"
run s2 $S2S layers "${I[@]}" --instruct "make the panda point up at the screen"
for sc in p3 s2; do
  m=$([ $sc = p3 ] && echo ${P3S%__none.png} || echo ${S2S%__none.png})__layers.json
  $PY scripts/check_layer_exact.py runs/layers/phase3/$sc/layers $m > runs/layers/phase3/$sc/exactness.log || exit 1
done
[ -n "$LAYERS_ONLY" ] && exit 0
run p3 $P3S blend "${I[@]}"
run s2 $S2S blend "${I[@]}" --instruct "make the panda point up at the screen"

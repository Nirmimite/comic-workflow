#!/bin/bash
# Layered panels, second scene (notes/plan-layered-panels.md "Second scene"). Target + layer picks are done first
# (production/layers-s2-target.yaml, production/layers-s2-green.yaml); this queue runs Phase 1 (none arm only) and Phase 2.
cd "$(dirname "$0")/.."
PY=~/.venvs/comic-workflow/bin/python
O=runs/layers/s2
SC=production/layers-s2-scene.yaml
step() { $PY scripts/run.py --project dpvd-loop --group layers --name "s2-$1" --note "$2" -- "${@:3}" || exit 1; }
if [ "$1" != "phase2" ]; then
  step plates "FLUX 3 plates for S2" $PY scripts/layers_phase1.py flux3 --scene $SC --out $O
  step compose "head-matched layered S2" $PY scripts/layers_phase1.py compose --scene $SC --out $O
  $PY scripts/layers_phase1.py sheet --scene $SC --out $O || exit 1
  exit 0
fi
S=$2  # start composite picked from the blind S2 sheet
M=${S%__none.png}__layers.json
run() { name=$1; shift
  $PY scripts/run.py --project dpvd-loop --group layers --name "s2-phase2-$name" --note "S2 layered start, move method $name" -- \
    $PY scripts/iterate.py --start $S --chars panda --chars dragon --rounds 1 --independent --restore \
      --out $O/phase2/$name "$@" \
      --instruct "move the panda to the left" --instruct "move the dragon to the right" \
      --instruct "move the dragon to the left" --instruct "move the panda to the right" \
      --instruct "make the dragon a little smaller" --instruct "make the panda a little bigger" || exit 1; }
run ${LAYERS_NAME:-layers-none} --move-method layers --layers $M --candidates 1
[ -n "$LAYERS_ONLY" ] && exit 0
run blend --move-method blend --candidates 4

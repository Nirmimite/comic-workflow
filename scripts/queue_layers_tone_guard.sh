#!/bin/bash
# Plate tone guard (notes/plan-layers-tone-guard.md, Codex-reviewed): background-only plate tone + guard, P3 and S2,
# composites to <out>/compose-tg/ and a blind sheet mixing them with the old full-tone composites + controls.
cd "$(dirname "$0")/.."
PY=~/.venvs/comic-workflow/bin/python
step() { $PY scripts/run.py --project dpvd-loop --group layers --name "$1" --note "$2" -- "${@:3}" || exit 1; }
step tg-p3-compose "P3 layered, background-only plate tone + guard" \
  $PY scripts/layers_phase1.py compose --tone bg --compose-dir compose-tg --out runs/layers/phase1
$PY scripts/layers_phase1.py sheet --compose-dir compose-tg --with compose --out runs/layers/phase1 || exit 1
step tg-s2-compose "S2 layered, background-only plate tone + guard" \
  $PY scripts/layers_phase1.py compose --tone bg --compose-dir compose-tg --scene production/layers-s2-scene.yaml --out runs/layers/s2
$PY scripts/layers_phase1.py sheet --compose-dir compose-tg --with compose --scene production/layers-s2-scene.yaml --out runs/layers/s2 || exit 1

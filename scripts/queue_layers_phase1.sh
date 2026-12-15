#!/bin/bash
# Layered panels Phase 1 (notes/plan-layered-panels.md, Codex-revised): plates, P3 controls, compose, harmonize, blind sheet.
# Controls replay P3's own finishing chain: FLUX 3 (seed 2/3) -> outpaint b 0.78 s1 -> outpaint b 0.82 s1 -> tone_match.
cd "$(dirname "$0")/.."
PY=~/.venvs/comic-workflow/bin/python
O=runs/layers/phase1
L=train/loras/A5-step0001320.safetensors
step() { $PY scripts/run.py --project dpvd-loop --group layers --name "phase1-$1" --note "$2" -- "${@:3}" || exit 1; }
step flux3 "FLUX 3 plates + P3 control regens" $PY scripts/layers_phase1.py flux3 --out $O
step plates4b "4B+A5 plates" $PY scripts/layers_phase1.py plates4b --out $O
for s in 2 3; do
  step ctl-op1-s$s "control outpaint b 0.78" $PY scripts/outpaint_panel.py --panel $O/controls/007-p3-duo-new-paradigm__s$s.png --anchor b --scale 0.78 --seeds 1 --lora $L --out $O/controls/op
  step ctl-op2-s$s "control outpaint b 0.82" $PY scripts/outpaint_panel.py --panel $O/controls/op/007-p3-duo-new-paradigm__s${s}__op-s1.png --anchor b --scale 0.82 --seeds 1 --lora $L --out $O/controls/op
done
$PY scripts/tone_match.py $O/controls/op/*__op-s1__op-s1.png --out $O/controls || exit 1
step compose "head-matched layered P3 (judge 8B boxes)" $PY scripts/layers_phase1.py compose --out $O
step harmonize "4B seam pass, band vs wide restore" $PY scripts/layers_phase1.py harmonize --out $O
$PY scripts/layers_phase1.py sheet --out $O

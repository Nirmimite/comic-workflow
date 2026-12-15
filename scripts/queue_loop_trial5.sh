#!/bin/zsh
# Loop trial 5 (fixes-2): same as trial 4, plus HELD-OUT-2 instructions (marked) never seen while tuning.
# Changes since trial 4: visible-change check on edits, turn id limit 0.15, count guard on two-shot
# composites, move method $MM (from the move experiment), edit precheck hint. Original trial-4 header:
# Loop trial 4: the 32 trial-3 instructions (tuned on) + 13 held-out instructions (never used for tuning), --restore.
# Fixes since trial 3 (tuned on trial-3 visual labels, notes/figures/loop-trial3-human.jsonl): restore outside the
# head box / removed object's box / composite region, crop zoom for single panels, crop-confirmed inventory and lost
# objects, gesture guard on turns, two-image "turned more" check, add-instructions exempt from other_change.
cd "${0:A:h}/.."
MM=${MM:-blend}
PY=~/.venvs/comic-workflow/bin/python
P1=runs/007-finish-v2b/tone/007v2-p1-panda-panics__s2__op-s1__tone.png
P2=runs/007-finish/tone/007-p2-dragon-disposable__s2__op-s1__tone.png
P3=runs/007-finish-v3/tone/007-p3-duo-new-paradigm__s1__op-s1__op-s1__tone.png
P4=runs/007-finish-v2/tone/007v2-p4-panda-lgtm__s2__op-s1__tone.png
run() { name=$1; shift; $PY scripts/run.py --project dpvd-loop --group trial5 --name $name \
  --note "loop trial 5 ($name): trial-4 set + held-out-2, move=$MM, independent, --restore, 2 cand x 2 rounds, Qwen3-VL-8B judge" -- \
  $PY scripts/iterate.py --independent --restore --move-method $MM --candidates 2 --rounds 2 --out runs/loop-trial5/$name "$@" || echo "[trial5] $name failed"; }
run duo-p3 --start $P3 --chars panda --chars dragon \
  --instruct "make the panda a little smaller" --instruct "make the dragon a little bigger" \
  --instruct "make the dragon a little smaller" --instruct "move the panda to the left" \
  --instruct "move the dragon to the right" --instruct "turn the dragon to face right" \
  --instruct "turn the panda to face left" --instruct "make the panda smile" \
  --instruct "make the dragon look surprised" --instruct "make the dragon close his eyes" \
  --instruct "remove the laptop from the desk" \
  --instruct "make the dragon look angry" --instruct "make the panda look surprised" \
  --instruct "add a coffee mug on the desk" \
  --instruct "make the panda look happy" --instruct "make the dragon frown" --instruct "move the panda to the right"
run dragon-p2 --start $P2 --chars dragon \
  --instruct "make the dragon a little smaller" --instruct "make the dragon bigger" \
  --instruct "turn the dragon to face right" --instruct "make the dragon smile with his eyes open" \
  --instruct "make the dragon look worried" --instruct "add more steam rising from the mug" \
  --instruct "remove the plant" \
  --instruct "make the dragon a little bigger" --instruct "remove the books" --instruct "make the dragon look sleepy" \
  --instruct "make the dragon look sad" --instruct "remove the mug"
run panda-p4 --start $P4 --chars panda \
  --instruct "make the panda a little smaller" --instruct "make the panda bigger" \
  --instruct "turn the panda to face left" --instruct "make the panda look worried" \
  --instruct "remove the laptop from the desk" --instruct "add a coffee mug on the desk" \
  --instruct "make the panda close his eyes" \
  --instruct "make the panda a little bigger" --instruct "make the panda look surprised" --instruct "remove the monitor" \
  --instruct "make the panda smile" --instruct "make the panda look angry"
run panda-p1 --start $P1 --chars panda \
  --instruct "make the panda a little smaller" --instruct "make the panda bigger" \
  --instruct "turn the panda to face right" --instruct "make the panda smile" \
  --instruct "make the panda stop sweating" --instruct "remove the coffee mug from the desk" \
  --instruct "add a plant on the windowsill" \
  --instruct "make the panda look angry" --instruct "remove the keyboard" --instruct "make the panda a little bigger" \
  --instruct "make the panda look surprised" --instruct "remove the monitor"
echo "[trial5] all done"
# HELD-OUT-2 (added 2026-12-15, not used for any tuning): duo-p3 happy/frown/move panda right; dragon-p2 sad/remove
# mug; panda-p4 smile/angry; panda-p1 surprised/remove monitor

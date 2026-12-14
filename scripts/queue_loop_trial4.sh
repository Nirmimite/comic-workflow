#!/bin/zsh
# Loop trial 4: the 32 trial-3 instructions (tuned on) + 13 held-out instructions (never used for tuning), --restore.
# Fixes since trial 3 (tuned on trial-3 visual labels, notes/figures/loop-trial3-human.jsonl): restore outside the
# head box / removed object's box / composite region, crop zoom for single panels, crop-confirmed inventory and lost
# objects, gesture guard on turns, two-image "turned more" check, add-instructions exempt from other_change.
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
P1=runs/007-finish-v2b/tone/007v2-p1-panda-panics__s2__op-s1__tone.png
P2=runs/007-finish/tone/007-p2-dragon-disposable__s2__op-s1__tone.png
P3=runs/007-finish-v3/tone/007-p3-duo-new-paradigm__s1__op-s1__op-s1__tone.png
P4=runs/007-finish-v2/tone/007v2-p4-panda-lgtm__s2__op-s1__tone.png
run() { name=$1; shift; $PY scripts/run.py --project dpvd-loop --group trial4 --name $name \
  --note "loop trial 4 ($name): trial-3 set + held-out, independent, --restore, 2 cand x 2 rounds, Qwen3-VL-8B judge" -- \
  $PY scripts/iterate.py --independent --restore --candidates 2 --rounds 2 --out runs/loop-trial4/$name "$@" || echo "[trial4] $name failed"; }
run duo-p3 --start $P3 --chars panda --chars dragon \
  --instruct "make the panda a little smaller" --instruct "make the dragon a little bigger" \
  --instruct "make the dragon a little smaller" --instruct "move the panda to the left" \
  --instruct "move the dragon to the right" --instruct "turn the dragon to face right" \
  --instruct "turn the panda to face left" --instruct "make the panda smile" \
  --instruct "make the dragon look surprised" --instruct "make the dragon close his eyes" \
  --instruct "remove the laptop from the desk" \
  --instruct "make the dragon look angry" --instruct "make the panda look surprised" \
  --instruct "add a coffee mug on the desk"
run dragon-p2 --start $P2 --chars dragon \
  --instruct "make the dragon a little smaller" --instruct "make the dragon bigger" \
  --instruct "turn the dragon to face right" --instruct "make the dragon smile with his eyes open" \
  --instruct "make the dragon look worried" --instruct "add more steam rising from the mug" \
  --instruct "remove the plant" \
  --instruct "make the dragon a little bigger" --instruct "remove the books" --instruct "make the dragon look sleepy"
run panda-p4 --start $P4 --chars panda \
  --instruct "make the panda a little smaller" --instruct "make the panda bigger" \
  --instruct "turn the panda to face left" --instruct "make the panda look worried" \
  --instruct "remove the laptop from the desk" --instruct "add a coffee mug on the desk" \
  --instruct "make the panda close his eyes" \
  --instruct "make the panda a little bigger" --instruct "make the panda look surprised" --instruct "remove the monitor"
run panda-p1 --start $P1 --chars panda \
  --instruct "make the panda a little smaller" --instruct "make the panda bigger" \
  --instruct "turn the panda to face right" --instruct "make the panda smile" \
  --instruct "make the panda stop sweating" --instruct "remove the coffee mug from the desk" \
  --instruct "add a plant on the windowsill" \
  --instruct "make the panda look angry" --instruct "remove the keyboard" --instruct "make the panda a little bigger"
echo "[trial4] all done"

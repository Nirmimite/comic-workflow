#!/bin/zsh
# Loop trial 3: 32 instructions that each ask for a real change, 4 start panels of 007, independent (pass rate per type).
# Fixes vs 2c: tone-match after every editor call, pose-preserving turns (judge describes expression+gesture, restated
# in the prompt; pose_lost compare guard), seam guard asked on a close-up of the touched region.
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
P1=runs/007-finish-v2b/tone/007v2-p1-panda-panics__s2__op-s1__tone.png
P2=runs/007-finish/tone/007-p2-dragon-disposable__s2__op-s1__tone.png
P3=runs/007-finish-v3/tone/007-p3-duo-new-paradigm__s1__op-s1__op-s1__tone.png
P4=runs/007-finish-v2/tone/007v2-p4-panda-lgtm__s2__op-s1__tone.png
run() { name=$1; shift; $PY scripts/run.py --project dpvd-loop --group trial3 --name $name \
  --note "loop trial 3 ($name): 32 real-change instructions, independent, 2 cand x 2 rounds, judge Qwen3-VL-8B; tone-match, pose-preserving turns, zoomed seam guard" -- \
  $PY scripts/iterate.py --independent --candidates 2 --rounds 2 --out runs/loop-trial3/$name "$@" || echo "[trial3] $name failed"; }
run duo-p3 --start $P3 --chars panda --chars dragon \
  --instruct "make the panda a little smaller" --instruct "make the dragon a little bigger" \
  --instruct "make the dragon a little smaller" --instruct "move the panda to the left" \
  --instruct "move the dragon to the right" --instruct "turn the dragon to face right" \
  --instruct "turn the panda to face left" --instruct "make the panda smile" \
  --instruct "make the dragon look surprised" --instruct "make the dragon close his eyes" \
  --instruct "remove the laptop from the desk"
run dragon-p2 --start $P2 --chars dragon \
  --instruct "make the dragon a little smaller" --instruct "make the dragon bigger" \
  --instruct "turn the dragon to face right" --instruct "make the dragon smile with his eyes open" \
  --instruct "make the dragon look worried" --instruct "add more steam rising from the mug" \
  --instruct "remove the plant"
run panda-p4 --start $P4 --chars panda \
  --instruct "make the panda a little smaller" --instruct "make the panda bigger" \
  --instruct "turn the panda to face left" --instruct "make the panda look worried" \
  --instruct "remove the laptop from the desk" --instruct "add a coffee mug on the desk" \
  --instruct "make the panda close his eyes"
run panda-p1 --start $P1 --chars panda \
  --instruct "make the panda a little smaller" --instruct "make the panda bigger" \
  --instruct "turn the panda to face right" --instruct "make the panda smile" \
  --instruct "make the panda stop sweating" --instruct "remove the coffee mug from the desk" \
  --instruct "add a plant on the windowsill"
echo "[trial3] all done"

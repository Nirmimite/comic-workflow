#!/bin/zsh
# Loop trial 2: pass rates per instruction type. Each instruction starts from the original panel (--independent).
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
P3=runs/007-finish-v3/tone/007-p3-duo-new-paradigm__s1__op-s1__op-s1__tone.png
P2=runs/007-finish/tone/007-p2-dragon-disposable__s2__op-s1__tone.png
P4=runs/007-finish-v2/tone/007v2-p4-panda-lgtm__s2__op-s1__tone.png
run() { name=$1; shift; $PY scripts/run.py --project dpvd-loop --group trial2c --name $name \
  --note "loop trial 2 ($name): independent instructions, 2 cand x 2 rounds, judge Qwen3-VL-8B + guards (compare, objects, seam), feathered paste, crop-turn, confirmed lost objects" -- \
  $PY scripts/iterate.py --independent --candidates 2 --rounds 2 --out runs/loop-trial2c/$name "$@" || echo "[trial2c] $name failed"; }
run duo-p3 --start $P3 --chars panda --chars dragon \
  --instruct "make the panda a little smaller" --instruct "make the dragon a little bigger" \
  --instruct "move the panda to the left" --instruct "turn the dragon to face right" \
  --instruct "make the dragon look surprised"
run dragon-p2 --start $P2 --chars dragon \
  --instruct "make the dragon a little smaller" --instruct "turn the dragon to face left" \
  --instruct "make the dragon smile with his eyes open" --instruct "add more steam rising from the mug"
run panda-p4 --start $P4 --chars panda \
  --instruct "make the panda a little smaller" --instruct "turn the panda to face left" \
  --instruct "make the panda look worried" --instruct "remove the laptop from the desk"
echo "[trial2c] all done"

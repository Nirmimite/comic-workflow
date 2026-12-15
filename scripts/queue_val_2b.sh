#!/bin/zsh
# fixes-2b validation (Codex 2026-12-15): head-crop visible-change check (no-ops), remove-target box ("mug"/"cup"),
# already_satisfied report. NO-OP = the start already shows the requested state. Controls should still pass.
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
P1=runs/007-finish-v2b/tone/007v2-p1-panda-panics__s2__op-s1__tone.png
P2=runs/007-finish/tone/007-p2-dragon-disposable__s2__op-s1__tone.png
P3=runs/007-finish-v3/tone/007-p3-duo-new-paradigm__s1__op-s1__op-s1__tone.png
P4=runs/007-finish-v2/tone/007v2-p4-panda-lgtm__s2__op-s1__tone.png
run() { name=$1; shift; $PY scripts/run.py --project dpvd-loop --group val-2b --name $name \
  --note "fixes-2b validation ($name): head-crop visible check, remove-target box, independent, --restore, 2x2" -- \
  $PY scripts/iterate.py --independent --restore --candidates 2 --rounds 2 --out runs/val-2b/$name "$@" || echo "[val-2b] $name failed"; }
run dragon-p2 --start $P2 --chars dragon --instruct "make the dragon look sleepy" \
  --instruct "make the dragon close his eyes" --instruct "remove the mug" --instruct "make the dragon look sad" \
  --instruct "make the dragon look worried"
run panda-p1 --start $P1 --chars panda --instruct "make the panda look worried" --instruct "remove the monitor" \
  --instruct "make the panda look surprised" --instruct "make the panda smile"
run panda-p4 --start $P4 --chars panda --instruct "make the panda smile" --instruct "make the panda look angry" \
  --instruct "make the panda look surprised"
run duo-p3 --start $P3 --chars panda --chars dragon --instruct "make the dragon frown" \
  --instruct "make the panda look happy" --instruct "make the dragon close his eyes"
echo "[val-2b] all done"
# no-op (start already shows it): dragon-p2 sleepy, close eyes; panda-p1 worried; panda-p4 smile

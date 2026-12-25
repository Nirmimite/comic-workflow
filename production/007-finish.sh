#!/bin/zsh
# 007 redo finishing pass: (1) balloon room by shrink+anchor+outpaint (4B edit + A5 LoRA), anchored away from where the
# original page has its balloons; (2) paper-protected gamma tone curve, gamma per panel by tone_dist. Inputs = my seed picks.
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
R=runs/20261214-102458-007-lgtm-redo/out; O=runs/007-finish
# L=train/loras/A5-step0001320.safetensors  # retired 2026-12-25 (licence gate); outpaint now runs on the base 4B
#           panel                         anchor scale   balloon area in the original
set -- "007-p1-panda-panics__s1"          br     0.72  \
       "007-p2-dragon-disposable__s2"     br     0.78  \
       "007-p3-duo-new-paradigm__s1"      b      0.78  \
       "007-p4-panda-lgtm__s1"            bl     0.68
while (( $# )); do
  $PY scripts/outpaint_panel.py --panel $R/$1.png --anchor $2 --scale $3 --seeds 1 2 --out $O/outpaint || exit 1
  shift 3
done
$PY scripts/tone_match.py $O/outpaint/*__op-s*.png --out $O/tone

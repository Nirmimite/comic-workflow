#!/bin/bash
# notes/plan-layered-apache-duo.md, Revision 2 point 6: target step, byte-identity gate, then the layered steps.
set -u
cd "$(dirname "$0")/.."
PY=~/.venvs/comic-workflow/bin/python
OUT=runs/layered-apache-duo
SPEC=production/layered-apache-duo.yaml
echo "[queue] a: targets $(date +%T)"
$PY scripts/make_layered.py $SPEC --out $OUT --steps target; echo "[queue] a exit $?"
echo "[queue] b: byte-identity gate $(date +%T)"
$PY scripts/build_layered_blind.py --check-targets || { echo "[queue] STOP: targets differ"; exit 1; }
echo "[queue] c: green,pick,plates,compose,check $(date +%T)"
$PY scripts/make_layered.py $SPEC --out $OUT --steps green,pick,plates,compose,check; echo "[queue] c exit $?"
cat $OUT/status.json
echo "[queue] done $(date +%T)"

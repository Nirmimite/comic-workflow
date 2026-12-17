#!/bin/bash
# Expression detail (notes/plan-expression-detail.md, Codex-reviewed): surprised + smile with --expr-detail, both routes,
# seeds 101-104, same starts as Phase 3. Historical controls: phase3/<sc>/layers-v2 and phase3/<sc>/blend.
cd "$(dirname "$0")/.."
PY=~/.venvs/comic-workflow/bin/python
run() { sc=$1 start=$2 arm=$3; shift 3
  $PY scripts/run.py --project dpvd-loop --group layers --name "exprdetail-$sc-$arm" --note "expr detail $sc $arm" -- \
    $PY scripts/iterate.py --start $start --chars panda --chars dragon --rounds 1 --independent --restore --candidates 4 \
      --out runs/layers/expr-detail/$sc/$arm --expr-detail "$@" \
      --instruct "make the panda smile" --instruct "make the dragon look surprised" || exit 1; }
for sc in p3 s2; do
  S=$([ $sc = p3 ] && echo runs/layers/phase1/compose/plate-flux3__s1 || echo runs/layers/s2/compose/plate-flux3__s1)
  run $sc ${S}__none.png layers-v3 --move-method layers --layers ${S}__layers.json --layer-edit-version 2
  $PY scripts/check_layer_exact.py runs/layers/expr-detail/$sc/layers-v3 ${S}__layers.json > runs/layers/expr-detail/$sc/exactness.log || exit 1
  run $sc ${S}__none.png blend-v3 --move-method blend
done

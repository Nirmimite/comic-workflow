#!/bin/bash
# Loop checks on the layered pick-validation panels (notes/plan-layered-pick-validation.md, step 5).
cd "$(dirname "$0")/.."
PY=~/.venvs/comic-workflow/bin/python
O=runs/layers/prod/validate; SPEC=production/layered-validate.yaml
for id in s6-whiteboard s7-handover s8-panda-profile s9-dragon-leans s10-panda-panic s11-backs; do
  D=$O/$id; [ -f $D/$id.png ] || { echo "$id not layered, no loop check"; continue; }
  chars=$($PY -c "import yaml;print(' '.join('--chars '+c for p in yaml.safe_load(open('$SPEC'))['panels'] if p['id']=='$id' for c in p['chars']))")
  ins=$($PY -c "import yaml,shlex;print(' '.join('--instruct '+shlex.quote(i) for p in yaml.safe_load(open('$SPEC'))['panels'] if p['id']=='$id' for i in p['loop_check']))")
  eval $PY scripts/run.py --project dpvd-loop --group layers-prod --name "lv-$id-loop" --note "'loop check, pick validation'" -- \
    $PY scripts/iterate.py --start $D/$id.png --layers $D/${id}__layers.json --move-method auto $chars \
      --rounds 1 --candidates 2 --independent --restore --out $D/loop $ins
  echo "$id loop exit $?"
  $PY scripts/check_layer_exact.py $D/loop $D/${id}__layers.json > $D/loop-exactness.log; echo "$id exactness exit $?"
done
echo "queue done"

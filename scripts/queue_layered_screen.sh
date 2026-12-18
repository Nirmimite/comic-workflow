#!/bin/bash
# Layered production screen (notes/plan-layered-production.md): make_layered.py on 3 new panels, then the loop checks
# on every layered panel (auto route: layer moves/removals/resizes held, exact) and the S3 blend-then-move chain.
cd "$(dirname "$0")/.."
PY=~/.venvs/comic-workflow/bin/python
O=runs/layers/prod/screen
$PY scripts/make_layered.py production/layered-screen.yaml --out $O; echo "make_layered exit $?"
for id in s3-laptop-mug s4-shelf-beanbag s5-dragon-window; do
  D=$O/$id; [ -f $D/$id.png ] || { echo "$id not layered, no loop check"; continue; }
  chars=$($PY -c "import yaml;print(' '.join('--chars '+c for p in yaml.safe_load(open('production/layered-screen.yaml'))['panels'] if p['id']=='$id' for c in p['chars']))")
  ins=$($PY -c "import yaml,shlex;print(' '.join('--instruct '+shlex.quote(i) for p in yaml.safe_load(open('production/layered-screen.yaml'))['panels'] if p['id']=='$id' for i in p['loop_check']))")
  eval $PY scripts/run.py --project dpvd-loop --group layers-prod --name "lp-$id-loop" --note "'loop check on a layered production panel'" -- \
    $PY scripts/iterate.py --start $D/$id.png --layers $D/${id}__layers.json --move-method auto $chars \
      --rounds 1 --candidates 2 --independent --restore --out $D/loop $ins
  echo "$id loop exit $?"
  $PY scripts/check_layer_exact.py $D/loop $D/${id}__layers.json > $D/loop-exactness.log; echo "$id exactness exit $?"
done
D=$O/s3-laptop-mug
[ -f $D/s3-laptop-mug.png ] && $PY scripts/run_layer_chain.py --name lp-s3-chain --start $D/s3-laptop-mug.png \
  --layers $D/s3-laptop-mug__layers.json --instruct "make the panda smile" --instruct "move the dragon to the left"
echo "queue done"

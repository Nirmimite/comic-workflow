#!/bin/zsh
# Context r2 (2026-12-19): Anuj, "the dragon should be a little bigger than the panda". Dragon cannot grow (his head is
# just under the 0.43 balloon line), so Panda is made a little smaller (layer-exact 0.85, bottom fixed) in all four
# panels. Layer ops are held for review; the pick-sheet sign-off is still Anuj's. One GPU job at a time.
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
E=runs/layers/episodes/2026-12-18-context-r2
for p in p1 p2 p3 p4; do
  $PY scripts/run.py --project dpvd-loop --group layers-prod --name ctx-r2-$p-panda-smaller \
    --note "Context r2 $p: panda a little smaller so the dragon reads bigger" \
    -- $PY scripts/iterate.py --start $E/$p/$p.png --layers $E/$p/${p}__layers.json \
       --instruct "make the panda a little smaller" --chars panda --chars dragon --move-method auto --out $E/$p/loop-panda-smaller
  echo "[ctx] $p exit=$?"
done

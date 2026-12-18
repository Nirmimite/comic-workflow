#!/usr/bin/env python
"""Recompute the current pick rules (make_layered.pick_layer) on EXISTING make_layered outputs without generating:
refit_pick.py SPEC SRC_OUT DST_OUT. Reads SRC_OUT/<id>/target + green/mattes, writes DST_OUT/<id>/pick.json."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import yaml  # noqa: E402

import make_layered as M  # noqa: E402
from judge import LOOP_JUDGE, Judge  # noqa: E402

spec, src, dst = yaml.safe_load(open(sys.argv[1])), Path(sys.argv[2]), Path(sys.argv[3])
J = Judge(LOOP_JUDGE)
seeds = spec.get("layer_seeds", [1, 2, 3, 4])
for p in spec["panels"]:
    s, d = src / p["id"], dst / p["id"]
    if not (s / "green" / "mattes").exists():
        continue
    d.mkdir(parents=True, exist_ok=True)
    target = M.target_path(p, s)
    loc = J.locate(target)
    out = {"target": M.rel(target), "layers": {}, "rows": {}, "thresholds": {}}
    for who in p["layers"]:
        sl = [(k, s / "green" / f"{p['id']}-{who}-green__s{k}.png",
               s / "green" / "mattes" / f"{p['id']}-{who}-green__s{k}__layer.png") for k in seeds]
        pick, rows, thr = M.pick_layer(J, target, loc.get("chars", []), who, sl, d)
        out["layers"][who] = M.rel(pick) if pick else None
        out["rows"][who], out["thresholds"][who] = rows, thr
    out["layerable"] = all(out["layers"].values())
    (d / "pick.json").write_text(json.dumps(out, indent=2))
    M.pick_sheet(p, d, out)
    print(p["id"], out["layers"])

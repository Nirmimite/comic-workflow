#!/usr/bin/env python
"""Pin the v1 inputs of the layered staging round (notes/plan-layered-staging.md, S1) before any v2 run.

  pin_staging_baseline.py   # -> notes/figures/layered-staging-baseline.json (refuses to overwrite)

Per cell of production/layered-staging.yaml: sha256 of the v1 target and control PNGs, each chosen character matte and
its green source PNG (paths from v1 pick.json), the chosen plate and the v1 composite. make_layered.py's reuse step
copies these files and checks them against this file. Also records the e07 laptop measurement (plan clarification).
"""
import hashlib
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "notes/figures/layered-staging-baseline.json"


def sha(p):
    return hashlib.sha256((ROOT / p).read_bytes()).hexdigest()


def main():
    if OUT.exists():
        raise SystemExit(f"{OUT} exists; refusing to overwrite the pinned baseline")
    spec = yaml.safe_load((ROOT / "production/layered-staging.yaml").read_text())
    cells = {}
    for p in spec["panels"]:
        d = Path(p["reuse_from"])
        pick = json.loads((ROOT / d / "pick.json").read_text())
        man = json.loads((ROOT / d / f"{p['id']}__layers.json").read_text())
        files = {"target": str(d / "target" / f"{p['id']}__s{p['target_seed']}.png"),
                 "control": str(d / "target" / f"{p['id']}__s{p['control_seed']}.png"),
                 "plate": man["plate"], "composite": str(d / f"{p['id']}.png")}
        for who, matte in pick["layers"].items():
            files[f"matte:{who}"] = matte
            files[f"source:{who}"] = matte.replace("/mattes/", "/").replace("__layer.png", ".png")
        cells[p["id"]] = {"reuse_from": str(d), "reuse_layers": p["reuse_layers"],
                          "files": {k: {"path": v, "sha256": sha(v)} for k, v in files.items()}}
    cells["e07-s7"]["laptop"] = {"note": "hand-measured on the v1 composite (scratchpad e07-laptop.png): slanted base, "
                                         "lowest at y 845, x span 200-490", "x_span": [200, 490], "lower_edge_y": 845}
    OUT.write_text(json.dumps({"pinned": "2026-12-27", "plan": "notes/plan-layered-staging.md", "cells": cells}, indent=2))
    print(f"pinned {len(cells)} cells -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

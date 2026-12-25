#!/usr/bin/env python
"""Build the blind set "prod-blind" (2026-12-25): old production vs the Apache-2.0-only production, from existing images.

  build_prod_blind.py        # -> runs/prod-blind/{img/,items.json,blind-key.json}; then
  blind_label_server.py --set prod-blind --port 8769
  blind_label_score.py --set prod-blind [--who claude]

Arms (no image is generated; both arms exist on disk with identical scenario text and seeds):
  old  singles: FLUX.2 klein 4B + A5 LoRA, 2 refs/char, short3 prompt  (runs/*-paper-A5-step0001320-short3-refs-s7)
       two-shots: FLUX 3 Image Klein q8, refs + canon prompt + bounding boxes  (runs/*-flux3-q8-refs-bbox-duo10-3seeds)
  new  FLUX.2 klein 4B q8, no LoRA, 2 refs/char, long canon prompt  (runs/*-paper-nolora-long-refs-s7, the exact
       configuration make_panel.py uses since 2026-12-25)
Cells: every eval scenario; singles e01-e06 at seeds 3 and 4 (not in the paper's blind cells), two-shots e07-e16 at
seeds 7 and 42 (the seeds both arms have; e07 s7 was also a paper-blind cell, for other arms). 32 cells x 2 arms = 64.
"""
import glob
import json
import random
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "runs/prod-blind"
RNG_SEED = 20261225


def one(pattern):
    hits = sorted(glob.glob(str(ROOT / "runs" / pattern)))
    if len(hits) != 1:
        raise SystemExit(f"expected one run for {pattern}, found {hits}")
    return Path(hits[0])


def main():
    if OUT.exists():
        raise SystemExit(f"{OUT} exists; refusing to rebuild (the key would change)")
    runs = {"old-single": one("*-paper-A5-step0001320-short3-refs-s7"),
            "old-duo": one("*-flux3-q8-refs-bbox-duo10-3seeds"),
            "new": one("*-paper-nolora-long-refs-s7")}
    scen = {s["id"]: s for s in yaml.safe_load((ROOT / "eval/prompts.yaml").read_text())["scenarios"]}
    cells = [(sid, sd) for sid in sorted(scen) for sd in ((3, 4) if scen[sid]["char"] != "duo" else (7, 42))]
    pool = []
    for sid, sd in cells:
        old = runs["old-duo" if scen[sid]["char"] == "duo" else "old-single"]
        pool += [(sid, sd, "old", old), (sid, sd, "new", runs["new"])]
    for sid, sd, arm, run in pool:
        if not (run / "out" / f"{sid}__s{sd}.png").is_file():
            raise SystemExit(f"missing {run.name}/out/{sid}__s{sd}.png")
    random.Random(RNG_SEED).shuffle(pool)
    (OUT / "img").mkdir(parents=True)
    items, key = [], {}
    for i, (sid, sd, arm, run) in enumerate(pool, 1):
        bid = f"p{i:02d}"
        shutil.copyfile(run / "out" / f"{sid}__s{sd}.png", OUT / "img" / f"{bid}.png")
        key[bid] = {"arm": arm, "run": run.name, "scenario": sid, "seed": sd}
        items.append({"id": bid, "file": f"img/{bid}.png", "char": scen[sid]["char"], "text": scen[sid]["text"]})
    (OUT / "blind-key.json").write_text(json.dumps({"rng_seed": RNG_SEED, "cells": cells, "key": key}, indent=2))
    (OUT / "items.json").write_text(json.dumps(items, indent=2))
    print(f"built {len(items)} items: {len(cells)} cells x 2 arms -> {OUT}")


if __name__ == "__main__":
    main()

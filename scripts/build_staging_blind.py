#!/usr/bin/env python
"""Build the blind set "staging-blind" (notes/plan-layered-staging.md R7/S7): for each cell of
production/layered-staging.yaml, the v1 layered composite (runs/layered-apache-duo/<id>/<id>.png, sha256 = the pinned
baseline) vs the v2 staging composite (runs/layered-staging/<id>/<id>.png).

  build_staging_blind.py      # -> runs/staging-blind/{img/,items.json,blind-key.json}; then
  blind_label_server.py --set staging-blind --port 8771
  staging_readout.py          # the pre-registered readout (after labelling)

Each item carries the cell's staging_checks as extra_checks (the same for both arms, so they do not reveal the arm).
A cell whose v2 panel did not end "layered" keeps its v1 item (so v1 still gets this round's label) and is recorded
under "not_layered" (the readout counts it as worse). Opaque ids s01.., RNG 20261228.
"""
import hashlib
import json
import random
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "production/layered-staging.yaml"
V2 = ROOT / "runs/layered-staging"
OUT = ROOT / "runs/staging-blind"
BASELINE = ROOT / "notes/figures/layered-staging-baseline.json"
RNG_SEED = 20261228


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    if OUT.exists():
        raise SystemExit(f"{OUT} exists; refusing to rebuild (the key would change)")
    base = json.loads(BASELINE.read_text())["cells"]
    status = json.loads((V2 / "status.json").read_text())
    scen = {s["id"]: s for s in yaml.safe_load((ROOT / "eval/prompts.yaml").read_text())["scenarios"]}
    pool, not_layered = [], {}
    for p in yaml.safe_load(SPEC.read_text())["panels"]:
        sid = next(k for k in scen if scen[k]["text"] == p["text"])
        v1 = ROOT / base[p["id"]]["files"]["composite"]["path"]
        if sha(v1) != base[p["id"]]["files"]["composite"]["sha256"]:
            raise SystemExit(f"{p['id']}: v1 composite differs from the pinned baseline")
        cell = {"panel": p["id"], "scenario": sid, "seed": p["target_seed"], "staging_checks": p["staging_checks"]}
        pool.append(({**cell, "arm": "v1"}, v1))
        st = status.get(p["id"], "missing")
        if st != "layered":
            not_layered[p["id"]] = st
            continue
        pool.append(({**cell, "arm": "v2"}, V2 / p["id"] / f"{p['id']}.png"))
    missing = [str(src) for _, src in pool if not Path(src).is_file()]
    if missing:
        raise SystemExit(f"missing images: {missing}")
    OUT.mkdir(parents=True)
    random.Random(RNG_SEED).shuffle(pool)
    (OUT / "img").mkdir()
    items, key = [], {}
    for i, (k, src) in enumerate(pool, 1):
        bid = f"s{i:02d}"
        shutil.copyfile(src, OUT / "img" / f"{bid}.png")
        key[bid] = {**k, "src": str(Path(src).relative_to(ROOT)), "sha256": sha(src)}
        items.append({"id": bid, "file": f"img/{bid}.png", "char": "duo", "text": scen[k["scenario"]]["text"],
                      "extra_checks": k["staging_checks"]})
    (OUT / "blind-key.json").write_text(json.dumps({"rng_seed": RNG_SEED, "key": key, "not_layered": not_layered},
                                                   indent=2))
    (OUT / "items.json").write_text(json.dumps(items, indent=2))
    print(f"built {len(items)} items; not layered (counted worse): {not_layered} -> {OUT}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python
"""Build the blind set "layered-blind" (2026-12-27, notes/plan-layered-apache-duo.md): flat 4B two-shot vs the layered
composite of the same cell, from runs/layered-apache-duo (production/layered-apache-duo.yaml).

  build_layered_blind.py --check-targets   # after `--steps target`: every regenerated target and control seed must be
                                           # byte-identical to the prod-blind flat image (exit 1 otherwise)
  build_layered_blind.py     # -> runs/layered-blind/{img/,items.json,blind-key.json}; then
  blind_label_server.py --set layered-blind --port 8770
  blind_label_score.py --set layered-blind [--who claude]

Arms: flat = the prod-blind new-arm image of the cell (runs/*-paper-nolora-long-refs-s7/out/<scenario>__s<seed>.png);
layered = runs/layered-apache-duo/<id>/<id>.png. A cell whose panel did not end "layered" (status.json) is left out of
the blind set (its production output would be the flat image itself, so there is nothing to compare) and recorded in
the key under "not_layered". The flat image must be byte-identical to the regenerated target (sha256), else refuse.
"""
import glob
import hashlib
import json
import random
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / "runs/layered-apache-duo"
SPEC = ROOT / "production/layered-apache-duo.yaml"
OUT = ROOT / "runs/layered-blind"
RNG_SEED = 20261227


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def check_targets(flat_dir, scen):
    bad = []
    for p in yaml.safe_load(SPEC.read_text())["panels"]:
        sid = next(k for k in scen if scen[k]["text"] == p["text"])
        for s in (p["target_seed"], p["control_seed"]):
            a, b = flat_dir / f"{sid}__s{s}.png", RUN / p["id"] / "target" / f"{p['id']}__s{s}.png"
            ok = a.is_file() and b.is_file() and sha(a) == sha(b)
            print(("OK  " if ok else "DIFF"), p["id"], f"s{s}")
            bad += [] if ok else [(p["id"], s)]
    if bad:
        raise SystemExit(f"regenerated targets differ from prod-blind: {bad}")


def main():
    import sys
    check = "--check-targets" in sys.argv[1:]
    if OUT.exists() and not check:
        raise SystemExit(f"{OUT} exists; refusing to rebuild (the key would change)")
    hits = sorted(glob.glob(str(ROOT / "runs/*-paper-nolora-long-refs-s7")))
    if len(hits) != 1:
        raise SystemExit(f"expected one flat run, found {hits}")
    flat_dir = Path(hits[0]) / "out"
    status = json.loads((RUN / "status.json").read_text())
    scen = {s["id"]: s for s in yaml.safe_load((ROOT / "eval/prompts.yaml").read_text())["scenarios"]}
    if check:
        return check_targets(flat_dir, scen)
    pool, not_layered = [], {}
    for p in yaml.safe_load(SPEC.read_text())["panels"]:
        sid = next(k for k in scen if scen[k]["text"] == p["text"])
        flat = flat_dir / f"{sid}__s{p['target_seed']}.png"
        target = RUN / p["id"] / "target" / f"{p['id']}__s{p['target_seed']}.png"
        if sha(flat) != sha(target):
            raise SystemExit(f"{p['id']}: regenerated target differs from the prod-blind flat image")
        st = status.get(p["id"], "missing")
        if st != "layered":
            not_layered[p["id"]] = st
            continue
        cell = {"panel": p["id"], "scenario": sid, "seed": p["target_seed"]}
        pool += [({**cell, "arm": "flat"}, flat), ({**cell, "arm": "layered"}, RUN / p["id"] / f"{p['id']}.png")]
    if not pool:  # still write the key, so the readout can count every cell as not layered
        OUT.mkdir(parents=True)
        (OUT / "blind-key.json").write_text(json.dumps({"rng_seed": RNG_SEED, "key": {}, "not_layered": not_layered},
                                                       indent=2))
        raise SystemExit(f"no layered panel to compare; not layered: {not_layered}")
    missing = [str(src) for _, src in pool if not Path(src).is_file()]
    if missing:  # before anything is written, so a retry is not blocked by a partial runs/layered-blind
        raise SystemExit(f"missing images: {missing}")
    random.Random(RNG_SEED).shuffle(pool)
    (OUT / "img").mkdir(parents=True)
    items, key = [], {}
    for i, (k, src) in enumerate(pool, 1):
        bid = f"l{i:02d}"
        shutil.copyfile(src, OUT / "img" / f"{bid}.png")
        key[bid] = {**k, "src": str(Path(src).relative_to(ROOT)), "sha256": sha(src)}
        items.append({"id": bid, "file": f"img/{bid}.png", "char": "duo", "text": scen[k["scenario"]]["text"]})
    (OUT / "blind-key.json").write_text(json.dumps({"rng_seed": RNG_SEED, "key": key, "not_layered": not_layered},
                                                   indent=2))
    (OUT / "items.json").write_text(json.dumps(items, indent=2))
    print(f"built {len(items)} items ({len(pool) // 2} cells x 2 arms); not layered: {not_layered} -> {OUT}")


if __name__ == "__main__":
    main()

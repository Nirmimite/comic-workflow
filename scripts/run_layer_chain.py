#!/usr/bin/env python
"""Validation driver for the loop's layer route (notes/plan-layers-loop-route.md, Codex-reviewed).

  run_layer_chain.py --name p3-chain --start S.png --layers S__layers.json --instruct ... [--candidates 2 --rounds 2]

Runs iterate.py --move-method auto as a CHAINED loop (no --independent, --restore). When a segment stops on a held
layer step, the next segment starts from <seg>/held-for-review.png + held-for-review__layers.json with the remaining
instructions. VALIDATION ONLY: the held steps are not human-reviewed before continuing; they are labelled afterwards.
Every segment is wrapped in scripts/run.py (Trackio + runs/). Writes runs/layers/loop-route/<name>/chain.json.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = str(Path.home() / ".venvs/comic-workflow/bin/python")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--start", required=True)
    ap.add_argument("--layers", required=True)
    ap.add_argument("--instruct", action="append", required=True)
    ap.add_argument("--candidates", type=int, default=2)
    ap.add_argument("--rounds", type=int, default=2)
    a = ap.parse_args()
    base = ROOT / "runs/layers/loop-route" / a.name
    start, man, todo, segs = a.start, a.layers, list(a.instruct), []
    k = 0
    while todo:
        k += 1
        out = base / f"seg{k}"
        cmd = [PY, "scripts/run.py", "--project", "dpvd-loop", "--group", "layers", "--name", f"loop-route-{a.name}-seg{k}",
               "--note", f"layer-route chain validation, segment {k}", "--", PY, "scripts/iterate.py", "--start", start,
               "--layers", man, "--move-method", "auto", "--chars", "panda", "--chars", "dragon", "--restore",
               "--candidates", str(a.candidates), "--rounds", str(a.rounds), "--out", str(out)]
        for i in todo:
            cmd += ["--instruct", i]
        r = subprocess.run(cmd, cwd=ROOT)
        if r.returncode:
            sys.exit(r.returncode)
        ev = [json.loads(l) for l in open(out / "loop.jsonl")]
        held = [e for e in ev if e.get("event") == "held_for_review"]
        segs.append({"seg": k, "start": start, "layers": man, "instructions": todo, "out": str(out.relative_to(ROOT)),
                     "held_step": held[0]["step"] if held else None})
        if not held:
            break
        done = held[0]["step"]  # steps 1..done of this segment are consumed
        todo = todo[done:]
        start, man = str(out / "held-for-review.png"), str(out / "held-for-review__layers.json")
        if not Path(man).exists():  # a held blend move has no manifest: layers cannot continue
            segs[-1]["stop"] = "held step has no layer manifest"
            break
    (base / "chain.json").write_text(json.dumps(segs, indent=2))
    print(json.dumps(segs, indent=2))


if __name__ == "__main__":
    main()

#!/usr/bin/env python
"""Completeness gate for a paper-seeds eval run: out/ must hold exactly one PNG + sidecar per (scenario, seed) of the
eval set, and scores.jsonl exactly one row per image. Exits non-zero otherwise.

  check_paper_run.py runs/<id> --seeds 1 2 3 4 5 7 42 [--eval eval/prompts.yaml]
"""
import argparse, json, sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cast import CAST  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("run")
ap.add_argument("--seeds", type=int, nargs="+", required=True)
ap.add_argument("--eval")
ap.add_argument("--n-scenarios", type=int, required=True, help="expected number of eval scenarios (guards against an edited eval file)")
a = ap.parse_args()
run = Path(a.run)
ev = yaml.safe_load(Path(a.eval or CAST.eval_prompts).read_text())
ids = [s["id"] for s in ev["scenarios"]]
if len(set(a.seeds)) != len(a.seeds):
    sys.exit(f"[check] duplicate seeds in {a.seeds}")
want = {f"{i}__s{seed}" for i in ids for seed in a.seeds}
files = [p.name for p in (run / "out").iterdir() if not p.name.startswith(".")]
sp = run / "scores.jsonl"
rows = [json.loads(l) for l in sp.read_text().splitlines() if l.strip()] if sp.is_file() else []
scored = [f"{r['scenario']}__s{r['seed']}" for r in rows]
problems = []
if len(ids) != a.n_scenarios or len(set(ids)) != len(ids):
    problems.append(f"eval set has {len(set(ids))} unique of {len(ids)} scenarios, expected {a.n_scenarios}")
expect_files = {f"{w}.png" for w in want} | {f"{w}.json" for w in want}
if set(files) != expect_files or len(files) != len(expect_files):
    got = set(files)
    problems.append(f"out/: missing {sorted(expect_files - got)[:5]} ({len(expect_files - got)}), extra {sorted(got - expect_files)[:5]} ({len(got - expect_files)})")
if sorted(scored) != sorted(want):
    problems.append(f"scores: {len(rows)} rows, missing {len(want - set(scored))}, extra {len(set(scored) - want)}, duplicates {len(scored) - len(set(scored))}")
print(f"[check] {run.name}: expected {len(want)} images, files {len(files)}, scores {len(rows)}"
      + ("" if not problems else " PROBLEMS " + "; ".join(problems)))
sys.exit(1 if problems else 0)

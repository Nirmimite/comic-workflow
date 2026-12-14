#!/usr/bin/env python
"""Pass-rate table for loop trials: runs/<trial>/*/loop.jsonl -> markdown (per instruction and per action kind)."""
import json
import sys
from collections import defaultdict
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else "runs/loop-trial2")
rows, kinds = [], defaultdict(lambda: [0, 0, 0, 0.0])
for lj in sorted(root.glob("*/loop.jsonl")):
    recs = [json.loads(l) for l in lj.open()]
    by = defaultdict(list)
    for r in recs:
        if r.get("event") == "candidate":
            by[(r["step"], r["instruction"])].append(r)
    acc = {r["step"]: r["round"] for r in recs if r.get("event") == "accept"}
    for (st, ins), cs in sorted(by.items()):
        k = cs[0]["action"]["kind"]
        npass = sum(c["pass"] for c in cs)
        gen = sum(c["gen_s"] for c in cs) / len(cs)
        rows.append((lj.parent.name, ins, k, f"{npass}/{len(cs)}", acc.get(st, "-"), round(gen, 1),
                     sum(bool(c["new_flags"]) for c in cs), sum(c["check_ok"] for c in cs)))
        kk = kinds[k]
        kk[0] += st in acc; kk[1] += 1; kk[2] += npass; kk[3] += len(cs)
print("| panel | instruction | action | candidates passed | accepted in round | gen s/cand | guard-flagged | check ok |")
print("|---|---|---|---|---|---|---|---|")
for r in rows:
    print("| " + " | ".join(map(str, r)) + " |")
print("\n| action | instructions satisfied | candidate pass rate |\n|---|---|---|")
for k, (sat, n, p, c) in kinds.items():
    print(f"| {k} | {sat}/{n} | {p}/{int(c)} |")

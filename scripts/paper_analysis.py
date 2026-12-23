#!/usr/bin/env python
"""Analysis for the paper-seeds sweep (scripts/queue_paper_seeds.sh).

Per arm: medians as in notes/findings.md. Paired comparisons: delta = arm_b - arm_a for each (scenario, seed) present in
both. Uncertainty respects the design (fixed scenario set, seeds as the replication unit, Codex 2026-12-23): each seed's
deltas are first averaged over the scenarios in the subset, then those per-seed means are bootstrapped (whole seed
blocks, 10,000 resamples) for a 95% CI, and a two-sided sign test is run on the per-seed means.
Subsets are reported separately: Panda singles, Dragon singles, two-shots (Panda margin, Dragon margin, placement),
and tone. Seeds 1-5 alone are reported as a sensitivity check (seeds 7 and 42 shaped the earlier hypotheses).

  paper_analysis.py                       # discover runs/*-paper-* (newest per arm)
  paper_analysis.py --arm A5-refs=runs/<id> --arm A6-refs=runs/<id> --pair A5-refs:A6-refs   # explicit
Writes notes/figures/paper-seeds.md and notes/figures/paper-seeds.json unless --no-write.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARM_RE = re.compile(r"-paper-(?:(A\d)-step\d+-short3-(refs|norefs)|nolora-(short3|long)-refs)-s7$")
DEFAULT_PAIRS = [  # (a, b): delta = b - a
    ("A4-refs", "A5-refs"), ("A5-refs", "A6-refs"), ("A4-refs", "A6-refs"),
    ("A4-norefs", "A5-norefs"), ("A5-norefs", "A6-norefs"), ("A4-norefs", "A6-norefs"),
    ("nolora-short3-refs", "A5-refs"), ("nolora-short3-refs", "A6-refs"), ("nolora-short3-refs", "A4-refs"),
    ("nolora-long-refs", "nolora-short3-refs"),
]
# metric name -> (row filter, value getter); higher is better except tone (lower = closer to the style refs)
METRICS = {
    "panda_single_margin": (lambda r: r["char"] == "panda", lambda r: r["id_margin"]),
    "dragon_single_margin": (lambda r: r["char"] == "dragon", lambda r: r["id_margin"]),
    "single_margin": (lambda r: r["char"] != "duo", lambda r: r["id_margin"]),
    "duo_panda_margin": (lambda r: r["char"] == "duo", lambda r: r["panda_id_margin"]),
    "duo_dragon_margin": (lambda r: r["char"] == "duo", lambda r: r["dragon_id_margin"]),
    "duo_placement": (lambda r: r["char"] == "duo", lambda r: r["placement_ok"]),
    "tone_dist": (lambda r: True, lambda r: r["tone_dist"]),
}


def load(run: Path) -> dict:
    rows = [json.loads(l) for l in (run / "scores.jsonl").read_text().splitlines() if l.strip()]
    return {(r["scenario"], r["seed"]): r for r in rows}


def discover() -> dict:
    arms = {}
    for d in sorted((ROOT / "runs").glob("*-paper-*")):
        m = ARM_RE.search(d.name)
        if not m or not (d / "scores.jsonl").is_file():
            continue
        name = f"{m[1]}-{m[2]}" if m[1] else f"nolora-{m[3]}-refs"
        arms[name] = d  # sorted by timestamp, so the newest wins
    return arms


def median(v):
    return round(st.median(v), 4) if v else None


def sign_test(pos: int, neg: int) -> float:
    n = pos + neg
    if n == 0:
        return 1.0
    k = min(pos, neg)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def paired(a: dict, b: dict, metric: str, seeds: list[int], boot: int, rng: random.Random) -> dict | None:
    keep, get = METRICS[metric]
    per_seed = {}
    for s in seeds:
        d = [get(b[k]) - get(a[k]) for k in a if k[1] == s and k in b and keep(a[k])
             and get(a[k]) is not None and get(b[k]) is not None]
        if d:
            per_seed[s] = sum(d) / len(d)
    if not per_seed:
        return None
    means = list(per_seed.values())
    est = sum(means) / len(means)
    bs = sorted(sum(rng.choice(means) for _ in means) / len(means) for _ in range(boot))
    eps = 1e-9  # float sums that cancel count as ties
    pos, neg = sum(m > eps for m in means), sum(m < -eps for m in means)
    better, worse = (pos, neg) if metric != "tone_dist" else (neg, pos)
    return {"delta": round(est, 4), "ci95": [round(bs[int(0.025 * boot)], 4), round(bs[int(0.975 * boot) - 1], 4)],
            "seeds": len(means), "seeds_b_better": better, "seeds_b_worse": worse, "seeds_tied": len(means) - pos - neg,
            "sign_p": round(sign_test(pos, neg), 3)}


def arm_summary(rows: dict) -> dict:
    out = {"n": len(rows), "seeds": sorted({k[1] for k in rows})}
    for m, (keep, get) in METRICS.items():
        out[m] = median([get(r) for r in rows.values() if keep(r) and get(r) is not None]) if m != "duo_placement" else \
            round(st.mean([get(r) for r in rows.values() if keep(r)]), 3) if any(keep(r) for r in rows.values()) else None
    out["image_s_med"] = median([r["image_s"] for r in rows.values()])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", action="append", default=[], help="name=run_dir (overrides discovery)")
    ap.add_argument("--pair", action="append", default=[], help="a:b (delta = b - a); default: the sweep's pairs")
    ap.add_argument("--boot", type=int, default=10000)
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()
    arms = dict(x.split("=", 1) for x in a.arm) if a.arm else discover()
    arms = {k: Path(v) for k, v in arms.items()}
    data = {k: load(v) for k, v in arms.items()}
    pairs = [tuple(p.split(":", 1)) for p in a.pair] or [p for p in DEFAULT_PAIRS if p[0] in data and p[1] in data]
    rng = random.Random(0)
    res = {"arms": {k: {"run": v.name, **arm_summary(data[k])} for k, v in arms.items()}, "pairs": []}
    all_seeds = sorted({k[1] for d in data.values() for k in d})
    for x, y in pairs:
        for label, seeds in (("all", all_seeds), ("seeds1-5", [s for s in all_seeds if s in (1, 2, 3, 4, 5)])):
            if not seeds:
                continue
            for m in METRICS:
                r = paired(data[x], data[y], m, seeds, a.boot, rng)
                if r:
                    res["pairs"].append({"a": x, "b": y, "seeds_set": label, "metric": m, **r})

    lines = ["# Paper seeds: per-arm medians and paired deltas", "",
             "Generated by `scripts/paper_analysis.py`. Identity = DINOv2 margin (own minus other character refs, higher is "
             "better); tone = Lab distance to the style refs (lower is better); placement = share of two-shots with both "
             "characters on the requested sides. Deltas are b - a, averaged per seed over the subset's scenarios, CI from "
             "a 10,000x bootstrap over whole seeds, sign test on the per-seed means. "
             "Seeds column: b better / worse / tied (for tone, better = lower); ties are left out of the sign test. "
             "Exploratory: about 70 comparisons, and with 7 seeds the smallest possible two-sided sign-test p is 0.016, far "
             "above a Bonferroni threshold (about 0.0007); read effect sizes and seed agreement, not p-values.", "",
             "## Arms", "",
             "| arm | n | single | Panda | Dragon | duo Panda | duo Dragon | placement | tone | s/img | run |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, s in res["arms"].items():
        lines.append(f"| {k} | {s['n']} | {s['single_margin']} | {s['panda_single_margin']} | {s['dragon_single_margin']} | "
                     f"{s['duo_panda_margin']} | {s['duo_dragon_margin']} | {s['duo_placement']} | {s['tone_dist']} | "
                     f"{s['image_s_med']} | `{s['run']}` |")
    for label in ("all", "seeds1-5"):
        lines += ["", f"## Paired deltas ({'all seeds' if label == 'all' else 'seeds 1-5 only, sensitivity'})", "",
                  "| b - a | metric | delta | 95% CI | seeds b better/worse/tied | sign p |", "|---|---|---|---|---|---|"]
        for p in res["pairs"]:
            if p["seeds_set"] == label:
                lines.append(f"| {p['b']} − {p['a']} | {p['metric']} | {p['delta']:+.4f} | [{p['ci95'][0]:+.4f}, "
                             f"{p['ci95'][1]:+.4f}] | {p['seeds_b_better']}/{p['seeds_b_worse']}/{p['seeds_tied']} | {p['sign_p']} |")
    text = "\n".join(lines) + "\n"
    print(text)
    if not a.no_write:
        (ROOT / "notes/figures/paper-seeds.md").write_text(text)
        (ROOT / "notes/figures/paper-seeds.json").write_text(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()

#!/usr/bin/env python
"""Unblind and tally the author's blind labels of the 7-seed sweep (scripts/blind_label_server.py).

  blind_label_score.py                       # the author's labels -> notes/figures/paper-blind-results.md
  blind_label_score.py --who claude          # Claude's claude-visual labels -> paper-blind-claude-results.md

Per arm: usable / fix / reject counts over its 8 cells, and the pass rate of each canon check. Paired: for each pair
of arms, on how many of the 8 shared cells the first is rated better, worse or equal (usable > fix > reject).
Labels are the last row per blind id in notes/figures/paper-blind-anuj.jsonl; unlabelled items are reported.
"""
import argparse
import json
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY = ROOT / "runs/paper-blind/blind-key.json"
WHO = {"anuj": ("paper-blind-anuj.jsonl", "paper-blind-results.md", "the author"),
       "claude": ("paper-blind-claude.jsonl", "paper-blind-claude-results.md", "Claude (claude-visual, an AI rater; not a human label)")}
RANK = {"usable": 2, "fix": 1, "reject": 0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--who", choices=sorted(WHO), default="anuj")
    a = ap.parse_args()
    lab_f, out_f, who = WHO[a.who]
    LABELS, OUT = ROOT / "notes/figures" / lab_f, ROOT / "notes/figures" / out_f
    key = json.loads(KEY.read_text())["key"]
    lab = {}
    for line in LABELS.read_text().splitlines() if LABELS.is_file() else []:
        if line.strip():
            r = json.loads(line)
            lab[r["id"]] = r
    done = {b: lab[b] for b in key if b in lab and lab[b].get("overall") in RANK}
    arms = sorted({v["arm"] for v in key.values()})
    lines = [f"# Blind labels by {who} (7-seed sweep sample)", "",
             f"{len(done)}/{len(key)} items labelled. 8 cells (scenario, seed) x 8 arms; labeller: {who}, blind to "
             "the arm. Overall: usable as is / needs a fix / reject. Checks: share of that arm's items where the check "
             "was ticked as right (only checks shown for the item's characters).", "",
             "| arm | n | usable | fix | reject |", "|---|---|---|---|---|"]
    cell = {}
    for b, v in key.items():
        if b in done:
            cell[(v["arm"], v["scenario"], v["seed"])] = RANK[done[b]["overall"]]
    for a in arms:
        rs = [done[b]["overall"] for b, v in key.items() if v["arm"] == a and b in done]
        lines.append(f"| {a} | {len(rs)} | {rs.count('usable')} | {rs.count('fix')} | {rs.count('reject')} |")
    checks = sorted({c for r in done.values() for c in (r.get("checks") or {})})
    lines += ["", "## Canon checks ticked as right", "", "| check | " + " | ".join(arms) + " |",
              "|---|" + "---|" * len(arms)]
    for c in checks:
        row = []
        for a in arms:
            vals = [done[b]["checks"][c] for b, v in key.items() if v["arm"] == a and b in done and c in (done[b].get("checks") or {})]
            row.append(f"{sum(vals)}/{len(vals)}" if vals else "–")
        lines.append(f"| {c} | " + " | ".join(row) + " |")
    lines += ["", "## Paired by cell (first arm better / worse / equal)", "", "| first | second | better | worse | equal |",
              "|---|---|---|---|---|"]
    cells = sorted({(v["scenario"], v["seed"]) for v in key.values()})
    for a, b in combinations(arms, 2):
        w = l = e = 0
        for s, sd in cells:
            x, y = cell.get((a, s, sd)), cell.get((b, s, sd))
            if x is None or y is None:
                continue
            w, l, e = w + (x > y), l + (x < y), e + (x == y)
        lines.append(f"| {a} | {b} | {w} | {l} | {e} |")
    notes = [(key[b]["arm"], b, done[b]["note"]) for b in done if done[b].get("note")]
    if notes:
        lines += ["", "## Notes", ""] + [f"- {b} ({a}): {n}" for a, b, n in sorted(notes)]
    text = "\n".join(lines) + "\n"
    OUT.write_text(text)
    print(text)


if __name__ == "__main__":
    main()

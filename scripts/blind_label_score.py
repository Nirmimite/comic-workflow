#!/usr/bin/env python
"""Unblind and tally the author's blind labels of the 7-seed sweep (scripts/blind_label_server.py).

  blind_label_score.py                       # the author's labels -> notes/figures/paper-blind-results.md
  blind_label_score.py --who claude          # Claude's claude-visual labels -> paper-blind-claude-results.md
  blind_label_score.py --set prod-blind [--who claude]   # another blind set: runs/<set>/blind-key.json, <set>-*.jsonl

Per arm: usable / fix / reject counts over its 8 cells, and the pass rate of each canon check. Paired: for each pair
of arms, on how many of the 8 shared cells the first is rated better, worse or equal (usable > fix > reject).
Labels are the last row per blind id in notes/figures/paper-blind-anuj.jsonl; unlabelled items are reported.
For the author's labels, a provenance section says, per item, whether the first verdict was independent (recorded
before Claude's labels existed) or reviewed from Claude's label, and whether an independent item was edited later.
Final rows with every check unticked are listed: the page defaults to unticked, so they may be "not assessed".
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
    ap.add_argument("--set", default="paper-blind")
    args = ap.parse_args()
    lab_f, out_f, who = (x.replace("paper-blind", args.set) for x in WHO[args.who])
    LABELS, OUT = ROOT / "notes/figures" / lab_f, ROOT / "notes/figures" / out_f
    key = json.loads((ROOT / "runs" / args.set / "blind-key.json").read_text())["key"]
    lab, rows = {}, []
    for line in LABELS.read_text().splitlines() if LABELS.is_file() else []:
        if line.strip():
            r = json.loads(line)
            lab[r["id"]] = r
            rows.append(r)
    done = {b: lab[b] for b in key if b in lab and lab[b].get("overall") in RANK}
    arms = sorted({v["arm"] for v in key.values()})
    cells_n, arms_n = len({(v["scenario"], v["seed"]) for v in key.values()}), len({v["arm"] for v in key.values()})
    title = "7-seed sweep sample" if args.set == "paper-blind" else args.set
    lines = [f"# Blind labels by {who} ({title})", "",
             f"{len(done)}/{len(key)} items labelled. {cells_n} cells (scenario, seed) x {arms_n} arms; labeller: {who}; the arm "
             "was withheld (it may be visually guessable). Overall: usable as is / needs a fix / reject. Checks: share of that arm's items where the check "
             "was ticked as right (only checks shown for the item's characters).", "",
             "| arm | n | usable | fix | reject |", "|---|---|---|---|---|"]
    cell = {}
    for b, v in key.items():
        if b in done:
            cell[(v["arm"], v["scenario"], v["seed"])] = RANK[done[b]["overall"]]
    for a in arms:
        rs = [done[b]["overall"] for b, v in key.items() if v["arm"] == a and b in done]
        lines.append(f"| {a} | {len(rs)} | {rs.count('usable')} | {rs.count('fix')} | {rs.count('reject')} |")
    items_f = ROOT / "runs" / args.set / "items.json"
    extra = {c for t in json.loads(items_f.read_text()) for c in t.get("extra_checks", [])} if items_f.is_file() else set()
    checks = sorted({c for r in done.values() for c in (r.get("checks") or {})} - extra)  # staging checks apart
    blank = {b for b in done if done[b].get("checks")  # canon checks only: a ticked staging check does not count
             and not any(v for c, v in done[b]["checks"].items() if c not in extra)}
    lines += ["", "## Canon checks ticked as right", "",
              "Rows with every check unticked are left out here as checks not recorded (the page defaults to unticked): "
              + (", ".join(f"{b} ({key[b]['arm']})" for b in sorted(blank)) or "none") + ".", "",
              "| check | " + " | ".join(arms) + " |", "|---|" + "---|" * len(arms)]
    for c in checks:
        row = []
        for a in arms:
            vals = [done[b]["checks"][c] for b, v in key.items()
                    if v["arm"] == a and b in done and b not in blank and c in (done[b].get("checks") or {})]
            row.append(f"{sum(vals)}/{len(vals)}" if vals else "–")
        lines.append(f"| {c} | " + " | ".join(row) + " |")
    if extra:  # per-item staging questions (notes/plan-layered-staging.md S7), scored apart from the canon checks
        lines += ["", "## Staging checks ticked (per-item questions, not canon)", "",
                  "| check | " + " | ".join(arms) + " |", "|---|" + "---|" * len(arms)]
        for c in sorted(extra):
            row = []
            for a in arms:
                vals = [bool((done[b].get("checks") or {}).get(c)) for b, v in key.items()
                        if v["arm"] == a and b in done and c in v.get("staging_checks", [])]
                row.append(f"{sum(vals)}/{len(vals)}" if vals else "–")
            lines.append(f"| {c} | " + " | ".join(row) + " |")
    lines += ["", "## Paired by cell (first arm better / worse / equal" + (", rank only; the staging result is in the"
              " set's own readout" if extra else "") + ")", "", "| first | second | better | worse | equal |",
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
    if args.who == "anuj":
        cf = ROOT / "notes/figures" / WHO["claude"][0].replace("paper-blind", args.set)
        crows = [json.loads(x) for x in cf.read_text().splitlines() if x.strip()] if cf.is_file() else []
        c_at = min((r["at"] for r in crows), default=None)
        claude = {r["id"]: r for r in crows}
        indep, rev, late, edited, kept, changed = [], [], [], [], 0, []
        first_v, verdict_edited = {}, []
        for b in sorted(done):
            mine = [r for r in rows if r["id"] == b]
            first = next((r for r in mine if r.get("overall") in RANK), None)  # first row with a verdict
            if first is not None and not first.get("reviewed_from") and (c_at is None or first["at"] < c_at):
                indep.append(b)
                first_v[b] = first["overall"]
                if c_at and any(r["at"] >= c_at for r in mine):
                    edited.append(b)
                if first["overall"] != done[b]["overall"]:
                    verdict_edited.append(f"{b} {first['overall']}->{done[b]['overall']}")
            elif first is None or not first.get("reviewed_from"):
                late.append(b)  # first verdict after Claude's labels existed, but no record that it was reviewed from one
            else:
                rev.append(b)
                if claude.get(b, {}).get("overall") in RANK:
                    if done[b]["overall"] == claude[b]["overall"]:
                        kept += 1
                    else:
                        changed.append(f"{b} {claude[b]['overall']}->{done[b]['overall']}")
        comp = [b for b in indep if claude.get(b, {}).get("overall") in RANK]  # items Claude gave a verdict
        agree = sum(first_v[b] == claude[b]["overall"] for b in comp)  # against the first independent verdict
        agree_s = f"{agree}/{len(comp)}" if comp else "unavailable (no comparable Claude verdicts)"
        lines += ["", "## Provenance", "",
                  f"- Independent verdicts (first recorded before Claude's labels, {c_at}): {len(indep)} "
                  f"({', '.join(indep) or 'none'}); first verdict same as Claude's on {agree_s}.",
                  f"- Of those, edited after Claude's labels existed (verdict or checks): {', '.join(edited) or 'none'}; "
                  f"final verdict differs from the first: {', '.join(verdict_edited) or 'none'}.",
                  f"- Reviewed starting from Claude's label: {len(rev)}; overall verdict kept {kept}, changed "
                  f"{len(changed)} ({', '.join(changed) or 'none'}).",
                  f"- First verdict after Claude's labels but with no review record: {', '.join(late) or 'none'}."]
        lines.append(f"- Final rows with every check unticked (left out of the check table): {', '.join(sorted(blank)) or 'none'}.")
    notes = [(key[b]["arm"], b, done[b]["note"]) for b in done if done[b].get("note")]
    if notes:
        lines += ["", "## Notes", ""] + [f"- {b} ({a}): {n}" for a, b, n in sorted(notes)]
    text = "\n".join(lines) + "\n"
    OUT.write_text(text)
    print(text)


if __name__ == "__main__":
    main()

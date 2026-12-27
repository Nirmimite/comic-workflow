#!/usr/bin/env python
"""Pre-registered readout of the staging round (notes/plan-layered-staging.md R7, S7, T7) from the author's labels of
runs/staging-blind (notes/figures/staging-blind-anuj.jsonl, last row per id) -> notes/figures/staging-readout.md.

  staging_readout.py [--who claude] [--labels FILE --out FILE]   # --labels/--out: scratch files (tests)

Per cell (all cells of production/layered-staging.yaml in the denominator), with this round's labels of both arms:
- resolved = every staging check of the cell ticked on v2;
- better = v2 rank > v1 rank (usable > fix > reject) AND resolved AND no canon check ticked on v1 is unticked on v2;
- worse = v2 rank < v1 rank OR a new canon failure OR v2 missing (not layered, or not labelled);
- equal otherwise. Success: better >= 4 and worse == 0. Staging checks are kept apart from the canon checks.
Diagnostics (placed-prop checks, contact and height_ratio logs) are reported from runs/layered-staging, never scored.
"""
import argparse
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
RANK = {"usable": 2, "fix": 1, "reject": 0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--who", default="anuj", choices=["anuj", "claude"])
    ap.add_argument("--labels")
    ap.add_argument("--out")
    ap.add_argument("--set", default="staging-blind")
    a = ap.parse_args()
    lab_f = Path(a.labels) if a.labels else ROOT / f"notes/figures/{a.set}-{a.who}.jsonl"
    out_f = Path(a.out) if a.out else ROOT / f"notes/figures/staging-readout{'-claude' if a.who == 'claude' else ''}.md"
    keyd = json.loads((ROOT / "runs" / a.set / "blind-key.json").read_text())
    key, not_layered = keyd["key"], keyd.get("not_layered", {})
    lab = {}
    for line in lab_f.read_text().splitlines() if lab_f.is_file() else []:
        if line.strip():
            r = json.loads(line)
            lab[r["id"]] = r
    spec = yaml.safe_load((ROOT / "production/layered-staging.yaml").read_text())["panels"]
    by = {}
    for b, v in key.items():
        by.setdefault(v["panel"], {})[v["arm"]] = b
    rows, tally = [], {"better": 0, "worse": 0, "equal": 0}
    arm_counts = {"v1": {"usable": 0, "fix": 0, "reject": 0}, "v2": {"usable": 0, "fix": 0, "reject": 0}}
    stag_ticks = {"v1": [0, 0], "v2": [0, 0]}
    match = {"v1": [0, 0], "v2": [0, 0]}
    for p in spec:
        pid, sc = p["id"], p["staging_checks"]
        ids = by.get(pid, {})
        L1, L2 = lab.get(ids.get("v1")), lab.get(ids.get("v2"))
        for arm, L in (("v1", L1), ("v2", L2)):
            if L and L.get("overall") in RANK:
                arm_counts[arm][L["overall"]] += 1
                ch = L.get("checks") or {}
                stag_ticks[arm][0] += sum(bool(ch.get(c)) for c in sc)
                stag_ticks[arm][1] += len(sc)
                if "matches the scenario" in ch:
                    match[arm][0] += bool(ch["matches the scenario"])
                    match[arm][1] += 1
        if pid in not_layered or not (L2 and L2.get("overall") in RANK):
            why = f"v2 missing ({not_layered.get(pid, 'not labelled')})"
            rows.append([pid, ids.get("v1", "-"), (L1 or {}).get("overall", "-"), ids.get("v2", "-"), "-", "-", "-", "worse", why])
            tally["worse"] += 1
            continue
        if not (L1 and L1.get("overall") in RANK):
            rows.append([pid, ids.get("v1", "-"), "-", ids["v2"], L2["overall"], "-", "-", "equal", "v1 not labelled"])
            tally["equal"] += 1
            continue
        c1, c2 = L1.get("checks") or {}, L2.get("checks") or {}
        resolved = all(c2.get(c) for c in sc)
        canon = [c for c in c1 if c not in sc]
        regress = [c for c in canon if c1.get(c) and not c2.get(c)]
        r1, r2 = RANK[L1["overall"]], RANK[L2["overall"]]
        if r2 < r1 or regress:
            v = "worse"
        elif r2 > r1 and resolved:
            v = "better"
        else:
            v = "equal"
        tally[v] += 1
        unres = [c for c in sc if not c2.get(c)]
        rows.append([pid, ids["v1"], L1["overall"], ids["v2"], L2["overall"], "yes" if resolved else "no: " + "; ".join(unres),
                     ", ".join(regress) or "none", v, (L2.get("note") or "").replace("|", "/")])
    unlabelled = sorted(b for b in key if not (lab.get(b) and lab[b].get("overall") in RANK))
    ok = tally["better"] >= 4 and tally["worse"] == 0
    verdict = ("met" if ok else "not met") if not unlabelled else \
        f"not evaluated: {len(unlabelled)} presented item(s) unlabelled ({', '.join(unlabelled)})"
    e08 = [r[7] for r in rows if r[0].startswith("e08")]
    who = "the author" if a.who == "anuj" else "Claude (claude-visual, an AI rater; not a human label)"
    lines = [f"# Staging round readout ({who})", "",
             "Pre-registered in notes/plan-layered-staging.md (R7, S7, T7). Labels: this round's, both arms; "
             f"{sum(1 for b in key if (lab.get(b) or {}).get('overall') in RANK)}/{len(key)} items with a verdict.", "",
             "| cell | v1 id | v1 | v2 id | v2 | staging resolved on v2 | canon regressions | result | v2 note |",
             "|---|---|---|---|---|---|---|---|---|"] + ["| " + " | ".join(map(str, r)) + " |" for r in rows] + [
             "", f"**Better {tally['better']}, worse {tally['worse']}, equal {tally['equal']} of {len(spec)}. "
             f"Success criterion (better >= 4, worse 0): {verdict}.**",
             f"e08 s7 / s42 share their character layers (5 distinct pairs): {', '.join(e08)}.", "",
             "| arm | usable | fix | reject | staging checks ticked | matches the scenario |", "|---|---|---|---|---|---|"]
    for arm in ("v1", "v2"):
        c = arm_counts[arm]
        lines.append(f"| {arm} | {c['usable']} | {c['fix']} | {c['reject']} | {stag_ticks[arm][0]}/{stag_ticks[arm][1]} | "
                     f"{match[arm][0]}/{match[arm][1]} |")
    lines += ["", "## Disclosures (plan R7, S7)", "",
              "- Labels: " + ("the author's, reviewed starting from Claude's claude-visual labels (review mode since "
                              "2026-12-24); not independent." if a.who == "anuj" else "Claude's own (claude-visual), an AI rater.")
              + " One rater.",
              "- Prior exposure: both raters saw every v1 image in layered-blind (2026-12-27).",
              "- The arm is guessable: v2 has new furniture (desk props), and e08 a new Dragon pose.",
              "- Known, unaddressed defects (S7): e07 framing (both small) and Dragon's eyeline (not looking at the laptop);"
              " they do not block \"better\". e07 notes: v1 " + repr((lab.get(by.get("e07-s7", {}).get("v1")) or {}).get("note", "-"))
              + ", v2 " + repr((lab.get(by.get("e07-s7", {}).get("v2")) or {}).get("note", "-")) + ".",
              "- 6 cells = 3 rescues (e08 x2, e12) and 3 controls (e07, e09, e16); e08 s7/s42 share their layers. "
              "Not a production rescue rate.", "",
              "## Diagnostics (runs/layered-staging; not scored)", ""]
    for p in spec:
        d = ROOT / "runs/layered-staging" / p["id"]
        man = d / f"{p['id']}__layers.json"
        dj = d / "staging-diagnostics.json"
        st = json.loads(man.read_text()).get("staging", {}) if man.is_file() else {}
        summ = {k: (v.get("failed") or {kk: v[kk] for kk in ("ratio_before", "ratio_after", "gap_before", "gap_after", "moved")
                                         if kk in v}) for k, v in st.items() if isinstance(v, dict) and "rule" in v}
        lines.append(f"- {p['id']}: {json.dumps(summ)}" + (f"; props {dj.read_text().strip()[:400]}" if dj.is_file() else ""))
    out_f.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

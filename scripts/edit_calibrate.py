#!/usr/bin/env python
"""Offline calibration of the expression-edit check (plan-loop-fixes-2.md issue 2, Codex review 2026-12-15).

The in-region pixel metric (scripts/noop_metric.py) did not separate no-ops from small real edits, so this tests
judge variants on HEAD crops, no generation. For every labelled expression edit of trials 3+4:
  full_yes   yes/no "does this image satisfy <instr>" on the full candidate (current check, first half)
  full_vis   compare(start, cand) "is that change clearly visible" (current check, second half; trial 4 only logged)
  head_yes   the same yes/no on the candidate head crop
  head_vis   the compare on start/candidate head crops
  head_diff  compare on head crops: "is the facial expression in image 2 different from image 1?"
  pre_yes    yes/no on the START: is the request already satisfied (logged hint, Codex: not a stop rule)
-> runs/edit-calibration.jsonl + agreement table.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from judge import LOOP_JUDGE, Judge  # noqa: E402
print(f"[calib] judge model: {LOOP_JUDGE}", flush=True)  # recorded in the log (Codex 2026-12-15)
from iterate import EXPR, crop_to  # noqa: E402

LABELS = ["notes/figures/loop-trial3-human.jsonl", "notes/figures/loop-trial4-human.jsonl"]


def main():
    H = {}
    for f in LABELS:
        for l in open(f):
            r = json.loads(l)
            if r["kind"] == "edit" and any(w in r["instruction"].lower() for w in EXPR):
                H[r["image"]] = r
    amb = {json.loads(l)["image"] for l in open("notes/figures/loop-label-audit.jsonl")}
    H = {k: v for k, v in H.items() if k not in amb}  # ambiguous labels (label audit)
    J = Judge(LOOP_JUDGE)
    rows, heads, pre = [], {}, {}
    for log in sorted(set(Path(h["image"]).parent / "loop.jsonl" for h in H.values())):
        recs = [json.loads(l) for l in open(log)]
        st = next(r for r in recs if r["event"] == "start")
        if st["image"] not in heads:
            heads[st["image"]] = {c["label"]: c.get("head") or c["box"] for c in J.locate(st["image"]).get("chars", [])
                                  if c.get("box")}
        for r in recs:
            if r["event"] != "candidate" or r["image"] not in H:
                continue
            who, instr = r["action"].get("who"), r["instruction"]
            hb = heads[st["image"]].get(who)
            if not hb:
                continue
            sc, cc = crop_to(st["image"], hb, 0.06), crop_to(r["image"], hb, 0.06)
            sat = f"Does this image satisfy this request: \"{instr}\"?"
            vis = (f"Image 2 is an edited version of image 1. The request was: \"{instr}\". "
                   "Is that change clearly visible when you compare image 2 with image 1?")
            key = (st["image"], instr)
            if key not in pre:
                pre[key] = J.yesno(st["image"], sat)["answer"]
            row = {"image": r["image"], "instruction": instr, "human_good": H[r["image"]]["human_good"],
                   "note": H[r["image"]].get("note", ""), "judge_pass": r["pass"],
                   "full_yes": J.yesno(r["image"], sat)["answer"],
                   "full_vis": J.compare(st["image"], r["image"], vis)["answer"],
                   "head_yes": J.yesno(cc, sat)["answer"],
                   "head_vis": J.compare(sc, cc, vis)["answer"],
                   "head_diff": J.compare(sc, cc, "Both images show the same character's face. Is the facial "
                                                  "expression in image 2 clearly different from image 1?")["answer"],
                   "pre_yes": pre[key]}
            rows.append(row)
            print(json.dumps(row), flush=True)
    Path("runs/edit-calibration.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    V = {
        "full_yes&full_vis (current)": lambda r: r["full_yes"] and r["full_vis"],
        "full_yes": lambda r: r["full_yes"], "head_yes": lambda r: r["head_yes"],
        "full_yes&head_vis": lambda r: r["full_yes"] and r["head_vis"],
        "full_yes&head_diff": lambda r: r["full_yes"] and r["head_diff"],
        "head_yes&head_vis": lambda r: r["head_yes"] and r["head_vis"],
        "head_yes&head_diff": lambda r: r["head_yes"] and r["head_diff"],
        "(full_yes|head_yes)&head_vis": lambda r: (r["full_yes"] or r["head_yes"]) and r["head_vis"],
        "(full_yes|head_yes)&head_diff": lambda r: (r["full_yes"] or r["head_yes"]) and r["head_diff"],
    }
    print(f"\n{len(rows)} labelled expression edits ({sum(r['human_good'] for r in rows)} human-good); "
          "NB trial-3 'whiteboard erased' bads are collateral, not check failures")
    print(f"{'variant':36s} agree  false_acc  false_rej   (excluding collateral-only bads: agree)")
    col = lambda r: "whiteboard" in r["note"]  # noqa: E731
    for k, f in V.items():
        p = [bool(f(r)) for r in rows]
        fa = sum(1 for x, r in zip(p, rows) if x and not r["human_good"])
        fr = sum(1 for x, r in zip(p, rows) if not x and r["human_good"])
        sub = [(x, r) for x, r in zip(p, rows) if not col(r)]
        ag = sum(1 for x, r in sub if x == r["human_good"])
        print(f"{k:36s} {len(rows) - fa - fr:3d}/{len(rows)}  {fa:6d}  {fr:9d}   {ag}/{len(sub)}")


if __name__ == "__main__":
    main()

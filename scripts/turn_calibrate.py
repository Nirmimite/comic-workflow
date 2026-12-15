#!/usr/bin/env python
"""Offline calibration of the turn check (plan-loop-fixes-2.md issue 3, Codex review 2026-12-15).

Re-asks the judge, with no generation, on every labelled turn candidate of trials 3+4, using these variants:
  full_yes     yes/no "is X facing <side>" on the full candidate (current check, first half)
  full_more    compare(start, cand) "is X in image 2 turned more toward <side>" on full panels (current, second half)
  crop_yes     the same yes/no on a crop of the character (start box + 0.04)
  crop_more    the compare on start/candidate crops
  crop_more_rev  compare(cand_crop, start_crop): same question, order swapped (a good turn should answer NO)
Writes runs/turn-calibration.jsonl and prints agreement with the human labels per variant and combination.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from judge import LOOP_JUDGE, Judge  # noqa: E402
print(f"[calib] judge model: {LOOP_JUDGE}", flush=True)  # recorded in the log (Codex 2026-12-15)
from iterate import NAME, crop_to  # noqa: E402

LABELS = ["notes/figures/loop-trial3-human.jsonl", "notes/figures/loop-trial4-human.jsonl"]


def main():
    H = {}
    for f in LABELS:
        for l in open(f):
            r = json.loads(l)
            if r["kind"] == "face":
                H[r["image"]] = r
    amb = {json.loads(l)["image"] for l in open("notes/figures/loop-label-audit.jsonl")}
    H = {k: v for k, v in H.items() if k not in amb}  # ambiguous labels (label audit)
    J = Judge(LOOP_JUDGE)
    rows = []
    for log in sorted(set(Path(h["image"]).parent / "loop.jsonl" for h in H.values())):
        recs = [json.loads(l) for l in open(log)]
        st = next(r for r in recs if r["event"] == "start")
        for r in recs:
            if r["event"] != "candidate" or r["image"] not in H:
                continue
            who, side = r["action"]["who"], r["action"]["side"]
            box = st["boxes"].get(who)
            if not box:
                continue
            q = f"Is {NAME[who]} facing toward the {side} side of the image (the viewer's {side})?"
            more = f"Compared with image 1, is {NAME[who]} in image 2 clearly turned more toward the {side} side of the image?"
            sc, cc = crop_to(st["image"], box, 0.04), crop_to(r["image"], box, 0.04)
            row = {"image": r["image"], "human_good": H[r["image"]]["human_good"], "judge_pass": r["pass"],
                   "full_yes": J.yesno(r["image"], q)["answer"],
                   "full_more": J.compare(st["image"], r["image"], more)["answer"],
                   "crop_yes": J.yesno(cc, q.replace(" of the image (the viewer's", " of the picture (the viewer's"))["answer"],
                   "crop_more": J.compare(sc, cc, more)["answer"],
                   "crop_more_rev": J.compare(cc, sc, more)["answer"]}
            rows.append(row)
            print(json.dumps(row), flush=True)
    Path("runs/turn-calibration.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    variants = {
        "full_yes&full_more (current)": lambda r: r["full_yes"] and r["full_more"],
        "full_yes": lambda r: r["full_yes"], "full_more": lambda r: r["full_more"],
        "crop_yes": lambda r: r["crop_yes"], "crop_more": lambda r: r["crop_more"],
        "crop_more&!rev": lambda r: r["crop_more"] and not r["crop_more_rev"],
        "crop_yes&crop_more": lambda r: r["crop_yes"] and r["crop_more"],
        "crop_yes|crop_more": lambda r: r["crop_yes"] or r["crop_more"],
        "full_yes&crop_more": lambda r: r["full_yes"] and r["crop_more"],
        "(full_yes|crop_yes)&(full_more|crop_more)": lambda r: (r["full_yes"] or r["crop_yes"]) and (r["full_more"] or r["crop_more"]),
    }
    print(f"\n{len(rows)} labelled turn candidates ({sum(r['human_good'] for r in rows)} human-good)")
    print(f"{'variant':45s} agree  false_acc  false_rej")
    for k, f in variants.items():
        p = [bool(f(r)) for r in rows]
        fa = sum(1 for x, r in zip(p, rows) if x and not r["human_good"])
        fr = sum(1 for x, r in zip(p, rows) if not x and r["human_good"])
        print(f"{k:45s} {len(rows) - fa - fr:3d}/{len(rows)}  {fa:6d}  {fr:9d}")


if __name__ == "__main__":
    main()

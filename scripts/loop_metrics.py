#!/usr/bin/env python
"""Instruction- and candidate-level metrics of a loop trial against visual labels.
loop_metrics.py runs/loop-trial5 notes/figures/loop-trial5-human.jsonl -> markdown on stdout"""
import hashlib, json, sys
from pathlib import Path

trial, labels = Path(sys.argv[1]), sys.argv[2]
L = {json.loads(l)["image"]: json.loads(l) for l in open(labels)}
sha = lambda p: hashlib.sha1(open(p, "rb").read()).hexdigest()  # noqa: E731
amb_h = {sha(json.loads(l)["image"]) for l in open("notes/figures/loop-label-audit.jsonl")}
amb = {r for r in L if sha(r) in amb_h} | {json.loads(l)["image"] for l in open("notes/figures/loop-label-audit.jsonl")}
ho1 = {l.strip().split("|")[0].strip() for l in open("notes/figures/loop-trial4-heldout.txt") if l.strip()}
inst, cand = [], []
for log in sorted(trial.glob("*/loop.jsonl")):
    recs = [json.loads(l) for l in open(log)]
    by = {}
    for r in recs:
        if r["event"] == "candidate":
            by.setdefault(r["step"], {"cands": []})["cands"].append(r)
        elif r["event"] in ("accept", "give_up"):
            by.setdefault(r["step"], {"cands": []})[r["event"]] = r
    for s, d in by.items():
        c0 = d["cands"][0]
        lab = L.get(c0["image"], {})
        set_ = "held-out-2" if lab.get("heldout2") else "held-out-1" if c0["instruction"] in ho1 else "tuned"
        acc = d.get("accept")
        if acc:
            a = acc["image"]
            good = None if a in amb else L[a]["human_good"]
        else:
            good = False
            if all(c["image"] in amb or c["image"] not in L for c in d["cands"]):
                good = None
        inst.append({"run": log.parent.name, "step": s, "instr": c0["instruction"], "kind": c0["action"]["kind"],
                     "set": set_, "accepted": bool(acc), "review": bool(acc and acc.get("needs_review")), "good": good})
        for c in d["cands"]:
            if c["image"] in amb or c["image"] not in L:
                continue
            cand.append({"kind": c["action"]["kind"], "set": set_, "pass": c["pass"], "good": L[c["image"]]["human_good"]})
def pr(cs):
    tp = sum(c["pass"] and c["good"] for c in cs); fp = sum(c["pass"] and not c["good"] for c in cs)
    fn = sum(not c["pass"] and c["good"] for c in cs)
    return f"{tp}/{tp+fp}", f"{tp}/{tp+fn}"


print(f"## {trial.name}\n\nAmbiguous instructions (all candidates ambiguous) are excluded from every column.\n\n"
      "| set | instructions | accepted | accepted & good | held for review | cand precision | cand recall |\n"
      "|---|---|---|---|---|---|---|")
for st in ("tuned", "held-out-1", "held-out-2", "all"):
    xs = [i for i in inst if (st == "all" or i["set"] == st) and i["good"] is not None]
    cs = [c for c in cand if st == "all" or c["set"] == st]
    if not xs:
        continue
    p, r = pr(cs)
    print(f"| {st} | {len(xs)} | {sum(i['accepted'] for i in xs)} | {sum(i['good'] for i in xs)}/{len(xs)} | "
          f"{sum(i['review'] for i in xs)} | {p} | {r} |")
print(f"\nCandidates labelled (excl. ambiguous): {len(cand)}\n\n| type (all sets) | instr good | cand precision | cand recall |\n|---|---|---|---|")
for k in ("scale", "zoom", "move", "face", "edit"):
    xs = [i for i in inst if i["kind"] == k and i["good"] is not None]
    cs = [c for c in cand if c["kind"] == k]
    tp = sum(c["pass"] and c["good"] for c in cs); fp = sum(c["pass"] and not c["good"] for c in cs)
    fn = sum(not c["pass"] and c["good"] for c in cs)
    print(f"| {k} | {sum(i['good'] for i in xs)}/{len(xs)} | {tp}/{tp+fp} | {tp}/{tp+fn} |")
print("\nFailed / not-good instructions:")
for i in inst:
    if i["good"] is not True:
        print(f"- {i['run']} s{i['step']} [{i['set']}] {i['instr']}: accepted={i['accepted']} good={i['good']}"
              f"{' (held for review)' if i['review'] else ''}")

#!/usr/bin/env python
"""Reuse visual labels for byte-identical candidate images (same seed + same code path -> same pixels).
carry_labels.py runs/loop-trial5/duo-p3  -> prints which candidates are new (need a look) and writes carried labels
to notes/figures/loop-trial5-human.jsonl (labeller + 'carried_from')."""
import hashlib, json, sys
from pathlib import Path

src = ["notes/figures/loop-trial3-human.jsonl", "notes/figures/loop-trial4-human.jsonl", "notes/figures/move-exp-human.jsonl"]
sha = lambda p: hashlib.sha1(open(p, "rb").read()).hexdigest()  # noqa: E731
amb = {json.loads(l)["image"] for l in open("notes/figures/loop-label-audit.jsonl")}
amb_h = {sha(p) for p in amb}  # Codex 2026-12-15: ambiguity by image content, not path
H = {}
for f in src:
    for l in open(f):
        r = json.loads(l)
        h = sha(r["image"])
        if h in amb_h:
            continue
        H.setdefault(h, r)
out = Path("notes/figures/loop-trial5-human.jsonl")
have = {json.loads(l)["image"] for l in open(out)} if out.exists() else set()
new = []
with open(out, "a") as fo:
    for run in sys.argv[1:]:
        for l in open(Path(run) / "loop.jsonl"):
            r = json.loads(l)
            if r["event"] != "candidate" or r["image"] in have:
                continue
            h = hashlib.sha1(open(r["image"], "rb").read()).hexdigest()
            if h in amb_h:
                print("AMBIGUOUS (same pixels as an audited image)", r["image"])
            elif h in H:
                o = H[h]
                fo.write(json.dumps({"run": Path(run).name, "image": r["image"], "step": r["step"], "kind": r["action"]["kind"],
                                     "instruction": r["instruction"], "human_good": o["human_good"], "judge_pass": r["pass"],
                                     "note": o.get("note", ""), "labeller": o["labeller"], "carried_from": o["image"]}) + "\n")
            else:
                new.append((r["step"], r["image"], r["instruction"], r["pass"]))
for n in new:
    print("NEW", *n)
print(len(new), "new")

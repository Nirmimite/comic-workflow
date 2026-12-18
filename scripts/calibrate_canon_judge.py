#!/usr/bin/env python
"""Calibrate the v3 canon questions (notes/plan-layered-pick-v3.md) on already-labelled layers (LOOP_JUDGE).
Writes runs/layers/prod/canon-calibration.jsonl: one row per (layer, question) with raw answer."""
import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from judge import LOOP_JUDGE, Judge  # noqa: E402

Q = {"glasses": ("panda", "Is the panda wearing glasses?", "yes"),
     "logo": ("both", "Is there a logo, brand symbol or any text visible?", "no"),
     "wings": ("dragon", "Does the dragon have wings?", "no"),
     "clothing": ("dragon", "Is the dragon wearing clothing?", "no")}


def strict(raw):
    t = raw.strip().lower()
    return True if t.startswith("yes") else False if t.startswith("no") else None


def items():
    for f in sorted(glob.glob(str(ROOT / "runs/layers/prod/*/*/layer-*-s[0-9]-on-paper.png"))):
        yield f
    for f in sorted(glob.glob(str(ROOT / "runs/layers/prod/calibrate-v2/*/layer-*-on-paper.png"))):
        yield f


J = Judge(LOOP_JUDGE)
out = ROOT / "runs/layers/prod/canon-calibration.jsonl"
with open(out, "w") as fo:
    for f in items():
        who = Path(f).name.split("-")[1]
        for k, (applies, q, exp) in Q.items():
            if applies not in (who, "both"):
                continue
            r = J.ask(f, q + "\nAnswer with one word: yes or no.", max_tokens=8)[0]
            row = {"image": str(Path(f).relative_to(ROOT)), "char": who, "q": k, "raw": r.strip()[:40],
                   "answer": strict(r), "expected": exp == "yes", "judge": LOOP_JUDGE}
            fo.write(json.dumps(row) + "\n")
            fo.flush()
print("wrote", out)

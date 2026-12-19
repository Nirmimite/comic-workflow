#!/usr/bin/env python
"""The A4 caption step, reconstructed 2026-12-19 (it was run inline on 2026-12-13 and not saved as a script).

caption_A4 = caption_A3 + ", with <props> in the scene" before ", no text", where <props> are the audit's visible props
that are on the whitelist (exact match, whitelist order) and not already named in the caption. Published crops are
treated like any other row. Reproduces all 365 recorded caption_A4 values from the recorded sources (checked by --verify).

  a4_prop_captions.py --verify                                   # recorded sources -> must equal caption_A4
  a4_prop_captions.py --in data/captions-A4-fixed.jsonl --out data/captions-A4-fixed.jsonl   # recompute on true sources
"""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIT = ROOT / "data/audit/vlm-anthropic--claude-haiku-5.5.jsonl"
WHITELIST = ["laptop", "mug", "monitor", "keyboard", "tablet", "book", "notebook", "plant", "window", "city skyline",
             "desk", "chair"]


def audit():
    rows = (json.loads(line) for line in open(AUDIT))
    return {r["file"]: r for r in rows if "flags" in r}


def caption_a4(caption_a3: str, props) -> str:
    props = [str(p).lower() for p in (props or [])]
    add = [w for w in WHITELIST if w in props and not re.search(r"\b" + w + r"s?\b", caption_a3)]
    return caption_a3.replace(", no text", f", with {', '.join(add)} in the scene, no text", 1) if add else caption_a3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", default="data/captions-A4.jsonl")
    ap.add_argument("--out")
    ap.add_argument("--verify", action="store_true", help="recompute from the recorded sources and compare")
    a = ap.parse_args()
    A = audit()
    rows = [json.loads(line) for line in open(ROOT / a.inp)]
    if a.verify:
        bad = [r["image"] for r in rows
               if caption_a4(r["caption_A3"], A[r.get("source_recorded", r["source"])]["answers"].get("props")) != r["caption_A4"]]
        print({"rows": len(rows), "reproduced": len(rows) - len(bad), "mismatch": bad[:5]})
        raise SystemExit(1 if bad else 0)
    changed = 0
    for r in rows:
        new = caption_a4(r["caption_A3"], A[r["source"]]["answers"].get("props"))
        if new != r["caption_A4"]:
            r.setdefault("caption_A4_recorded", r["caption_A4"])
            r["caption_A4"] = new
            changed += 1
    with open(ROOT / (a.out or a.inp), "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print({"rows": len(rows), "caption_A4_changed": changed})


if __name__ == "__main__":
    main()

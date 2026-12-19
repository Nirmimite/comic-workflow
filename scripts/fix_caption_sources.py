#!/usr/bin/env python
"""Correct the `source` field of data/captions-A4.jsonl by content hash (found 2026-12-19).

The A4 build looked sources up by cell filename, and filenames repeat across teacher models, so 123/365 records name a
same-named Hunyuan cell instead of the image that was actually trained on. This writes data/captions-A4-fixed.jsonl:
identical records, except `source` = the one file under data/ whose sha256 equals train/data-A4/<image>.png, and
`source_recorded` = the old value on the corrected rows. Fails if any image has zero or several candidate sources.

  fix_caption_sources.py [--captions data/captions-A4.jsonl] [--train train/data-A4] [--out data/captions-A4-fixed.jsonl]
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--captions", default="data/captions-A4.jsonl")
    ap.add_argument("--train", default="train/data-A4")
    ap.add_argument("--out", default="data/captions-A4-fixed.jsonl")
    a = ap.parse_args()
    by_hash = collections.defaultdict(list)
    for p in sorted((ROOT / "data").rglob("*.png")):
        if "refs" not in p.relative_to(ROOT / "data").parts:  # data/refs are eval references, never training sources
            by_hash[sha(p)].append(p.relative_to(ROOT).as_posix())
    rows, fixed, problems = [], collections.Counter(), []
    for line in open(ROOT / a.captions):
        r = json.loads(line)
        h = sha(ROOT / a.train / f"{r['image']}.png")
        if (ROOT / r["source"]).exists() and sha(ROOT / r["source"]) == h:
            rows.append(r)
            continue
        cand = by_hash.get(h, [])
        if len(cand) != 1:
            problems.append((r["image"], cand))
            continue
        fixed[cand[0].split("/")[-2]] += 1
        rows.append({**r, "source": cand[0], "source_recorded": r["source"]})
    if problems:
        raise SystemExit(f"{len(problems)} images without exactly one source: {problems[:5]}")
    with open(ROOT / a.out, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print({"rows": len(rows), "corrected": sum(fixed.values()), "by_true_source": dict(fixed)})


if __name__ == "__main__":
    main()

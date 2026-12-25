#!/usr/bin/env python
"""Build train/data-A5 from data-A4 (approved Anuj, 2026-12-14).

Fixes "captions describe the request, not the image":
  1. Teacher cells with anatomy/canon audit flags are dropped (published crops are never dropped: hand-checked).
  2. Single-character teacher cells whose COARSE view (front / three-quarter / profile / rear / rear three-quarter)
     differs from the audited view (and no head-turned pose like "looking back over the shoulder") get the view phrase replaced by the audited coarse view, without left/right
     (the VLM's left/right is unreliable). Published-crop captions are kept (hand-written).
  3. Class nouns after the triggers: "dvpnda panda", "vbdrgn wingless dragon".
Published crops keep their 3x repeats. Log: data/captions-A5.jsonl.

A6 (2026-12-19) = the same rules on corrected sources (scripts/fix_caption_sources.py):
  build_data_A5.py --captions data/captions-A4-fixed.jsonl --dst train/data-A6 --log data/captions-A6.jsonl
Defaults reproduce A5 exactly. Since 2026-12-25 the licence gate (scripts/licence_gate.py) runs first and refuses
to build if any source image comes from a model whose terms do not allow training; A5 and A6 no longer pass it.
"""
import argparse
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "train/data-A4"
DROP = ("characters", "extra character", "panda ears", "panda eye patches", "spectacles", "no hoodie", "panda no arms",
        "dragon no arms", "panda head deformed", "dragon head deformed", "dragon tails", "dragon human-like hands",
        "dragon wings", "dragon clothing", "hybrid", "extra/missing limbs", "limb on wrong", "duplicated prop",
        "missing hand", "laptop with", "text/symbols", "speech bubble")
VIEW_RE = re.compile(r"(full |pure )?(rear three-quarter view|rear three-quarter|full rear view from behind|rear view from behind|"
                     r"rear view|(left|right)-facing profile|profile view|profile|three-quarter view facing (left|right)|"
                     r"three-quarter view|three-quarter|front view)( facing (left|right))?", re.I)
PHRASE = {"front": "front view", "3q": "three-quarter view", "profile": "profile view", "rear": "rear view",
          "rear3q": "rear three-quarter view"}


def coarse(v: str | None):
    v = (v or "").lower()
    if "rear three-quarter" in v:
        return "rear3q"
    if "rear" in v or "from behind" in v:
        return "rear"
    if "profile" in v:
        return "profile"
    if "three-quarter" in v:
        return "3q"
    if "front" in v:
        return "front"
    return None


def nouns(cap: str) -> str:
    return re.sub(r"\bvbdrgn\b", "vbdrgn wingless dragon", re.sub(r"\bdvpnda\b", "dvpnda panda", cap))



def overlaps(dst: Path, src: Path) -> bool:
    """True if deleting dst would touch src (same folder, or one inside the other)."""
    d, s = Path(dst).resolve(), Path(src).resolve()
    return d == s or s.is_relative_to(d) or d.is_relative_to(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--captions", default="data/captions-A4.jsonl")
    ap.add_argument("--dst", default="train/data-A5")
    ap.add_argument("--log", default="data/captions-A5.jsonl")
    args = ap.parse_args()
    DST = (ROOT / args.dst).resolve()
    from licence_gate import enforce  # every source must allow training on its outputs (data/source-terms.yaml)
    import hashlib
    rows = [json.loads(l) for l in open(ROOT / args.captions) if l.strip()]
    enforce([r["source"] for r in rows], args.captions)
    sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    off = [r["image"] for r in rows if not (ROOT / r["source"]).is_file() or sha(SRC / f"{r['image']}.png") != sha(ROOT / r["source"])]
    if off:  # the pixels copied must be the source whose licence was checked
        raise SystemExit(f"licence gate: {len(off)} images differ from their recorded source (e.g. {off[:3]}); refusing")
    if overlaps(DST, SRC):
        raise SystemExit(f"--dst {DST} overlaps the source {SRC}; refusing to delete it")
    audit = {}
    for l in open(ROOT / "data/audit/vlm-anthropic--claude-haiku-5.5.jsonl"):
        r = json.loads(l)
        if "flags" in r:
            audit[r["file"]] = r
    if DST.exists():
        shutil.rmtree(DST)
    DST.mkdir(parents=True)
    for p in SRC.glob("preview_*.txt"):
        shutil.copy(p, DST / p.name)
    for p in SRC.glob("preview_*.txt"):  # previews use the same class nouns as the captions
        (DST / p.name).write_text(nouns(p.read_text().strip()))
    log, stats = [], {"kept": 0, "dropped": 0, "view_rewritten": 0, "files": 0}
    for l in open(ROOT / args.captions):
        r = json.loads(l)
        pub = "crops_clean" in r["source"] or r.get("repeats", 1) > 1
        a = audit.get(r["source"])
        cap, why = r["caption_A4"], []
        bad = [f for f in (a or {}).get("flags", []) if f.startswith(DROP)]
        if bad and not pub:
            stats["dropped"] += 1
            log.append({**r, "dropped": bad})
            continue
        is_duo = "dvpnda" in cap and "vbdrgn" in cap
        turned = any(w in cap for w in ("shoulder", "looking back", "glanc"))  # head turned: body view ambiguous
        if a and not pub and not is_duo and not turned:
            want, have = coarse(a["answers"].get("view")), coarse(cap)
            if want and want != have:
                m = VIEW_RE.search(cap)
                parts = cap.split(", ")
                if m:
                    cap = VIEW_RE.sub(PHRASE[want], cap, count=1)
                else:  # no view phrase: insert after the style token
                    cap = ", ".join(parts[:2] + [PHRASE[want]] + parts[2:])
                why.append(f"view {have}->{want}")
                stats["view_rewritten"] += 1
        cap = nouns(cap)
        reps = r.get("repeats", 1)
        for k in range(1, reps + 1):
            stem = r["image"] + ("" if k == 1 else f"__rep{k}")
            shutil.copy(SRC / f"{r['image']}.png", DST / f"{stem}.png")
            (DST / f"{stem}.txt").write_text(cap)
            stats["files"] += 1
        stats["kept"] += 1
        log.append({**r, "caption_A5": cap, "changes": why})  # key kept as caption_A5 for every build
    with open(ROOT / args.log, "w") as f:
        for x in log:
            f.write(json.dumps(x) + "\n")
    print(stats)


if __name__ == "__main__":
    main()

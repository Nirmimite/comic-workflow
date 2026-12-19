#!/usr/bin/env python
"""Per-image provenance of a training set build (default A6): where each image came from and under which terms.

For every image in the build log (data/captions-A6.jsonl), kept or dropped: the true source file (content-hash matched,
see fix_caption_sources.py), its sha256, the origin class, the generating model and route, the approval record, the
final caption, and the drop reason. Origins:
  published-comic    crops of the published Dev Panda & Vibe Dragon comics (text removed by a local FLUX 3 edit)
  local-flux         generated locally with mflux (FLUX 3 Image Klein weights; FLUX Kommunity licence for the weights)
  openrouter-<model> generated through OpenRouter by a third-party model; that provider's output terms apply

  dataset_provenance.py [--log data/captions-A6.jsonl] [--out data/train-manifests/train-data-A6-provenance.jsonl]
Prints counts per origin for kept images.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", default="data/captions-A6.jsonl")
    ap.add_argument("--out", default="data/train-manifests/train-data-A6-provenance.jsonl")
    a = ap.parse_args()
    manifest = {}
    for line in open(ROOT / "data/manifest.jsonl"):
        r = json.loads(line)
        manifest[r["file"]] = r
    rows, kept = [], collections.Counter()
    for line in open(ROOT / a.log):
        r = json.loads(line)
        src = r["source"]
        cell = ROOT / src.replace(".png", ".json")
        meta = json.loads(cell.read_text()) if cell.exists() and "incoming/cells" in src else {}
        man = manifest.get(src, {})
        origin = meta.get("origin") or man.get("origin") or ("published-comic" if "crops_clean" in src else "unknown")
        if origin.startswith("flux") or "incoming/flux" in src:
            origin = "local-flux"
        out = {"image": r["image"], "source": src, "sha256": hashlib.sha256((ROOT / src).read_bytes()).hexdigest(),
               "origin": origin, "model": meta.get("model") or man.get("model") or man.get("edit") or man.get("origin"),
               "route": "openrouter" if origin.startswith("openrouter") else "local",
               "approved_by": meta.get("approved_by") or man.get("approved_by"),
               "approved_at": meta.get("approved_at") or man.get("approved_at"),
               "repeats": r.get("repeats", 1), "kept": "dropped" not in r,
               "caption": r.get("caption_A5"), "dropped": r.get("dropped"), "changes": r.get("changes"),
               "source_recorded": r.get("source_recorded")}
        rows.append(out)
        if out["kept"]:
            kept[origin] += 1
    (ROOT / a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(ROOT / a.out, "w") as f:
        for x in rows:
            f.write(json.dumps(x) + "\n")
    print({"rows": len(rows), "kept": sum(kept.values()), "kept_by_origin": dict(kept),
           "unknown": sum(x["origin"] == "unknown" for x in rows)})


if __name__ == "__main__":
    main()

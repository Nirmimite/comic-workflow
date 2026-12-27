#!/usr/bin/env python
"""Write a layered-retry spec stub from a flat panel that was rejected at review (notes/plan-layered-staging.md item 8,
R8). Routing: two-shots go flat first (make_panel.py); a flat two-shot rejected at review may be redone on the layered
route. The layered composite needs its own review and sign-off to ship; a failed retry leaves the flat rejected.
There is no automatic judge-based routing (the judge was not validated against the author's reject labels).

  layered_spec_stub.py PANEL_SPEC --panel ID --seed S --flat runs/.../out/ID__sS.png [--plate TEXT] > stub.yaml
  make_layered.py stub.yaml --out runs/scratch --steps none     # preflight; refuses while any TODO is left

The stub keeps the panel's text, size, effective refs and seed (target_seed = the rejected seed), records the rejected
flat's path, seed and sha256, turns each bbox into an anchor box with its `desc` as the layer pose, and writes TODO for
anything it cannot know: a missing bbox or desc, the plate text (the setting without the characters; --plate fills
it), and the support of any pose that rests on something. The staging keys (props, height_ratio, contact) are
experimental: the staging round did not meet its criterion (notes/figures/staging-readout.md); the stub does not add them.
"""
import argparse
import hashlib
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cast import CAST  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SUPPORT_RE = r"\b(lean|leans|leaning|sit|sits|sitting|seated|resting|rests on|rest on|kneel|kneeling|perch|perched)\b"


def shown(f):
    """a path relative to the checkout when inside it, else as given"""
    if f is None:
        return None
    r = Path(f).resolve()
    return str(r.relative_to(ROOT)) if r.is_relative_to(ROOT) else str(f)


def stub(spec, pid, seed, flat, plate=None):
    p = next((q for q in spec["panels"] if q["id"] == pid), None)
    if p is None:
        raise SystemExit(f"no panel {pid}")
    if len(p["chars"]) < 2:
        raise SystemExit(f"{pid}: the layered retry is for two-shots")
    seeds = p.get("seeds", spec.get("seeds", [1, 2]))
    if seed not in seeds:
        raise SystemExit(f"{pid}: seed {seed} not among the panel's seeds {seeds}")
    flat_arg, flat = flat, Path(flat)
    if not flat.is_file():
        raise SystemExit(f"{flat}: rejected flat image not found")
    refs = p.get("refs") or [x for c in p["chars"] for x in CAST.refs[c][:2]]
    boxes = {b["id"]: b for b in p.get("bbox", [])}
    layers = {}
    for z, c in enumerate(p["chars"], 1):
        b = boxes.get(c, {})
        pose = b.get("desc") or "TODO: full-body pose of this character alone"
        L = {"z": z, "refs": [r for r in refs if r.startswith(c)] or refs, "pose": pose, "props": []}
        if re.search(SUPPORT_RE, pose.lower()):
            L["support"] = "TODO: what the pose rests on (a prop of this layer or a plate_props entry)"
        layers[c] = L
    out = {"id": pid, "chars": list(p["chars"]), "size": p.get("size", spec.get("size", [1024, 1024])),
           "target_seed": seed, "control_seed": next((s for s in seeds if s != seed), seed),
           "refs": refs, "text": p["text"],
           "bbox": [{"id": c, "bbox": boxes.get(c, {}).get("bbox") or "TODO: [top, left, bottom, right] on 0-1000",
                     "desc": boxes.get(c, {}).get("desc", "TODO")} for c in p["chars"]],
           "plate": plate or "TODO: the setting without the characters",
           "anchor": "bbox", "layers": layers,
           "retry_of": {"spec": shown(spec.get("_path")), "panel": pid, "flat": shown(flat_arg), "seed": seed, "sha256": hashlib.sha256(flat.read_bytes()).hexdigest()}}
    return {"layer_seeds": [1, 2, 3, 4], "panels": [out]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--panel", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--flat", required=True, help="the rejected flat image")
    ap.add_argument("--plate", help="plate text: the setting without the characters")
    a = ap.parse_args()
    spec = yaml.safe_load(Path(a.spec).read_text())
    spec["_path"] = a.spec
    print("# Layered retry stub (scripts/layered_spec_stub.py): edit every TODO, then preflight with make_layered.py.\n"
          "# The layered composite needs its own review and sign-off; a failed retry leaves the flat rejected.")
    print(yaml.safe_dump(stub(spec, a.panel, a.seed, a.flat, a.plate), sort_keys=False, width=200, allow_unicode=True))


if __name__ == "__main__":
    main()

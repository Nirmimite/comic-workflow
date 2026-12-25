#!/usr/bin/env python
"""Licence gate: an image may enter a training set only if every model that made or edited it allows training on its
outputs (data/source-terms.yaml says `train: allowed`). A source with no entry, or `unclear`, is blocked.

  licence_gate.py                                   # check the A6 build log (data/captions-A6.jsonl)
  licence_gate.py --log data/captions-A4-fixed.jsonl  # any caption log with a `source` per row
Prints one row per source model (images, status, clause) and exits 1 if any kept image is blocked.

Used by build_data_A5.py (before a training set is built), publish_hf.py (before a full LoRA or dataset upload) and
intake_cells.py (an unregistered model is refused at intake). Added 2026-12-25, after FLUX 3 Image Klein's licence
section 4(b) was found only after release.
"""
import argparse
import collections
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TERMS = ROOT / "data/source-terms.yaml"


def load_terms(path=TERMS):
    return yaml.safe_load(Path(path).read_text()) or {}


def load_manifest():
    out = {}
    p = ROOT / "data/manifest.jsonl"
    for line in open(p) if p.is_file() else []:
        r = json.loads(line)
        out[r["file"]] = r
    return out


def models_of(src, manifest, extra=()):
    """Every model recorded as having made or edited the image at repo-relative path `src` (all recorded fields, not
    the first one found). Nothing recorded -> ["unknown"], which is blocked."""
    cell = ROOT / src.replace(".png", ".json")
    meta = json.loads(cell.read_text()) if cell.is_file() and "incoming/cells" in src else {}
    recs = [meta, manifest.get(src, {}), *extra]  # every record counts (cell, manifest, provenance row); none masks another
    origins = [r["origin"] for r in recs if r.get("origin")]
    models = [r[k] for r in recs for k in ("model", "edit") if r.get(k)]
    for origin in origins:
        if origin.startswith("local-flux3"):
            models.append("local-flux3-q8")
        elif origin.startswith("openrouter-"):  # openrouter-<org>--<model>
            models.append(origin[len("openrouter-"):].replace("--", "/", 1))
        elif origin not in ("published-comic", "local-flux"):
            models.append(origin)  # an origin with no rule is checked as a model id (unregistered -> blocked)
    if "incoming/flux" in src or "local-flux" in origins:
        models.append("local-flux3-q8")
    if "crops" in src and ("published-comic" in origins or not origins):
        models.append("openai-chatgpt")  # the published comic art the crop was cut from
    out = list(dict.fromkeys(models))  # unique, in order
    return out or ["unknown"]


def lineage(src, terms, manifest, extra=()):
    """models_of plus every `upstream` of those models, followed to the end (cycle-safe)."""
    chain, todo = [], list(models_of(src, manifest, extra))
    while todo:
        m = todo.pop(0)
        if m in chain:
            continue
        chain.append(m)
        up = (terms.get(m) or {}).get("upstream")
        todo += up if isinstance(up, list) else [up] if up else []
    return chain


def status(model, terms):
    e = terms.get(model)
    return (e or {}).get("train", "blocked"), e


def check(sources, terms=None, manifest=None, extra=None):
    """sources: repo-relative image paths; extra: {source: [records]} such as provenance rows, checked as well.
    Returns (per-model counts, {model: status}, blocked source list)."""
    extra = extra or {}
    terms = load_terms() if terms is None else terms
    manifest = load_manifest() if manifest is None else manifest
    count, st, blocked = collections.Counter(), {}, []
    for src in sources:
        bad = False
        for m in lineage(src, terms, manifest, extra.get(src, ())):
            count[m] += 1
            st[m] = status(m, terms)[0]
            bad |= st[m] != "allowed"
        if bad:
            blocked.append(src)
    return count, st, blocked


def report(count, st, terms):
    lines = ["| source model | images | train | clause |", "|---|---|---|---|"]
    for m, n in count.most_common():
        e = terms.get(m) or {}
        lines.append(f"| {m} | {n} | {st[m]} | {e.get('clause', 'no entry in data/source-terms.yaml')} |")
    return "\n".join(lines)


def enforce(sources, what, extra=None):
    """Raise SystemExit with the report if any source is not allowed to train."""
    terms = load_terms()
    if not sources:
        raise SystemExit(f"licence gate: no source images recorded for {what}; refusing (lineage unknown)")
    count, st, blocked = check(sources, terms, extra=extra)
    if blocked:
        raise SystemExit(f"licence gate: {len(blocked)} of {len(sources)} images in {what} come from sources whose "
                         f"terms do not allow training (data/source-terms.yaml):\n" + report(count, st, terms))


IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".heic", ".avif"}
ADAPTERS = ROOT / "data/train-manifests/adapters.jsonl"  # {"file", "sha256", "run"} per released adapter file


def adapter_sources(path, registry=ADAPTERS):
    """Kept training sources of the LoRA file at `path`. The file must be bound to a training run by name and sha256 in
    adapters.jsonl, and that run must have a provenance manifest; otherwise its lineage is unknown and this returns []
    (enforce() then refuses it). No adapter is bound yet."""
    import hashlib
    path = Path(path)
    rows = [json.loads(x) for x in open(registry) if x.strip()] if Path(registry).is_file() else []
    bound = next((r for r in rows if r["file"] == path.name), None)
    if not bound or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != bound["sha256"]:
        return []
    prov = ROOT / f"data/train-manifests/train-data-{bound['run']}-provenance.jsonl"
    if not prov.is_file():
        return []
    return [r for r in map(json.loads, open(prov)) if r.get("kept")]  # provenance rows (source, model, origin, ...)


def enforce_rows(rows, what):
    """enforce() on provenance rows: each row's own model and origin are checked with the source's other records."""
    extra = {}
    for r in rows:
        extra.setdefault(r["source"], []).append({k: r.get(k) for k in ("model", "origin")})
    enforce([r["source"] for r in rows], what, extra)


def load_provenance(prov):
    """Kept rows of a provenance manifest and the sha256 of the exact bytes parsed. Duplicate kept image keys are
    refused, so that no row can hide another."""
    import hashlib
    data = Path(prov).read_bytes()
    rows = [json.loads(x) for x in data.decode().splitlines() if x.strip()]
    kept = [r for r in rows if r.get("kept")]
    dup = sorted({r["image"] for r in kept if sum(x["image"] == r["image"] for x in kept) > 1})
    if dup:
        raise SystemExit(f"licence gate: duplicate kept image keys in {prov} (e.g. {dup[:3]}); refusing")
    return kept, hashlib.sha256(data).hexdigest()


def gate_dir(data_dir, prov):
    """Every PNG in a training directory must be a kept row of `prov` with the same sha256, and every kept row must
    pass the gate. Returns ({png path: sha256}, kept rows, provenance sha256). Raises SystemExit."""
    import hashlib
    kept, prov_sha = load_provenance(prov)
    by = {r["image"]: r for r in kept}
    sums, bad = {}, []
    other = sorted(p.name for p in Path(data_dir).iterdir()  # anything a trainer could load that is not a .png
                   if p.suffix.lower() in IMAGE_EXT and p.suffix != ".png")
    if other:
        raise SystemExit(f"licence gate: non-PNG images in {data_dir} (e.g. {other[:3]}); only provenance-checked "
                         ".png files are allowed")
    for p in sorted(Path(data_dir).glob("*.png")):
        r = by.get(p.stem.split("__rep")[0])
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        if r is None or h != r["sha256"]:
            bad.append(p.name)
        sums[p] = h
    if bad:
        raise SystemExit(f"licence gate: {len(bad)} images in {data_dir} are not kept provenance rows with a matching "
                         f"sha256 (e.g. {bad[:3]}); refusing")
    enforce_rows(kept, str(data_dir))
    return sums, kept, prov_sha


def train_preflight(config):
    """Before mflux-train: the config's data directory (train/data-<run>) must match its provenance manifest
    data/train-manifests/train-data-<run>-provenance.jsonl, and every source must allow training."""
    cfg = Path(config)
    data_dir = (cfg.parent / json.loads(cfg.read_text())["data"]).resolve()
    run = data_dir.name.removeprefix("data-")
    prov = ROOT / f"data/train-manifests/train-data-{run}-provenance.jsonl"
    if not prov.is_file():
        raise SystemExit(f"licence gate: no provenance manifest for {data_dir.name} ({prov.name}); refusing to train")
    gate_dir(data_dir, prov)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", default="data/captions-A6.jsonl")
    ap.add_argument("--train-config", help="check a training config's data directory instead (exit 1 if refused)")
    a = ap.parse_args()
    if a.train_config:
        train_preflight(a.train_config)
        print("licence gate: training data allowed")
        return
    rows = [json.loads(x) for x in open(ROOT / a.log) if x.strip()]
    sources = [r["source"] for r in rows if "dropped" not in r or not r["dropped"]]
    terms = load_terms()
    count, st, blocked = check(sources, terms)
    print(report(count, st, terms))
    print(f"\n{len(sources)} kept images; blocked: {len(blocked)}")
    sys.exit(1 if blocked or not sources else 0)  # an empty log has unknown lineage


if __name__ == "__main__":
    main()

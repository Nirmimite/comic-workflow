#!/usr/bin/env python
"""Licence gate tests (scripts/licence_gate.py) on synthetic terms and manifests, plus the real A6 build.

  python tests/test_licence_gate.py
CPU only; reads data/ but writes nothing.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import licence_gate as g  # noqa: E402

TERMS = {"ok-model": {"train": "allowed"}, "maybe": {"train": "unclear"}, "no": {"train": "blocked"},
         "edit-ok": {"train": "allowed", "upstream": "art-model"}, "art-model": {"train": "unclear"},
         "hop1": {"train": "allowed", "upstream": "hop2"}, "hop2": {"train": "allowed", "upstream": "hop3"},
         "hop3": {"train": "blocked"}, "loop-a": {"train": "allowed", "upstream": "loop-b"},
         "loop-b": {"train": "allowed", "upstream": "loop-a"}}
MAN = {"data/x/a.png": {"model": "ok-model"}, "data/x/b.png": {"model": "maybe"}, "data/x/c.png": {"model": "no"},
       "data/x/d.png": {"model": "not-registered"}, "data/x/e.png": {"edit": "edit-ok"},
       "data/crops/f.png": {"origin": "published-comic", "model": "ok-model"},
       "data/x/g.png": {"model": "ok-model", "edit": "not-registered"}, "data/x/h.png": {"model": "hop1"},
       "data/x/i.png": {"model": "loop-a"}}
fails = 0


def expect(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("PASS" if ok else "FAIL"), name, "" if ok else f"got {got!r} want {want!r}")


def blocked(src):
    return g.check([src], TERMS, MAN)[2] == [src]


def blocked_with(src, man, terms):
    return g.check([src], {**TERMS, **terms}, man)[2] == [src]


expect("allowed source passes", blocked("data/x/a.png"), False)
expect("unclear source is blocked", blocked("data/x/b.png"), True)
expect("blocked source is blocked", blocked("data/x/c.png"), True)
expect("unregistered source is blocked", blocked("data/x/d.png"), True)
expect("allowed edit of restricted art is blocked (upstream)", blocked("data/x/e.png"), True)
expect("comic crop also checks the comic art model", g.models_of("data/crops/f.png", MAN), ["ok-model", "openai-chatgpt"])
expect("comic crop with unregistered art model is blocked", blocked("data/crops/f.png"), True)
expect("no recorded model is 'unknown' and blocked", (g.models_of("data/x/zz.png", {}), blocked("data/x/zz.png")),
       (["unknown"], True))

expect("allowed model does not mask an unregistered edit", blocked("data/x/g.png"), True)
expect("upstream followed past one hop", (g.lineage("data/x/h.png", TERMS, MAN), blocked("data/x/h.png")),
       (["hop1", "hop2", "hop3"], True))
expect("upstream cycle terminates", g.lineage("data/x/i.png", TERMS, MAN), ["loop-a", "loop-b"])
try:
    g.enforce([], "an empty set")
    expect("empty source list is refused", "passed", "refused")
except SystemExit:
    expect("empty source list is refused", "refused", "refused")
import hashlib, tempfile  # noqa: E401,E402
with tempfile.TemporaryDirectory() as d:
    lora = Path(d) / "A6-step0001320.safetensors"
    lora.write_bytes(b"weights")
    reg = Path(d) / "adapters.jsonl"
    expect("unbound adapter has no sources (refused)", g.adapter_sources(lora, reg), [])
    reg.write_text(json.dumps({"file": lora.name, "sha256": hashlib.sha256(b"weights").hexdigest(), "run": "A6"}) + "\n")
    expect("bound adapter maps to its run's 270 kept rows", len(g.adapter_sources(lora, reg)), 270)
    lora.write_bytes(b"other weights")
    expect("adapter whose sha256 changed is refused", g.adapter_sources(lora, reg), [])
    reg.write_text(json.dumps({"file": lora.name, "sha256": hashlib.sha256(b"other weights").hexdigest(), "run": "A4"}) + "\n")
    expect("adapter bound to a run without provenance is refused", g.adapter_sources(lora, reg), [])
expect("cell origin does not mask a conflicting manifest origin",
       blocked_with("data/incoming/cells/x/q.png", {"data/incoming/cells/x/q.png": {"origin": "openrouter-no--model"}},
                    {"no/model": {"train": "blocked"}}), True)

expect("provenance row model is checked (an allowed source record does not mask it)",
       g.check(["data/x/a.png"], TERMS, MAN, {"data/x/a.png": [{"model": "no"}]})[2], ["data/x/a.png"])
expect("crop with published-comic in any record checks the comic art model",
       "openai-chatgpt" in g.models_of("data/crops/f.png", {"data/crops/f.png": {"origin": "published-comic"}},
                                       [{"origin": "openrouter-ok--model"}]), True)

with tempfile.TemporaryDirectory() as d:
    prov = Path(d) / "train-data-T-provenance.jsonl"
    row = {"image": "x", "source": "data/x/a.png", "sha256": "0", "kept": True}
    prov.write_text(json.dumps({**row, "model": "no"}) + "\n" + json.dumps({**row, "model": "ok-model"}) + "\n")
    try:
        g.load_provenance(prov)
        expect("duplicate kept image keys are refused", "passed", "refused")
    except SystemExit:
        expect("duplicate kept image keys are refused", "refused", "refused")
    prov.write_text(json.dumps(row) + "\n")
    (Path(d) / "y.png").write_bytes(b"png")
    try:
        g.gate_dir(d, prov)
        expect("a PNG with no provenance row is refused", "passed", "refused")
    except SystemExit as e:
        expect("a PNG with no provenance row is refused", "not kept provenance rows" in str(e), True)
with tempfile.TemporaryDirectory() as d:
    prov = Path(d) / "p.jsonl"
    prov.write_text("")
    (Path(d) / "z.WEBP").write_bytes(b"x")
    try:
        g.gate_dir(d, prov)
        expect("a non-PNG image a trainer could load is refused", "passed", "refused")
    except SystemExit as e:
        expect("a non-PNG image a trainer could load is refused", "non-PNG" in str(e), True)
try:
    g.train_preflight(ROOT / "train/configs/A5-flux2-base4b-recaptioned.json")
    expect("training without a provenance manifest is refused", "passed", "refused")
except SystemExit:
    expect("training without a provenance manifest is refused", "refused", "refused")

# the real registry and A6 build: every kept image is blocked, with the provenance manifest's per-origin counts
import json  # noqa: E402
rows = [json.loads(x) for x in open(ROOT / "data/train-manifests/train-data-A6-provenance.jsonl")]
kept = [r["source"] for r in rows if r["kept"]]
count, st, bl = g.check(kept)
expect("A6: all 270 kept images blocked", (len(kept), len(bl)), (270, 270))
expect("A6: per-model counts match provenance",
       {m: count[m] for m in ("tencent/hy-image-v3.5-preview", "google/gemini-nano-banana-3", "flux3-q8-text-removal",
                              "local-flux3-q8", "black-forest-labs/flux-3-1-image", "bytedance-seed/seedream-5-5",
                              "openai-chatgpt")},
       {"tencent/hy-image-v3.5-preview": 105, "google/gemini-nano-banana-3": 95, "flux3-q8-text-removal": 40,
        "local-flux3-q8": 21, "black-forest-labs/flux-3-1-image": 5, "bytedance-seed/seedream-5-5": 4,
        "openai-chatgpt": 40})
expect("registry: every entry has terms, checked, clause, train",
       all({"terms", "checked", "clause", "train"} <= set(e) and e["train"] in ("allowed", "unclear", "blocked")
           for e in g.load_terms().values()), True)
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)

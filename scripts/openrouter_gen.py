#!/usr/bin/env python
"""Teacher-model data via the OpenRouter Images API (POST /api/v1/images), with a hard dollar cap.

  run.py --project dpvd-data --group batch02 --name openrouter-bakeoff -- \
     python scripts/openrouter_gen.py --pack data/prompts/openrouter/batch-02-bakeoff.jsonl \
        --models google/gemini-nano-banana-3 bytedance-seed/seedream-5-5 ... --budget 1.0

Key: read from $OPENROUTER_API_KEY (never printed, never written).
Budget: a ledger of real costs (response usage.cost) across ALL runs lives in data/incoming/openrouter/ledger.jsonl.
Before each request the conservative estimate EST[model][resolution] is checked against the remaining budget, so the
cap holds even if a response reports no cost (the estimate is then booked instead).
Outputs: data/incoming/openrouter/<model-slug>/<job-id>.png + .json (prompt, refs, params, cost, timing, raw usage).
Retries: only on 429/5xx/network (failed generations are not billed). 4xx (incl. content refusals) are logged, not retried.
Prints [gen] lines for run.py.
"""
import argparse
import base64
import io
import json
import os
import time
from pathlib import Path

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/incoming/openrouter"
LEDGER = OUT / "ledger.jsonl"
API = "https://openrouter.ai/api/v1/images"
# Conservative per-request estimates in USD (estimates only; real cost comes from usage.cost).
EST = {
    "google/gemini-nano-banana-3": {"1K": 0.075, "2K": 0.09},
    "bytedance-seed/seedream-5-5": {"1K": 0.05, "2K": 0.11},  # + per-input-image fee below
    "tencent/hy-image-v3.5-preview": {"1K": 0.03, "2K": 0.03},
    "black-forest-labs/flux-3-1-image": {"1K": 0.015, "2K": 0.04},
}
PER_REF = {"bytedance-seed/seedream-5-5": 0.008}


def spent() -> float:
    return sum(json.loads(l)["cost_booked"] for l in open(LEDGER)) if LEDGER.exists() else 0.0


def data_url(name: str) -> str:
    im = Image.open(ROOT / "data/refs" / f"{name}.png").convert("RGB")
    im.thumbnail((1024, 1024))  # refs are small crops anyway; cap to keep input tokens low
    b = io.BytesIO()
    im.save(b, "PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


def call(payload: dict, tries=3):
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise SystemExit("OPENROUTER_API_KEY not set")
    for t in range(1, tries + 1):
        try:
            r = requests.post(API, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                              json=payload, timeout=300)
        except requests.RequestException as e:
            err = f"network: {type(e).__name__}"
        else:
            if r.status_code == 200:
                return r.json(), None
            err = f"http {r.status_code}: {r.text[:300]}"
            if r.status_code not in (429, 500, 502, 503, 504):
                return None, err
        if t < tries:
            time.sleep(10 * t)
    return None, err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True)
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--budget", type=float, required=True, help="hard cap in USD across all OpenRouter runs (ledger)")
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    jobs = [json.loads(l) for l in open(ROOT / a.pack)]
    if a.only:
        jobs = [j for j in jobs if any(o in j["id"] for o in a.only)]
    OUT.mkdir(parents=True, exist_ok=True)
    plan = [(j, m) for j in jobs for m in a.models]  # interleave: every model gets prompt 1 before prompt 2
    print(f"[gen] load_s: 0.0  requests={len(plan)} spent_before={spent():.4f} budget={a.budget}", flush=True)
    for i, (j, m) in enumerate(plan, 1):
        slug = m.replace("/", "--")
        dst = OUT / slug / f"{j['id']}.png"
        if dst.exists():
            print(f"[gen] image {i}/{len(plan)} {j['id']} {m} skip-existing", flush=True)
            continue
        est = EST[m][j["resolution"]] + PER_REF.get(m, 0) * len(j["refs"])
        if spent() + est > a.budget:
            print(f"[gen] image {i}/{len(plan)} {j['id']} {m} SKIP-BUDGET est={est:.3f} spent={spent():.4f}", flush=True)
            continue
        payload = {"model": m, "prompt": j["prompt"], "resolution": j["resolution"], "aspect_ratio": j["aspect_ratio"],
                   "n": 1, "input_references": [{"type": "image_url", "image_url": {"url": data_url(r)}} for r in j["refs"]]}
        t = time.time()
        resp, err = call(payload)
        dt = time.time() - t
        rec = {"job": j["id"], "model": m, "time": time.strftime("%Y-%m-%dT%H:%M:%S"), "image_s": round(dt, 1)}
        if err:
            rec.update(error=err, cost_booked=0.0)
            with open(LEDGER, "a") as f:
                f.write(json.dumps(rec) + "\n")
            print(f"[gen] image {i}/{len(plan)} {j['id']} {m} ERROR {err[:160]}", flush=True)
            continue
        usage = resp.get("usage") or {}
        cost = usage.get("cost")
        item = (resp.get("data") or [{}])[0]
        if "b64_json" in item:
            raw = base64.b64decode(item["b64_json"])
        elif "url" in item:
            raw = requests.get(item["url"], timeout=120).content
        else:
            raw = None
        rec.update(cost_reported=cost, cost_booked=float(cost) if cost is not None else est, usage=usage)
        with open(LEDGER, "a") as f:
            f.write(json.dumps(rec) + "\n")
        if raw is None:
            print(f"[gen] image {i}/{len(plan)} {j['id']} {m} ERROR no image in response", flush=True)
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        im = Image.open(io.BytesIO(raw))
        im.save(dst)
        meta = {**{k: j[k] for k in ("id", "char", "kind", "refs", "resolution", "aspect_ratio", "prompt")},
                "cells": j.get("cells"), "grid": j.get("grid"), "model": m, "origin": f"openrouter-{slug}",
                "size_out": im.size, "image_s": rec["image_s"], "cost_usd": rec["cost_booked"],
                "cost_reported": cost is not None, "usage": usage, "pack": a.pack, "approved": None}
        dst.with_suffix(".json").write_text(json.dumps(meta, indent=2))
        print(f"[gen] image {i}/{len(plan)} {j['id']} {m} image_s: {dt:.1f} cost_usd: {rec['cost_booked']:.4f} "
              f"spent: {spent():.4f} size={im.size}", flush=True)
    print(f"[gen] done spent_total={spent():.4f}", flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python
"""Automatic anatomy/canon/prop check of training images with a vision LLM via OpenRouter chat completions.

  run.py --project dpvd-data --group audit --name vlm-audit -- python scripts/vlm_audit.py --budget 5.0

For every manifest row (approved or rejected) asks fixed questions (counts of characters/ears/arms/tails, eye patches,
spectacles, human-like hands, wings/clothing, duplicated props, visible props, actual view, text/bubbles, style) and
returns JSON. Flags are computed here from the answers, not by the model. Results:
  data/audit/vlm-<model-slug>.jsonl   (one row per image: answers, flags, cost)
  + `audit` field written into each teacher cell json (data/incoming/cells/**) so the review UI can filter on it.
Key: $OPENROUTER_API_KEY (never printed). Cost is booked into the same ledger as image generation (same $ cap).
Calibration: published crops (known on-model) give the false-flag rate; the 3 rejected cells should be flagged.
"""
import argparse
import base64
import hashlib
import io
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from PIL import Image

from cast import CAST

SYSTEM, SCHEMA, flags_of, _int = (CAST.checklist.SYSTEM, CAST.checklist.SCHEMA, CAST.checklist.flags_of,
                                  CAST.checklist._int)  # noqa: E305 (moved to casts/<cast>/checklist.py)

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "data/incoming/openrouter/ledger.jsonl"
API = "https://openrouter.ai/api/v1/chat/completions"
EST = 0.0015  # conservative per-call estimate for the budget check
lock = threading.Lock()



def spent() -> float:
    return sum(json.loads(l)["cost_booked"] for l in open(LEDGER)) if LEDGER.exists() else 0.0


def data_url(path: Path) -> str:
    im = Image.open(path).convert("RGB")
    im.thumbnail((1024, 1024))
    b = io.BytesIO()
    im.save(b, "PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


def ask(model: str, path: Path, caption: str, tries=3):
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise SystemExit("OPENROUTER_API_KEY not set")
    body = {"model": model, "temperature": 0, "max_tokens": 900, "usage": {"include": True},
            "reasoning": {"enabled": False},
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": [
                             {"type": "text", "text": f"Caption: {caption}\nReturn JSON with this schema:\n{SCHEMA}"},
                             {"type": "image_url", "image_url": {"url": data_url(path)}}]}]}
    err = None
    for t in range(1, tries + 1):
        try:
            r = requests.post(API, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=120)
        except requests.RequestException as e:
            err = f"network: {type(e).__name__}"
        else:
            if r.status_code == 200:
                return r.json(), None
            err = f"http {r.status_code}: {r.text[:200]}"
            if r.status_code not in (429, 500, 502, 503, 504):
                return None, err
        time.sleep(5 * t)
    return None, err


def parse(txt: str):
    txt = txt.strip()
    if txt.startswith("```"):
        txt = txt.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(txt[txt.find("{"): txt.rfind("}") + 1])


# sha256[:12] of casts/dpvd/checklist.py as moved verbatim from this file (2026-12-19); audit rows written before
# checklists were hashed count only while the checklist still has these bytes
LEGACY_CHECKLIST = "2a3f208a0da4"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="anthropic/claude-haiku-5.5")
    ap.add_argument("--budget", type=float, required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    rows = [json.loads(l) for l in open(ROOT / "data/manifest.jsonl")]
    have = {r["file"] for r in rows}
    for js in sorted((ROOT / "data/incoming/cells").glob("*/*.json")):  # rejected teacher cells = positive controls
        m = json.loads(js.read_text())
        if m.get("approved") is False and m["file"] not in have:
            rows.append(m)
    # also the fill images' char: published/fill rows carry `char`? fall back to the file path
    for r in rows:
        r.setdefault("char", next(iter(CAST.mentioned(Path(r["file"]).name.replace("-", " "))), CAST.ids[-1]))
    # results are reused only under the same cast and checklist (Codex 2026-12-19); the dpvd file keeps its old name and
    # its rows written before checklists were hashed count as this checklist (the checklist moved there verbatim)
    ck = hashlib.sha256((CAST.dir / "checklist.py").read_bytes()).hexdigest()[:12]
    default = CAST.dir == (ROOT / "casts/dpvd").resolve()
    cast_id = "casts/dpvd" if default else str(CAST.dir)
    tag = "" if default else f"-{CAST.dir.name}-{hashlib.sha256(cast_id.encode()).hexdigest()[:8]}"
    out = ROOT / "data/audit" / f"vlm-{a.model.replace('/', '--')}{tag}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    legacy_ok = default and ck == LEGACY_CHECKLIST  # rows from before hashing were made with exactly this checklist
    done = {d["file"] for d in map(json.loads, open(out)) if "flags" in d
            and ((d.get("checklist") == ck and d.get("cast") == cast_id) or ("checklist" not in d and "cast" not in d and legacy_ok))} if out.exists() else set()
    todo = [r for r in rows if r["file"] not in done][: a.limit]
    print(f"[gen] load_s: 0.0 images={len(todo)} already={len(done)} spent_before={spent():.4f}", flush=True)
    n = [0]

    def one(r):
        with lock:
            if spent() + EST > a.budget:
                print(f"[gen] SKIP-BUDGET {r['file']}", flush=True)
                return
        t = time.time()
        resp, err = ask(a.model, ROOT / r["file"], r.get("caption") or "(no caption)")
        cost = float((resp or {}).get("usage", {}).get("cost") or (0 if err else EST))
        rec = {"file": r["file"], "origin": r.get("origin"), "char": r["char"], "caption": r.get("caption"),
               "approved": r.get("approved"), "model": a.model, "image_s": round(time.time() - t, 1), "cost_usd": cost,
               "cast": cast_id, "checklist": ck}
        if err:
            rec["error"] = err
        else:
            try:
                ans = parse(resp["choices"][0]["message"]["content"])
                rec.update(answers=ans, flags=flags_of(ans, r["char"]))
            except Exception as e:  # noqa: BLE001
                rec.update(error=f"parse: {e}", raw=resp["choices"][0]["message"]["content"][:500])
        with lock:
            with open(LEDGER, "a") as f:
                f.write(json.dumps({"job": "vlm-audit", "model": a.model, "file": r["file"], "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                    "cost_booked": cost, **({"error": rec["error"]} if "error" in rec else {})}) + "\n")
            with open(out, "a") as f:
                f.write(json.dumps(rec) + "\n")
            cj = (ROOT / r["file"]).with_suffix(".json")
            if r["file"].startswith("data/incoming/cells/") and cj.exists() and "flags" in rec:
                m = json.loads(cj.read_text())
                m["audit"] = {"model": a.model, "flags": rec["flags"], "props": rec["answers"].get("props"),
                              "view": rec["answers"].get("view"), "notes": rec["answers"].get("notes")}
                cj.write_text(json.dumps(m, indent=2))
            n[0] += 1
            print(f"[gen] image {n[0]}/{len(todo)} image_s: {rec['image_s']} cost_usd: {cost:.5f} "
                  f"flags={len(rec.get('flags', []))} {'ERROR ' + rec['error'][:80] if 'error' in rec else ''}", flush=True)

    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(one, todo))
    print(f"[gen] done spent_total={spent():.4f}", flush=True)


if __name__ == "__main__":
    main()

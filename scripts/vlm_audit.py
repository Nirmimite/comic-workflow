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
import io
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "data/incoming/openrouter/ledger.jsonl"
API = "https://openrouter.ai/api/v1/chat/completions"
EST = 0.0015  # conservative per-call estimate for the budget check
lock = threading.Lock()

SYSTEM = """You audit training images for a comic LoRA. Two characters exist:
- Dev Panda: adult giant panda, round black-and-white head, TWO black ears, black eye patches around both eyes, \
small black nose, complete round-rim spectacles (two lenses + bridge), dark hoodie with white drawstrings, black paws \
(black paws are CORRECT, not a flaw).
- Vibe Dragon: adult Eastern dragon, long snout, swept-back horns, spiky dorsal mane, two long whiskers, scaled body, \
pale ribbed belly, clawed hands with four fingers and pointed claws, EXACTLY ONE tail, no wings, no clothing, no glasses.
Style target: monochrome graphite pencil + black ink on warm paper.
Look carefully and count exactly. Answer ONLY with JSON matching the schema; use null for a character not present."""

SCHEMA = """{
 "n_panda": int, "n_dragon": int, "n_other_characters": int,
 "panda": null | {"ears": int, "eye_patches": "both"|"one"|"none"|"not visible", "spectacles": "complete"|"partial"|"missing"|"not visible",
                  "spectacles_on_face": bool, "hoodie": bool, "arms_visible": int, "face_or_head_deformed": bool},
 "dragon": null | {"tails": int, "arms_visible": int, "hands_humanlike": bool, "wings": bool, "clothing": bool,
                   "horns": bool, "whiskers": bool, "face_or_head_deformed": bool},
 "merged_or_hybrid_character": bool,   // e.g. panda with a dragon snout, two dragons instead of panda+dragon
 "extra_or_missing_limbs": bool, "limb_belongs_to_wrong_character": bool,
 "duplicated_prop": bool,              // e.g. laptop with two screens, two boxes when one is held
 "every_visible_arm_ends_in_a_hand": bool, // false if an arm ends in a stump, mitten blob, or the hand is missing
 "laptop_screens_per_laptop": null | int,  // null if no laptop
 "props": [str],                       // visible objects, short nouns: laptop, mug, desk, chair, book...
 "view": "front"|"three-quarter left"|"three-quarter right"|"profile left"|"profile right"|"rear"|"rear three-quarter",
 "caption_view_matches": bool,         // does the drawn view match the view stated in the caption?
 "caption_action_matches": bool,
 "text_or_symbols": bool, "speech_bubble": bool, "colour_or_non_graphite_style": bool,
 "notes": str                          // one short sentence on the worst problem, or ""
}"""


def spent() -> float:
    return sum(json.loads(l)["cost_booked"] for l in open(LEDGER)) if LEDGER.exists() else 0.0


def data_url(path: Path) -> str:
    im = Image.open(path).convert("RGB")
    im.thumbnail((1024, 1024))
    b = io.BytesIO()
    im.save(b, "PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


def _int(v, default):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def flags_of(a: dict, char: str) -> list[str]:
    f = []
    for k in ("n_panda", "n_dragon", "n_other_characters", "laptop_screens_per_laptop"):
        if a.get(k) is not None:
            a[k] = _int(a[k], a[k])
    for sub in ("panda", "dragon"):
        for k in ("ears", "tails", "arms_visible"):
            if isinstance(a.get(sub), dict) and a[sub].get(k) is not None:
                a[sub][k] = _int(a[sub][k], None)
    want = {"panda": (1, 0), "dragon": (0, 1), "duo": (1, 1)}.get(char)
    if want and (a.get("n_panda"), a.get("n_dragon")) != want:
        f.append(f"characters panda={a.get('n_panda')} dragon={a.get('n_dragon')}")
    if a.get("n_other_characters"):
        f.append("extra character")
    p, d = a.get("panda") or {}, a.get("dragon") or {}
    if p:
        if p.get("ears") is not None and p.get("ears") not in (1, 2):
            f.append(f"panda ears={p.get('ears')}")
        if p.get("eye_patches") in ("one", "none"):
            f.append(f"panda eye patches {p.get('eye_patches')}")
        if p.get("spectacles") in ("partial", "missing") or p.get("spectacles_on_face") is False:
            f.append(f"spectacles {p.get('spectacles')}{'' if p.get('spectacles_on_face', True) else ' off face'}")
        if p.get("hoodie") is False:
            f.append("no hoodie")
        if p.get("arms_visible") == 0:
            f.append("panda no arms visible")
        if p.get("face_or_head_deformed"):
            f.append("panda head deformed")
    if d:
        if (d.get("tails") or 1) > 1:
            f.append(f"dragon tails={d.get('tails')}")
        if d.get("hands_humanlike"):
            f.append("dragon human-like hands")
        if d.get("wings"):
            f.append("dragon wings")
        if d.get("clothing"):
            f.append("dragon clothing")
        if d.get("arms_visible") == 0:
            f.append("dragon no arms visible")
        if d.get("face_or_head_deformed"):
            f.append("dragon head deformed")
    for k, label in (("merged_or_hybrid_character", "hybrid/merged character"), ("extra_or_missing_limbs", "extra/missing limbs"),
                     ("limb_belongs_to_wrong_character", "limb on wrong character"), ("duplicated_prop", "duplicated prop"),
                     ("text_or_symbols", "text/symbols"), ("speech_bubble", "speech bubble"),
                     ("colour_or_non_graphite_style", "style off")):
        if a.get(k):
            f.append(label)
    if a.get("every_visible_arm_ends_in_a_hand") is False:
        f.append("missing hand")
    if _int(a.get("laptop_screens_per_laptop"), 1) > 1:
        f.append(f"laptop with {a.get('laptop_screens_per_laptop')} screens")
    if a.get("caption_view_matches") is False:
        f.append(f"view is {a.get('view')}")
    if a.get("caption_action_matches") is False:
        f.append("action differs from caption")
    return f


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
        r.setdefault("char", "panda" if "/panda" in r["file"] or "panda" in Path(r["file"]).name else "dragon")
    out = ROOT / "data/audit" / f"vlm-{a.model.replace('/', '--')}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {json.loads(l)["file"] for l in open(out) if "flags" in json.loads(l)} if out.exists() else set()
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
               "approved": r.get("approved"), "model": a.model, "image_s": round(time.time() - t, 1), "cost_usd": cost}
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

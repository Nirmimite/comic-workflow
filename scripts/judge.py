#!/usr/bin/env python
"""Local judge: a small vision-language model on MLX (mlx-vlm) that checks generated panels without any cloud call.

Three abilities:
  checklist(img, caption, char)  -> the same JSON checklist as the cloud audit (scripts/vlm_audit.py SYSTEM/SCHEMA)
                                    + flags computed in code by vlm_audit.flags_of
  locate(img)                    -> character boxes [{label, box, head}] normalised 0-1 (balloon placement, layout checks)
  yesno(img, question)           -> True/False for one property ("Is the dragon facing right?") used by the edit loop

CLI
  judge.py calibrate --model mlx-community/Qwen3-VL-4B-Instruct-4bit [--n 40]   # bake-off vs the cloud audit labels
  judge.py locate IMG [--model M]
  judge.py ask IMG "question" [--model M]
Calibration rows -> data/judge/<model-slug>.jsonl, summary -> data/judge/<model-slug>.summary.json
"""
import argparse
import json
import os
import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cast import CAST  # noqa: E402
from vlm_audit import SCHEMA, SYSTEM, flags_of  # noqa: E402

DEFAULT = "mlx-community/Qwen3-VL-4B-Instruct-4bit"  # CLI default only (cheap ad-hoc questions)
# The model the edit loop uses. Calibrations must use this (2026-12-15: they silently used the 4B DEFAULT).
LOOP_JUDGE = "mlx-community/Qwen3-VL-8B-Instruct-4bit"
ANATOMY = CAST.anatomy_flags("judge")  # flag prefixes that count as anatomy/canon failures (casts/<cast>/cast.yaml)
LOCATE = CAST.locate_prompt()


def parse_json(txt: str):
    txt = re.sub(r"<think>.*?</think>", "", txt, flags=re.S).strip()
    if "```" in txt:
        txt = txt.split("```")[1].removeprefix("json").strip()
    i = min([k for k in (txt.find("{"), txt.find("[")) if k >= 0], default=-1)
    j = max(txt.rfind("}"), txt.rfind("]"))
    return json.loads(txt[i:j + 1])


class Judge:
    def __init__(self, model: str):  # no default: every caller names its model (2026-12-15 mismatch bug)
        from mlx_vlm import load
        from mlx_vlm.utils import load_config
        t = time.time()
        self.name = model
        self.model, self.processor = load(model)
        self.config = load_config(model)
        self.load_s = round(time.time() - t, 1)

    def ask(self, image, prompt: str, max_tokens=700, system: str | None = None, prefill: str = ""):
        import mlx.core as mx
        from mlx_vlm import generate
        from mlx_vlm.prompt_utils import apply_chat_template
        text = (system + "\n\n" + prompt) if system else prompt
        try:  # thinking models (MiniCPM-V 4.6, Qwen3 "Thinking") spend the token budget on reasoning: switch it off
            p = apply_chat_template(self.processor, self.config, text, num_images=1, enable_thinking=False)
        except TypeError:
            p = apply_chat_template(self.processor, self.config, text, num_images=1)
        p = p + prefill  # prefilled first token(s): forces a direct answer (MiniCPM-V 4.6 otherwise opens <think>)
        t = time.time()
        r = generate(self.model, self.processor, p, image=[str(image)], max_tokens=max_tokens, temperature=0.0,
                     verbose=False)
        peak = (getattr(mx, "get_peak_memory", None) or mx.metal.get_peak_memory)() / 1024 ** 3
        return prefill + r.text, {"s": round(time.time() - t, 2), "gen_tokens": getattr(r, "generation_tokens", None),
                        "peak_gb": round(peak, 2)}

    def checklist(self, image, caption: str, char: str):
        txt, st = self.ask(image, f"Caption: {caption}\nReturn JSON with this schema:\n{SCHEMA}", system=SYSTEM,
                           prefill="{")
        try:
            ans = parse_json(txt)
            if not isinstance(ans, dict):
                raise ValueError("not an object")
            return {"answers": ans, "flags": flags_of(ans, char), **st}
        except Exception as e:  # noqa: BLE001
            return {"error": f"parse: {e}", "raw": txt[:400], **st}

    def locate(self, image):
        from PIL import Image
        W, H = Image.open(image).size
        txt, st = self.ask(image, LOCATE, max_tokens=300, prefill="[")
        try:
            items = parse_json(txt)
            items = items if isinstance(items, list) else [items]
        except Exception as e:  # noqa: BLE001
            return {"error": f"parse: {e}", "raw": txt[:300], **st}
        vals = [v for it in items for k in ("bbox_2d", "head_2d") for v in (it.get(k) or [])]
        # Qwen3-VL / InternVL use a 0-1000 grid; some models answer in pixels. Pick the scale from the numbers.
        sx, sy = (1000, 1000) if vals and max(vals) <= 1000 else (W, H)
        out = []
        for it in items:
            lab = str(it.get("label", "")).lower()
            lab = CAST.label_of(lab)
            norm = lambda b: [round(b[0] / sx, 4), round(b[1] / sy, 4), round(b[2] / sx, 4), round(b[3] / sy, 4)] if b and len(b) == 4 else None  # noqa: E731
            out.append({"label": lab, "box": norm(it.get("bbox_2d")), "head": norm(it.get("head_2d"))})
        return {"chars": out, **st}

    def object_box(self, image, name: str):
        """0-1 box [x0,y0,x1,y1] of one named object (Qwen3-VL 0-1000 grid), or None."""
        txt, st = self.ask(image, f"Give the bounding box of the {name} in this picture as JSON "
                                  '{"bbox_2d": [x1, y1, x2, y2]}. If there is none, answer {"bbox_2d": null}.',
                           max_tokens=60, prefill="{")
        try:
            b = parse_json(txt).get("bbox_2d")
        except Exception:  # noqa: BLE001
            return None
        if not b or len(b) != 4:
            return None
        sc = 1000 if max(b) <= 1000 else max(b)
        b = [max(0.0, min(1.0, v / sc)) for v in b]
        return b if b[2] > b[0] and b[3] > b[1] else None

    def count(self, image, name: str, strict=False):
        """How many <name> are in the picture (int), or None if the answer is not a number. strict: the whole answer
        must be a non-negative integer (an optional final full stop), so e.g. "-1" or "1 or 2" is None."""
        import re as _re
        txt, st = self.ask(image, f"How many {name}s are in this picture? Count carefully. Answer with a number only.",
                           max_tokens=6)
        if strict:
            m = _re.fullmatch(r"\s*(\d+)\.?\s*", txt)
            return int(m.group(1)) if m else None
        m = _re.search(r"\d+", txt)
        return int(m.group()) if m else None

    def compare(self, before, after, question: str):
        """Two-image yes/no (image 1 = before, image 2 = after)."""
        from mlx_vlm import generate
        from mlx_vlm.prompt_utils import apply_chat_template
        p = apply_chat_template(self.processor, self.config, question + "\nAnswer with one word: yes or no.",
                                num_images=2)
        t = time.time()
        r = generate(self.model, self.processor, p, image=[str(before), str(after)], max_tokens=8, temperature=0.0,
                     verbose=False)
        txt = r.text.strip().lower()
        return {"answer": txt.startswith("yes"), "raw": r.text.strip()[:40], "s": round(time.time() - t, 2)}

    def yesno(self, image, question: str):
        txt, st = self.ask(image, question + "\nAnswer with one word: yes or no.", max_tokens=8)
        t = txt.strip().lower()
        return {"answer": t.startswith("yes"), "raw": txt.strip()[:40], **st}


# ---------------- calibration ----------------
class ReplayMissing(RuntimeError):
    """A replayed judge was asked something the fixture log does not record (fatal, never caught as a judge error)."""


class ReplayJudge:
    """Answers `locate` and `count` from a recorded layers_phase1 log instead of a model (notes/plan-layered-staging.md
    S2/T6), keyed by (sha256 of the image bytes, method, question). The log's image paths are hashed from the
    fixture's files, so a scratch run that recreates the same bytes gets the recorded answers. A question the log does
    not record raises ReplayMissing; a question recorded twice with different answers also raises."""

    def __init__(self, log_path):
        import hashlib
        root = Path(__file__).resolve().parent.parent
        self.ans, self._h = {}, hashlib.sha256

        def put(k, v):
            if k in self.ans and self.ans[k] != v:
                raise ReplayMissing(f"conflicting recorded answers for {k}")
            self.ans[k] = v
        for line in Path(log_path).read_text().splitlines():
            r = json.loads(line) if line.strip() else {}
            img = root / r["image"] if "image" in r else None
            if r.get("event") == "locate" and img and img.is_file() and "chars" in r:
                put((self.sha(img), "locate", None), {k: v for k, v in r.items() if k not in ("event", "image", "judge", "t")})
            elif r.get("event") == "plate_props" and img and img.is_file():
                for o, n in r["counts"].items():
                    put((self.sha(img), "count", o), n)

    def sha(self, image):
        return self._h(Path(image).read_bytes()).hexdigest()

    def _get(self, image, method, q):
        k = (self.sha(image), method, q)
        if k not in self.ans:
            raise ReplayMissing(f"no recorded {method} {q!r} for {image}")
        return self.ans[k]

    def locate(self, image):
        return self._get(image, "locate", None)

    def count(self, image, name, strict=False):
        return self._get(image, "count", name)


def make_judge(model):
    """The loop judge, or a ReplayJudge when LAYERS_JUDGE_REPLAY names a fixture log (byte checks without a model)."""
    rp = os.environ.get("LAYERS_JUDGE_REPLAY")
    return ReplayJudge(rp) if rp else Judge(model)


def coarse_view(v):
    v = (v or "").lower()
    return ("rear3q" if "rear three" in v else "rear" if "rear" in v else "profile" if "profile" in v
            else "3q" if "three" in v else "front" if "front" in v else None)


def sample(n: int, seed=7):
    rows = [json.loads(l) for l in open(ROOT / "data/audit/vlm-anthropic--claude-haiku-5.5.jsonl")]
    rows = [r for r in rows if "flags" in r]
    rng = random.Random(seed)
    pub = [r for r in rows if r.get("origin") == "published-comic"]
    bad = [r for r in rows if r.get("origin") != "published-comic" and any(f.startswith(ANATOMY) for f in r["flags"])]
    ok = [r for r in rows if r.get("origin") != "published-comic" and not r["flags"]]
    rej = [r for r in rows if r.get("approved") is False]
    pick = lambda xs, k: rng.sample(xs, min(k, len(xs)))  # noqa: E731
    return ([dict(r, _set="published") for r in pick(pub, n)] + [dict(r, _set="cloud-flagged") for r in pick(bad, n)]
            + [dict(r, _set="cloud-clean") for r in pick(ok, n)] + [dict(r, _set="human-rejected") for r in rej])


def duo_eval(n: int):
    """A5 eval two-shots with known left/right (eval/prompts.yaml bbox order) for locate()."""
    import yaml
    ev = {s["id"]: s for s in yaml.safe_load((ROOT / "eval/prompts.yaml").read_text())["scenarios"]}
    run = sorted(ROOT.glob("runs/*A5-step0001320*short3-refs"))[-1]
    out = []
    for p in sorted((run / "out").glob("e*-duo-*__s*.png")):
        sc = ev.get(p.name.split("__")[0])
        if sc and sc.get("bbox"):
            left = min(sc["bbox"], key=lambda b: b["bbox"][1])["id"]
            out.append({"file": str(p.relative_to(ROOT)), "left": left})
    return out[:n]


def calibrate(model: str, n: int):
    J = Judge(model)
    slug = model.split("/")[-1]
    outp = ROOT / f"data/judge/{slug}.jsonl"
    outp.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    with open(outp, "w") as f:
        for i, r in enumerate(sample(n), 1):
            res = J.checklist(ROOT / r["file"], r.get("caption") or "(no caption)", r["char"])
            rec = {"file": r["file"], "set": r["_set"], "char": r["char"], "cloud_flags": r["flags"],
                   "cloud_answers": r["answers"], **res}
            rows.append(rec)
            f.write(json.dumps(rec) + "\n")
            print(f"[judge] {slug} checklist {i} {r['_set']} s={res['s']} flags={len(res.get('flags', []))}"
                  f"{' ERR' if 'error' in res else ''}", flush=True)
        loc = []
        for i, d in enumerate(duo_eval(n), 1):
            res = J.locate(ROOT / d["file"])
            ch = {c["label"]: c for c in res.get("chars", []) if c.get("box")}
            ok = None
            if all(c in ch for c in CAST.ids):
                cx = {k: (v["box"][0] + v["box"][2]) / 2 for k, v in ch.items() if k in CAST.ids}
                ok = min(cx, key=cx.get) == d["left"]
            loc.append({"file": d["file"], "left": d["left"], "ok": ok, **res})
            f.write(json.dumps({"locate": True, **loc[-1]}) + "\n")
            print(f"[judge] {slug} locate {i} ok={ok} s={res['s']}", flush=True)
    summ = summarize(rows, loc)
    summ.update(model=model, load_s=J.load_s)
    (ROOT / f"data/judge/{slug}.summary.json").write_text(json.dumps(summ, indent=2))
    print(json.dumps(summ, indent=2))


def summarize(rows, loc):
    import statistics as stt
    good = [r for r in rows if "answers" in r]

    def agree(get):
        pairs = [(get(r["answers"]), get(r["cloud_answers"])) for r in good]
        pairs = [(a, b) for a, b in pairs if b is not None]
        return round(sum(a == b for a, b in pairs) / len(pairs), 3) if pairs else None

    sub = lambda a, c, k: (a.get(c) or {}).get(k) if isinstance(a.get(c), dict) else None  # noqa: E731
    anat = lambda r: any(f.startswith(ANATOMY) for f in r.get("flags", []))  # noqa: E731
    by = lambda s: [r for r in good if r["set"] == s]  # noqa: E731
    return {
        "n": len(rows), "parse_ok": round(len(good) / max(len(rows), 1), 3),
        "s_per_image_med": stt.median([r["s"] for r in rows]) if rows else None,
        "peak_gb": max([r.get("peak_gb", 0) for r in rows] + [0]),
        # bake-off only: field-by-field agreement with the Dev Panda & Vibe Dragon cloud audit schema
        "agree_with_cloud": {
            "n_panda": agree(lambda a: a.get("n_panda")), "n_dragon": agree(lambda a: a.get("n_dragon")),
            "eye_patches": agree(lambda a: sub(a, "panda", "eye_patches")),
            "spectacles": agree(lambda a: sub(a, "panda", "spectacles")),
            "dragon_wings": agree(lambda a: sub(a, "dragon", "wings")),
            "dragon_tails": agree(lambda a: sub(a, "dragon", "tails")),
            "view_coarse": agree(lambda a: coarse_view(a.get("view"))),
        },
        # published crops are on-model, so any anatomy flag there is a false alarm
        "false_alarm_rate_published": round(sum(map(anat, by("published"))) / max(len(by("published")), 1), 3),
        # cloud-flagged images: share the local judge also flags (agreement on 'something is wrong')
        "catch_rate_cloud_flagged": round(sum(map(anat, by("cloud-flagged"))) / max(len(by("cloud-flagged")), 1), 3),
        "flag_rate_cloud_clean": round(sum(map(anat, by("cloud-clean"))) / max(len(by("cloud-clean")), 1), 3),
        "human_rejected_caught": f"{sum(map(anat, by('human-rejected')))}/{len(by('human-rejected'))}",
        "locate_found_both": round(sum(l["ok"] is not None for l in loc) / max(len(loc), 1), 3),
        "locate_left_right_ok": round(sum(bool(l["ok"]) for l in loc) / max(len(loc), 1), 3),
        "locate_n": len(loc),
    }


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("calibrate")
    c.add_argument("--model", default=DEFAULT)
    c.add_argument("--n", type=int, default=40)
    lo = sp.add_parser("locate")
    lo.add_argument("image")
    lo.add_argument("--model", default=DEFAULT)
    q = sp.add_parser("ask")
    q.add_argument("image")
    q.add_argument("question")
    q.add_argument("--model", default=DEFAULT)
    a = ap.parse_args()
    if a.cmd == "calibrate":
        calibrate(a.model, a.n)
    elif a.cmd == "locate":
        print(json.dumps(Judge(a.model).locate(a.image), indent=2))
    else:
        print(json.dumps(Judge(a.model).yesno(a.image, a.question), indent=2))


if __name__ == "__main__":
    main()

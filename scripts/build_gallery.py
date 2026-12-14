#!/usr/bin/env python
"""Static, offline HTML browser for everything the eval has produced: gallery/index.html.

Sections: metrics table, metric definitions, reference images, training set (A1, with raw crop
before cleanup), eval set (held-out prompts + bboxes), side-by-side outputs per scenario for every
run, training previews per checkpoint, loss curves.
Re-run any time; it only reads runs/, data/, train/, eval/ and writes gallery/ (thumbnails cached).
  ~/.venvs/comic-workflow/bin/python scripts/build_gallery.py && open gallery/index.html
"""
import hashlib
import html
import json
import os
import re
import statistics as st
from pathlib import Path

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
G = ROOT / "gallery"
TH = G / "thumbs"
E = html.escape

# Friendly labels; order = column order in the comparison. Matched against the run-id suffix.
RUNS = [
    ("A0-flux2-4b-q8-norefs-nolora", "FLUX.2 4B · text only", "zero-shot, no tuning"),
    ("flux2-4b-q8-refs", "FLUX.2 4B · refs", "few-shot (ref images), no tuning"),
    ("flux2-9b-q6-refs", "FLUX.2 9B · refs", "few-shot; OOM-killed after 3 images, dropped"),
    ("qwen21-q4-refs", "Qwen-Image 2.1 · refs", "few-shot, no tuning"),
    ("flux3-q8-refs", "FLUX 3 · refs", "few-shot, no tuning"),
    ("flux3-q8-refs-bbox", "FLUX 3 · refs + bbox", "few-shot + layout boxes, no tuning"),
    ("A0-step0001200-flux2-4b-q8-refs", "4B + LoRA A0 · refs", "tuned on 40 crops + refs"),
    ("A0-flux2-4b-q8-norefs-lora", "4B + LoRA A0 · text only", "tuned on 40 crops, no refs"),
    ("A1-step0001540-flux2-4b-q8-refs", "4B + LoRA A1 · refs", "tuned on 70 approved + refs"),
    ("A1-step0001540-flux2-4b-q8-norefs", "4B + LoRA A1 · text only", "tuned on 70 approved, no refs"),
    ("A1-step0001320-flux2-4b-q8-refs", "4B + LoRA A1@1320 · refs", "A1 earlier checkpoint + refs"),
    ("A1-step0001320-flux2-4b-q8-norefs", "4B + LoRA A1@1320 · text only", "A1 earlier checkpoint, no refs"),
    ("A2-step0001320-flux2-4b-q8-refs", "4B + LoRA A2@1320 · refs", "A1 data + 91 teacher cells, + refs"),
    ("A2-step0001320-flux2-4b-q8-norefs", "4B + LoRA A2@1320 · text only", "A1 data + 91 teacher cells, no refs"),
    ("A1-step0001320-flux2-4b-q8-short-norefs", "A1@1320 · short prompt · text only", "caption-style prompt"),
    ("A2-step0001320-flux2-4b-q8-short-norefs", "A2@1320 · short prompt · text only", "caption-style prompt"),
    ("A1-step0001320-flux2-4b-q8-short-refs", "A1@1320 · short prompt · refs", "caption-style prompt + refs"),
    ("A2-step0001320-flux2-4b-q8-short-refs", "A2@1320 · short prompt · refs", "caption-style prompt + refs"),
    ("A2-step0001320-flux2-4b-q8-short2-norefs", "A2@1320 · short2 · text only", "short prompt + no bubbles/logos"),
    ("A3-step0001320-flux2-4b-q8-short2-norefs", "A3@1320 · short2 · text only", "365 imgs, short prompt + no bubbles/logos"),
    ("A2-step0001320-flux2-4b-q8-short2-refs", "A2@1320 · short2 · refs", "short prompt + no bubbles/logos + refs"),
    ("A3-step0001320-flux2-4b-q8-short2-refs", "A3@1320 · short2 · refs", "365 imgs, short prompt + no bubbles/logos + refs"),
    ("A4-step0001320-flux2-4b-q8-short2-norefs", "A4@1320 · short2 · text only", "cleaned captions + published 3x"),
    ("A4-step0001320-flux2-4b-q8-short2-refs", "A4@1320 · short2 · refs", "cleaned captions + published 3x + refs"),
    ("A5-step0001320-flux2-4b-q8-short3-norefs", "A5@1320 · short3 · text only", "anatomy-flagged dropped, views recaptioned, class nouns"),
    ("A5-step0001320-flux2-4b-q8-short3-refs", "A5@1320 · short3 · refs", "anatomy-flagged dropped, views recaptioned, class nouns + refs"),
    ("flux3-q8-refs-bbox-duo10-3seeds", "FLUX 3 · refs + bbox (two-shots, 3 seeds)", "few-shot + layout boxes"),
    ("flux3-q8-refs-nobbox-duo-v2", "FLUX 3 · refs, no bbox (e11–e16)", "few-shot, control"),
]


def rel(p: Path) -> str:
    return os.path.relpath(p, G)


def thumb(p: Path, size=320) -> str:
    key = hashlib.sha1(f"{p}:{p.stat().st_mtime}:{size}".encode()).hexdigest()[:16]
    t = TH / f"{key}.jpg"
    if not t.exists():
        im = Image.open(p).convert("RGB")
        im.thumbnail((size, size))
        im.save(t, quality=82)
    return rel(t)


def img(p: Path, cap="", cls="") -> str:
    return (f'<figure class="{cls}"><a href="{E(rel(p))}" class="lb"><img loading="lazy" src="{thumb(p)}" '
            f'alt="{E(p.stem)}"></a>{f"<figcaption>{cap}</figcaption>" if cap else ""}</figure>')


def find_runs():
    out = []
    for suffix, label, kind in RUNS:
        cands = sorted(d for d in (ROOT / "runs").glob(f"2026*-{suffix}")
                       if d.name[16:] == suffix and (d / "out").is_dir())  # exact: '<YYYYMMDD-HHMMSS>-<suffix>'
        if cands:
            out.append((cands[-1], label, kind))
    return out


def scores(run: Path) -> dict:
    f = run / "scores.jsonl"
    return {r["image"]: r for r in map(json.loads, open(f))} if f.exists() else {}


def med(v):
    v = [x for x in v if x is not None]
    return round(st.median(v), 3) if v else None


def subset_summary(rows, ids):
    sub = [r for r in rows if r["scenario"][:3] in ids]
    s = [r for r in sub if r["char"] != "duo"]
    d = [r for r in sub if r["char"] == "duo"]
    return {"n": len(sub), "single": med(r["id_margin"] for r in s),
            "pos": f"{sum(r['id_margin'] > 0 for r in s)}/{len(s)}" if s else "–",
            "duo": f"{sum(r['placement_ok'] for r in d)}/{len(d)}" if d else "–",
            "pm": med(r.get("panda_id_margin") for r in d), "dm": med(r.get("dragon_id_margin") for r in d),
            "clip": med(r.get("clip_score") for r in sub), "tone": med(r["tone_dist"] for r in sub), "chroma": med(r["chroma"] for r in sub),
            "s": med(r["image_s"] for r in sub)}


def fmt(v):
    return "–" if v is None else (f"{v:.3f}" if isinstance(v, float) else E(str(v)))


def metrics_section(runs):
    e10 = {f"e{i:02d}" for i in range(1, 11)}
    e16 = {f"e{i:02d}" for i in range(11, 17)}
    head = ("<tr><th>run</th><th>setup</th><th>n</th><th>single id margin ↑</th><th>single correct</th>"
            "<th>two-shot placement ↑</th><th>panda margin ↑</th><th>dragon margin ↑</th><th>CLIPScore ↑</th><th>tone dist ↓</th>"
            "<th>chroma Δ</th><th>s / image ↓</th></tr>")
    blocks = []
    for title, ids, note in [
        ("Original eval set e01–e10 (every run has these; the fair comparison)", e10, ""),
        ("Harder two-shots e11–e16 (added 2026-12-13; only newer runs)", e16, ""),
    ]:
        trs = []
        for run, label, kind in runs:
            rows = list(scores(run).values())
            if not any(r["scenario"][:3] in ids for r in rows):
                continue
            s = subset_summary(rows, ids)
            trs.append(f"<tr><td><b>{E(label)}</b><br><code>{E(run.name)}</code></td><td>{E(kind)}</td>"
                       + "".join(f"<td>{fmt(s[k])}</td>" for k in
                                 ("n", "single", "pos", "duo", "pm", "dm", "clip", "tone", "chroma", "s")) + "</tr>")
        blocks.append(f"<h3>{E(title)}</h3><div class=scroll><table class=metrics>{head}{''.join(trs)}</table></div>")
    return "".join(blocks)


METRIC_DOC = """
<details open><summary><b>What these numbers are (and why there is no F1)</b></summary>
<p>F1, precision and recall need a true label per item; an image generator has no single correct output,
so the literature uses similarity- and distribution-based scores instead. What we compute, and what it maps to:</p>
<ul>
<li><b>Identity margin</b> (DINOv2-small, the "DINO score" from DreamBooth): cosine similarity of the image to
the own character's reference crops minus similarity to the other character's. &gt;0 = looks more like the right
character. "single correct" = share of single-character images with margin &gt;0 (an accuracy).</li>
<li><b>Two-shot placement</b>: each character's intended box is cropped and scored separately; OK only if both
boxes have a positive margin. This is the closest thing to a classification accuracy: it catches left/right swaps
and hybrid characters.</li>
<li><b>Tone distance</b>: L1 distance between lightness histograms of the image and the reference art (style
proxy, lower = closer to graphite-on-ivory). <b>Chroma Δ</b>: colourfulness vs the references (≈0 is on-style).</li>
<li><b>s / image</b>: wall time on the M5 Pro (some runs were measured under swap; treat as rough).</li>
<li><b>CLIPScore</b> (Hessel et al. 2021, CLIP ViT-L/14, 100·cos): agreement between the image and the
<i>scenario</i> text (the shared canon/style text is left out: it is identical for every image and overflows CLIP's
77-token window). Prompt adherence: did it draw the teapot, the pose, the layout words. Typical range here 20–35;
a wrong-scene control scores ~15–19.</li></ul>
<p><b>Not used yet, and why:</b> FID / KID compare an image <i>distribution</i> with a real one. The limit is the real
side: there are only ~40 on-model crops of the published art, so even with many generated images the estimate is
dominated by the small real set. The headline metric in the plan stays the
<b>human acceptance rate</b> (eval/ratings.jsonl), because automatic scores cannot see a third ear or a robe.</p>
</details>"""


def train_section():
    rows = [json.loads(l) for l in open(ROOT / "data/manifest.jsonl")]
    cards = []
    for r in sorted(rows, key=lambda r: (not r.get("approved"), r["origin"], r["file"])):
        p = ROOT / r["file"]
        if not p.exists():
            continue
        raw = ROOT / "data/crops" / p.parent.name / p.name
        badge = ("<span class='ok'>approved</span>" if r.get("approved") else "<span class='bad'>rejected</span>")
        extra = ""
        if r.get("reject_reason") or r.get("note"):
            extra = f"<div class=small>{E(r.get('reject_reason') or r.get('note'))}</div>"
        before = img(raw, "before cleanup", "mini") if raw.exists() and r["origin"] == "published-comic" else ""
        req = (f"<details><summary>requested prompt</summary><div class=small>{E(r['requested_prompt'])}</div></details>"
               if r.get("requested_prompt") else "")
        cards.append(f"<div class='card {'rej' if not r.get('approved') else ''}' data-origin='{E(r['origin'])}'>"
                     f"<div class=pair>{img(p)}{before}</div><div>{badge} <span class=tag>{E(r['origin'])}</span></div>"
                     f"<div class=cap>{E(r.get('caption', ''))}</div>{extra}{req}</div>")
    n_ok = sum(bool(r.get("approved")) for r in rows)
    return (f"<p>{n_ok} approved images trained Run A1 ({sum(r['origin'] == 'published-comic' and bool(r.get('approved')) for r in rows)} "
            f"cleaned crops from the published comics + {sum(r['origin'] != 'published-comic' and bool(r.get('approved')) for r in rows)} "
            f"FLUX 3 fill images), {len(rows) - n_ok} rejected. Run A0 used only the 40 crops. Caption = the exact text "
            f"the LoRA saw. Filter: <button data-f=all>all</button> <button data-f=published-comic>crops</button> "
            f"<button data-f=local-flux3-q8>fill</button></p><div class=grid id=trainset>{''.join(cards)}</div>")


def bbox_svg(bbs):
    rects = "".join(
        f"<rect x='{b['bbox'][1] / 10}' y='{b['bbox'][0] / 10}' width='{(b['bbox'][3] - b['bbox'][1]) / 10}' "
        f"height='{(b['bbox'][2] - b['bbox'][0]) / 10}' class='bb-{b['id']}'/><text x='{b['bbox'][1] / 10 + 2}' "
        f"y='{b['bbox'][0] / 10 + 10}'>{b['id']}</text>" for b in bbs)
    return f"<svg viewBox='0 0 100 100' class=bbox>{rects}</svg>"


def eval_section(ev):
    cards = []
    for s in ev["scenarios"]:
        cards.append(f"<div class=card><b>{E(s['id'])}</b> <span class=tag>{E(s['char'])}</span>"
                     f"<div class=cap>{E(s['text'])}</div>{bbox_svg(s['bbox']) if s.get('bbox') else ''}</div>")
    return (f"<p>{len(ev['scenarios'])} held-out scenarios × seeds {ev['seeds']} at {ev['size']}². No view/pose/expression "
            f"combination here is in the training data, so this is the test set; there is no separate validation split "
            f"(the fixed-seed training previews below play that role). Each prompt is the scenario text + the canon "
            f"description + style + forbid list from <code>data/coverage.yaml</code>; boxes are only sent to FLUX 3 "
            f"(&lt;top,left,bottom,right&gt; on 0–1000; panda = blue, dragon = orange).</p>"
            f"<div class='grid wide'>{''.join(cards)}</div>")


def compare_section(ev, runs):
    sc = {r: scores(r) for r, _, _ in runs}
    toggles = "".join(f"<label><input type=checkbox checked data-col={i}> {E(l)}</label>"
                      for i, (_, l, _) in enumerate(runs))
    head = "<tr><th>scenario</th>" + "".join(
        f"<th data-col={i}>{E(l)}<div class=small>{E(k)}</div></th>" for i, (_, l, k) in enumerate(runs)) + "</tr>"
    trs = []
    for s in ev["scenarios"]:
        tds = []
        for i, (run, _, _) in enumerate(runs):
            figs = []
            for p in sorted((run / "out").glob(f"{s['id']}__s*.png")):
                r = sc[run].get(p.name, {})
                if "placement_ok" in r:
                    b = (f"<span class={'ok' if r['placement_ok'] else 'bad'}>{'placed' if r['placement_ok'] else 'swap/hybrid'}"
                         f"</span> P {r.get('panda_id_margin', 0):+.2f} D {r.get('dragon_id_margin', 0):+.2f}")
                elif "id_margin" in r:
                    b = f"<span class={'ok' if r['id_margin'] > 0 else 'bad'}>id {r['id_margin']:+.2f}</span>"
                else:
                    b = "<span class=tag>not scored</span>"
                if r.get("clip_score") is not None:
                    b += f" · clip {r['clip_score']:.0f}"
                seed = p.stem.split("__s")[-1]
                figs.append(img(p, f"s{seed} · {b}", "cell"))
            tds.append(f"<td data-col={i}>{''.join(figs) or '<span class=small>–</span>'}</td>")
        trs.append(f"<tr><th class=rowh>{E(s['id'])}<div class=small>{E(s['text'][:140])}</div>"
                   f"{bbox_svg(s['bbox']) if s.get('bbox') else ''}</th>{''.join(tds)}</tr>")
    return (f"<p>Same prompt and seed across columns. Click any image for full size. Columns:</p>"
            f"<div class=toggles>{toggles}</div><div class=scroll><table class=cmp>{head}{''.join(trs)}</table></div>")


def refs_section():
    cov = yaml.safe_load((ROOT / "data/coverage.yaml").read_text())
    out = []
    for c in ("panda", "dragon"):
        out.append(f"<h3>{c}</h3><div class=grid>" + "".join(
            img(ROOT / "data/refs" / f"{n}.png", E(n)) for n in cov["refs"][c]) + "</div>")
    return ("<p>The images attached to every 'refs' (few-shot) prompt: the first 2 per character for eval runs. "
            "The DINO identity score also compares against these.</p>" + "".join(out))


def loss_svg(run: Path):
    f = run / "loss.jsonl"
    if not f.exists():
        return ""
    pts = [json.loads(l) for l in open(f)]
    L = [p["loss"] for p in pts]
    k = 25
    sm = [st.mean(L[max(0, i - k):i + 1]) for i in range(len(L))]
    n, lo, hi = max(p["step"] for p in pts), 0.3, 1.1
    def xy(s, v): return f"{s / n * 600:.1f},{(1 - (min(max(v, lo), hi) - lo) / (hi - lo)) * 200:.1f}"
    raw = " ".join(xy(p["step"], p["loss"]) for p in pts)
    smooth = " ".join(xy(p["step"], v) for p, v in zip(pts, sm))
    grid = "".join(f"<line x1=0 x2=600 y1={(1 - (g - lo) / (hi - lo)) * 200} y2={(1 - (g - lo) / (hi - lo)) * 200} class=gl />"
                   f"<text x=602 y={(1 - (g - lo) / (hi - lo)) * 200 + 4}>{g}</text>" for g in (0.4, 0.6, 0.8, 1.0))
    return (f"<svg viewBox='0 0 640 215' class=loss>{grid}<polyline points='{raw}' class=raw />"
            f"<polyline points='{smooth}' class=sm /><text x=0 y=213>step 0</text><text x=560 y=213>step {n}</text></svg>"
            f"<div class=small>final smoothed loss {sm[-1]:.3f} (raw light, 25-step mean dark). Loss alone does not pick the "
            f"checkpoint; the previews do.</div>")


def training_section():
    out = []
    for tag, data in (("A0", "data-A0"), ("A1", "data-A1")):
        runs = sorted((ROOT / "runs").glob(f"2026*-train-{tag}-*"))
        prev = ROOT / f"train/out-{tag}/preview"
        if not runs or not prev.exists():
            continue
        steps = sorted({p.name[:7] for p in prev.glob("*.png")})
        nprompt = max(int(re.search(r"preview_(\d+)\.png", p.name).group(1)) for p in prev.glob("*.png"))
        prompts = [(ROOT / f"train/{data}/preview_{j}.txt").read_text().strip()
                   if (ROOT / f"train/{data}/preview_{j}.txt").exists() else "" for j in range(1, nprompt + 1)]
        head = "<tr><th>step</th>" + "".join(f"<th class=small>{E(p)}</th>" for p in prompts) + "</tr>"
        trs = "".join(f"<tr><th>{int(s)}</th>" + "".join(
            f"<td>{img(prev / f'{s}_preview_image_preview_{j}.png', cls='cell')}</td>"
            for j in range(1, nprompt + 1) if (prev / f"{s}_preview_image_preview_{j}.png").exists()) + "</tr>"
                      for s in steps)
        cfg = json.loads((runs[-1] / "summary.json").read_text()) if (runs[-1] / "summary.json").exists() else {}
        out.append(f"<h3>Run {tag} <code>{E(runs[-1].name)}</code></h3>"
                   f"<div class=small>wall {cfg.get('wall_s', '?')} s · peaks {E(json.dumps(cfg.get('peaks', {})))}</div>"
                   f"{loss_svg(runs[-1])}<div class=scroll><table class=cmp>{head}{trs}</table></div>")
    return ("<p>Base FLUX.2 klein 4B, 512², rank 16, fixed seed, 20 steps; previews rendered by mflux during training. "
            "Eval columns above use the distilled 4B (4 steps) with the same LoRA.</p>" + "".join(out))


CSS = """
:root{--bg:#faf8f3;--fg:#222;--mut:#666;--line:#ddd;--card:#fff;--ok:#1b7f3b;--bad:#b3261e}
@media (prefers-color-scheme:dark){:root{--bg:#161616;--fg:#e8e6e1;--mut:#9a978f;--line:#333;--card:#1f1f1f;--ok:#5cc27a;--bad:#ff8a80}}
body{font:14px/1.45 -apple-system,system-ui,sans-serif;background:var(--bg);color:var(--fg);margin:0}
header{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);padding:10px 20px;z-index:5}
nav a{margin-right:14px;color:inherit}main{padding:0 20px 60px}h2{margin-top:38px;border-bottom:1px solid var(--line)}
code{font-size:12px}.small{font-size:12px;color:var(--mut)}.tag{font-size:11px;border:1px solid var(--line);border-radius:4px;padding:0 4px}
.ok{color:var(--ok);font-weight:600}.bad{color:var(--bad);font-weight:600}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px}.grid.wide{grid-template-columns:repeat(auto-fill,minmax(300px,1fr))}
.card{background:var(--card);border:1px solid var(--line);border-radius:6px;padding:8px}.card.rej{opacity:.75;border-color:var(--bad)}
.cap{font-size:12px;margin:4px 0}.pair{display:flex;gap:6px;align-items:flex-start}.pair figure:first-child{flex:2}.pair .mini{flex:1}
figure{margin:0}img{width:100%;height:auto;display:block;border-radius:3px}figcaption{font-size:11px;color:var(--mut)}
.scroll{overflow-x:auto}table{border-collapse:collapse}td,th{border:1px solid var(--line);padding:4px;vertical-align:top;text-align:left}
table.metrics td{white-space:nowrap}table.cmp td{min-width:170px}table.cmp td figure{width:190px}table.cmp td figure{margin-bottom:6px}
th.rowh{min-width:200px;max-width:220px;font-weight:600;position:sticky;left:0;background:var(--bg);z-index:1}
.toggles label{margin-right:12px;white-space:nowrap;font-size:12px}
svg.bbox{width:90px;height:90px;border:1px solid var(--line);margin-top:4px;background:var(--card)}
svg.bbox rect{fill-opacity:.25;stroke-width:.8}.bb-panda{fill:#2a6fdb;stroke:#2a6fdb}.bb-dragon{fill:#e07b16;stroke:#e07b16}svg.bbox text{font-size:7px;fill:var(--fg)}
svg.loss{width:640px;max-width:100%;background:var(--card);border:1px solid var(--line)}svg.loss .raw{fill:none;stroke:#9bb7e6;stroke-width:.6}
svg.loss .sm{fill:none;stroke:#1f4fa3;stroke-width:1.6}svg.loss .gl{stroke:var(--line)}svg.loss text{font-size:9px;fill:var(--mut)}
#lb{position:fixed;inset:0;background:rgba(0,0,0,.88);display:none;align-items:center;justify-content:center;z-index:9;cursor:zoom-out}
#lb img{max-width:95vw;max-height:92vh;width:auto}#lb div{position:fixed;bottom:8px;color:#ddd;font-size:12px}
button{font:inherit;font-size:12px}
"""

JS = """
const lb=document.getElementById('lb'),li=lb.querySelector('img'),lc=lb.querySelector('div');
document.addEventListener('click',e=>{const a=e.target.closest('a.lb');if(a){e.preventDefault();li.src=a.href;
lc.textContent=decodeURIComponent(a.getAttribute('href'));lb.style.display='flex'}});
lb.onclick=()=>{lb.style.display='none';li.src=''};document.onkeydown=e=>{if(e.key==='Escape')lb.click()};
document.querySelectorAll('.toggles input').forEach(c=>c.onchange=()=>document.querySelectorAll(`[data-col="${c.dataset.col}"]`)
.forEach(x=>{if(x!==c)x.style.display=c.checked?'':'none'}));
document.querySelectorAll('button[data-f]').forEach(b=>b.onclick=()=>document.querySelectorAll('#trainset .card')
.forEach(c=>c.style.display=(b.dataset.f==='all'||c.dataset.origin===b.dataset.f)?'':'none'));
"""


def main():
    TH.mkdir(parents=True, exist_ok=True)
    ev = yaml.safe_load((ROOT / "eval/prompts.yaml").read_text())
    runs = find_runs()
    from datetime import datetime
    secs = [("metrics", "Metrics", METRIC_DOC + metrics_section(runs)),
            ("compare", "Outputs side by side", compare_section(ev, runs)),
            ("eval", "Eval (test) set", eval_section(ev)),
            ("train", "Training set", train_section()),
            ("refs", "Reference images (few-shot)", refs_section()),
            ("training", "Training runs: loss + previews", training_section())]
    nav = "".join(f"<a href='#{i}'>{E(t)}</a>" for i, t, _ in secs)
    body = "".join(f"<section id={i}><h2>{E(t)}</h2>{h}</section>" for i, t, h in secs)
    page = (f"<!doctype html><html><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>Dev Panda & Vibe Dragon · local model eval</title><style>{CSS}</style></head><body>"
            f"<header><b>Dev Panda &amp; Vibe Dragon · local image model eval</b> <span class=small>built "
            f"{datetime.now():%Y-%m-%d %H:%M} · {len(runs)} eval runs</span><br><nav>{nav}</nav></header>"
            f"<main>{body}</main><div id=lb><img alt=''><div></div></div><script>{JS}</script></body></html>")
    (G / "index.html").write_text(page)
    print(G / "index.html", f"{len(list(TH.glob('*.jpg')))} thumbs")


if __name__ == "__main__":
    main()

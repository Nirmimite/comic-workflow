#!/usr/bin/env python
"""Blind human labelling of the 7-seed sweep (the paper's only human evaluation). Binds 127.0.0.1 only.

  blind_label_server.py --build      # sample + copy images under blind ids into runs/paper-blind/ (key kept apart)
  blind_label_server.py              # serve http://127.0.0.1:8767/

Design: 8 (scenario, seed) cells (2 Panda singles, 2 Dragon singles, 4 two-shots; fixed RNG seed) x the 8 sweep arms =
64 images, shuffled, shown under blind ids with no run, model or prompt-recipe information. The same cells in every
arm make the ratings paired across arms. The labeller sees the scenario text (identical for all arms) and the
character reference crops.

Labels: one row per change, appended to notes/figures/paper-blind-anuj.jsonl with labeller "anuj" (the last row per
blind id wins). The key (runs/paper-blind/blind-key.json) is only read by scripts/blind_label_score.py afterwards.

Review mode (2026-12-24, Anuj's choice: "i suggest you label, i review and audit and finalize"): Claude's blind
claude-visual labels (notes/figures/paper-blind-claude.jsonl) are shown pre-filled, marked as Claude's, wherever Anuj
has no label yet. Nothing is saved for Anuj until he acts (A accepts as shown, or any change). Each saved row records
reviewed_from = "claude-visual" and agrees_with_claude (overall and checks identical). Still blind to the arm.
"""
import argparse
import datetime as dt
import glob
import json
import random
import re
import shutil
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from cast import CAST  # noqa: E402

OUT = ROOT / "runs/paper-blind"
KEY = OUT / "blind-key.json"
ITEMS = OUT / "items.json"  # what the page shows: blind id, file, scenario text, character kind; no arm
LABELS = ROOT / "notes/figures/paper-blind-anuj.jsonl"
CLAUDE = ROOT / "notes/figures/paper-blind-claude.jsonl"
ARM_RE = re.compile(r"-paper-(.+)-s7$")
RNG_SEED = 20261223
CHECKS = {
    "panda": ["spectacles complete and on", "hoodie", "Panda looks like Panda"],
    "dragon": ["horns and whiskers", "no clothing", "no wings", "adult proportions", "Dragon looks like Dragon"],
    "all": ["graphite and ink on warm paper", "matches the scenario", "no text or logos", "no anatomy errors"],
    "duo": ["characters on the requested sides"],
}


def build():
    if OUT.exists():
        raise SystemExit(f"{OUT} exists; refusing to resample (the key would change). Move it away first.")
    runs = {ARM_RE.search(Path(d).name)[1]: Path(d) for d in sorted(glob.glob(str(ROOT / "runs/*-paper-*-s7")))}
    if len(runs) != 8:
        raise SystemExit(f"expected 8 sweep runs, found {sorted(runs)}")
    ev = yaml.safe_load(CAST.eval_prompts.read_text())
    scen = {s["id"]: s for s in ev["scenarios"]}
    seeds = [1, 2, 3, 4, 5, 7, 42]
    rng = random.Random(RNG_SEED)
    by_char = {c: [s for s in scen if scen[s]["char"] == c] for c in ("panda", "dragon", "duo")}
    pick = []
    for c, n in (("panda", 2), ("dragon", 2), ("duo", 4)):
        for sid in rng.sample(by_char[c], n):
            pick.append((sid, rng.choice(seeds)))
    items, key = [], {}
    pool = [(sid, seed, arm) for sid, seed in pick for arm in sorted(runs)]
    rng.shuffle(pool)
    OUT.mkdir(parents=True)
    (OUT / "img").mkdir()
    for i, (sid, seed, arm) in enumerate(pool, 1):
        bid = f"b{i:02d}"
        src = runs[arm] / "out" / f"{sid}__s{seed}.png"
        if not src.is_file():
            raise SystemExit(f"missing {src}")
        shutil.copyfile(src, OUT / "img" / f"{bid}.png")
        key[bid] = {"arm": arm, "run": runs[arm].name, "scenario": sid, "seed": seed}
        items.append({"id": bid, "file": f"img/{bid}.png", "char": scen[sid]["char"], "text": scen[sid]["text"]})
    KEY.write_text(json.dumps({"rng_seed": RNG_SEED, "cells": pick, "key": key}, indent=2))
    ITEMS.write_text(json.dumps(items, indent=2))
    print(f"built {len(items)} items from {len(pick)} cells x {len(runs)} arms -> {OUT}")


PAGE = """<!doctype html><meta charset=utf-8><title>Blind labels</title>
<style>
:root{--bg:#faf8f3;--fg:#222;--mut:#777;--ok:#2e7d32;--bad:#c62828;--mid:#b26a00}
body{font:15px/1.4 system-ui,sans-serif;background:var(--bg);color:var(--fg);margin:0;display:flex;height:100vh}
#main{flex:1;display:flex;flex-direction:column;align-items:center;padding:12px;overflow:auto}
#main img{max-height:68vh;max-width:100%;border:1px solid #ccc;background:#fff}
#side{width:330px;padding:12px;border-left:1px solid #ddd;overflow:auto}
#refs img{width:48%;margin:1%;border:1px solid #ddd}
button{font:inherit;padding:6px 10px;margin:2px;border:1px solid #bbb;background:#fff;border-radius:6px;cursor:pointer}
button.on{outline:3px solid #333}
.u.on{background:#e8f5e9}.f.on{background:#fff3e0}.x.on{background:#ffebee}
label{display:block;margin:3px 0}.mut{color:var(--mut);font-size:13px}#txt{max-width:900px;margin:8px 0}
</style>
<div id=main><div id=hdr class=mut></div><div id=src style="margin:4px 0;font-weight:600"></div><div id=txt></div><img id=im><div class=mut>Keys: A accept Claude's label · U usable · F needs a fix · X reject · J/→ next · K/← previous</div></div>
<div id=side>
<b>Overall</b><div><button class=u data-v=usable>U usable as is</button><button class=f data-v=fix>F needs a fix</button><button class=x data-v=reject>X reject</button></div>
<b>Checks</b> <span class=mut>(tick what is right)</span><div id=checks></div>
<b>Note</b><textarea id=note rows=2 style="width:100%"></textarea>
<p class=mut>Saved on every change. Reference crops (canon):</p><div id=refs></div>
</div>
<script>
let items=[],labels={},sugg={},i=0;
const CHECKS=__CHECKS__;
async function load(){items=await (await fetch('/api/items')).json();labels=await (await fetch('/api/labels')).json();sugg=await (await fetch('/api/claude')).json();
 document.getElementById('refs').innerHTML=(await (await fetch('/api/refs')).json()).map(r=>`<img src="/ref/${r}" title="${r}">`).join('');
 i=items.findIndex(t=>!labels[t.id]||!labels[t.id].overall);if(i<0)i=0;show()}
function checksFor(t){return (t.char=='duo'?[...CHECKS.panda,...CHECKS.dragon,...CHECKS.duo]:CHECKS[t.char]).concat(CHECKS.all)}
function cur(t){return labels[t.id]&&labels[t.id].overall?labels[t.id]:(sugg[t.id]||{})}
function show(){const t=items[i],mine=labels[t.id]&&labels[t.id].overall,l=cur(t);
 const s=document.getElementById('src');
 if(mine){s.textContent='Your label'+(labels[t.id].agrees_with_claude===false?' (changed from Claude’s)':'');s.style.color='#2e7d32'}
 else if(sugg[t.id]){s.textContent='Claude’s label (AI, not yet reviewed): press A to accept, or change it';s.style.color='#b26a00'}
 else{s.textContent='';}
 document.getElementById('hdr').textContent=`${t.id} · ${i+1}/${items.length} · reviewed by you ${Object.values(labels).filter(x=>x.overall).length}/${items.length}`;
 document.getElementById('txt').textContent='Scenario: '+t.text;
 document.getElementById('im').src='/'+t.file;
 document.querySelectorAll('button[data-v]').forEach(b=>b.classList.toggle('on',l.overall==b.dataset.v));
 document.getElementById('checks').innerHTML=checksFor(t).map(c=>`<label><input type=checkbox data-c="${c}" ${(l.checks||{})[c]?'checked':''}> ${c}</label>`).join('');
 document.querySelectorAll('#checks input').forEach(x=>x.onchange=save);
 document.getElementById('note').value=l.note||''}
async function save(overall){const t=items[i],l=Object.assign({},cur(t));
 if(typeof overall=='string')l.overall=overall;
 l.checks={};document.querySelectorAll('#checks input').forEach(x=>l.checks[x.dataset.c]=x.checked);
 l.note=document.getElementById('note').value;labels[t.id]=l;
 const r=await (await fetch('/api/label',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({id:t.id,overall:l.overall,checks:l.checks,note:l.note})})).json();
 l.agrees_with_claude=r.agrees_with_claude;labels[t.id]=l;show()}
document.querySelectorAll('button[data-v]').forEach(b=>b.onclick=()=>save(b.dataset.v));
document.getElementById('note').onchange=()=>save();
document.onkeydown=e=>{if(e.target.tagName=='TEXTAREA')return;const k=e.key.toLowerCase();
 if(k=='a'&&cur(items[i]).overall)save();else if(k=='u')save('usable');else if(k=='f')save('fix');else if(k=='x')save('reject');
 else if(k=='j'||k=='arrowright'){i=Math.min(items.length-1,i+1);show()}else if(k=='k'||k=='arrowleft'){i=Math.max(0,i-1);show()}};
load();
</script>"""


def latest_labels(path=None):
    path = path or LABELS  # resolved at call time (a default bound at definition time ignored overrides in tests)
    out = {}
    if path.is_file():
        for line in path.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                out[r["id"]] = {k: r.get(k) for k in ("overall", "checks", "note", "agrees_with_claude")}
    return out


class H(BaseHTTPRequestHandler):
    def _send(self, body, ctype="application/json", code=200):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        if path == "/":
            return self._send(PAGE.replace("__CHECKS__", json.dumps(CHECKS)), "text/html; charset=utf-8")
        if path == "/api/items":
            return self._send(ITEMS.read_text())
        if path == "/api/labels":
            return self._send(json.dumps(latest_labels()))
        if path == "/api/claude":
            return self._send(json.dumps(latest_labels(CLAUDE)))
        if path == "/api/refs":
            return self._send(json.dumps([f"{x}.png" for c in CAST.ids for x in CAST.refs[c][:2]]))
        if path.startswith("/img/") and re.fullmatch(r"/img/b\d\d\.png", path):
            return self._send((OUT / path.lstrip("/")).read_bytes(), "image/png")
        if path.startswith("/ref/") and re.fullmatch(r"/ref/[\w.-]+\.png", path):
            f = CAST.refs_dir / path.split("/")[-1]
            if f.is_file():
                return self._send(f.read_bytes(), "image/png")
        self._send("not found", "text/plain", 404)

    def do_POST(self):
        if urlparse(self.path).path != "/api/label":
            return self._send("not found", "text/plain", 404)
        r = json.loads(self.rfile.read(int(self.headers["content-length"])))
        ids = {t["id"] for t in json.loads(ITEMS.read_text())}
        if r.get("id") not in ids or r.get("overall") not in (None, "usable", "fix", "reject"):
            return self._send('{"error":"bad label"}', code=400)
        row = {"id": r["id"], "overall": r.get("overall"), "checks": r.get("checks") or {}, "note": (r.get("note") or "")[:500],
               "labeller": "anuj", "blind": True, "at": dt.datetime.now().isoformat(timespec="seconds")}
        c = latest_labels(CLAUDE).get(r["id"])
        if c:
            row["reviewed_from"] = "claude-visual"
            row["agrees_with_claude"] = c["overall"] == row["overall"] and (c["checks"] or {}) == row["checks"]
        with open(LABELS, "a") as f:
            f.write(json.dumps(row) + "\n")
        self._send(json.dumps({"ok": True, "agrees_with_claude": row.get("agrees_with_claude")}))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--port", type=int, default=8767)
    a = ap.parse_args()
    if a.build:
        return build()
    if not ITEMS.is_file():
        raise SystemExit("run with --build first")
    print(f"http://127.0.0.1:{a.port}/")
    ThreadingHTTPServer(("127.0.0.1", a.port), H).serve_forever()


if __name__ == "__main__":
    main()

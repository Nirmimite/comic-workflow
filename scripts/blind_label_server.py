#!/usr/bin/env python
"""Blind human labelling of the 7-seed sweep (the paper's only human evaluation). Binds 127.0.0.1 only.

  blind_label_server.py --build      # sample + copy images under blind ids into runs/paper-blind/ (key kept apart)
  blind_label_server.py              # serve http://127.0.0.1:8767/
  blind_label_server.py --set prod-blind --port 8769   # another blind set: runs/<set>/, notes/figures/<set>-{anuj,claude}.jsonl

Design: 8 (scenario, seed) cells (2 Panda singles, 2 Dragon singles, 4 two-shots; fixed RNG seed) x the 8 sweep arms =
64 images, shuffled, shown under blind ids with no run, model or prompt-recipe information. The same cells in every
arm make the ratings paired across arms. The labeller sees the scenario text (identical for all arms) and the
character reference crops.

Labels: one row per change, appended to notes/figures/paper-blind-anuj.jsonl with labeller "anuj" (the last row per
blind id wins). The key (runs/paper-blind/blind-key.json) is only read by scripts/blind_label_score.py afterwards.

Review mode (2026-12-24, Anuj's choice: "i suggest you label, i review and audit and finalize"): Claude's blind
claude-visual labels (notes/figures/paper-blind-claude.jsonl) are shown pre-filled, marked as Claude's, wherever Anuj
has no label yet. Nothing is saved for Anuj until he acts (A accepts as shown, or any change). Still blind to the arm.
Each saved row records agrees_with_claude (overall and checks identical), suggestion_shown (the page reports that
Claude's label was what it showed), and where the item's verdict came from, decided by Anuj's FIRST row with a verdict:
- verdict_origin = "independent" (+ edited_after_claude) when that row predates Claude's labels (b01-b10);
- reviewed_from = "claude-visual" when that first verdict was made with Claude's label on screen; later rows inherit it;
- neither, when the first verdict came later without Claude's label on screen (scorer: "no review record").
The page: no input until the data has loaded; saves are queued in action order; drafts (no verdict yet) stay local
until a verdict is acknowledged; on a failed save the page stops saving, names the unsaved and skipped items and asks
for a reload; "reviewed by you" counts acknowledged verdicts only.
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
<b>Note</b><textarea id=note rows=2 maxlength=500 style="width:100%"></textarea>
<p class=mut>Saved on every change. Reference crops (canon):</p><div id=refs></div>
</div>
<script>
let items=[],labels={},sugg={},drafts={},i=0,ready=false,acked=new Set();
document.querySelectorAll('#side input,#side button,#note').forEach(x=>x.disabled=true);  // enabled once loaded
const CHECKS=__CHECKS__;
async function load(){items=await (await fetch('/api/items')).json();labels=await (await fetch('/api/labels')).json();sugg=await (await fetch('/api/claude')).json();
 document.getElementById('refs').innerHTML=(await (await fetch('/api/refs')).json()).map(r=>`<img src="/ref/${r}" title="${r}">`).join('');
 acked=new Set(Object.keys(labels).filter(k=>labels[k].overall));
 i=items.findIndex(t=>!labels[t.id]||!labels[t.id].overall);if(i<0)i=0;show(true);ready=true;
 document.querySelectorAll('#side input,#side button,#note').forEach(x=>x.disabled=false)}  // no input until loaded
function checksFor(t){return (t.char=='duo'?[...CHECKS.panda,...CHECKS.dragon,...CHECKS.duo]:CHECKS[t.char]).concat(CHECKS.all).concat(t.extra_checks||[])}  // extra_checks: per-item staging questions (plan-layered-staging S7)
function cur(t){return labels[t.id]&&labels[t.id].overall?labels[t.id]:(drafts[t.id]||sugg[t.id]||{})}
function hdr(){const t=items[i];document.getElementById('hdr').textContent=`${t.id} · ${i+1}/${items.length} · reviewed by you ${acked.size}/${items.length}`+(halted?' · saving stopped':pending?' · saving…':'')}
function badge(t){const s=document.getElementById('src'),mine=labels[t.id]&&labels[t.id].overall;
 if(halted){halt();}
 else if(mine){const L=labels[t.id];s.textContent=L.unacked?'Your label (saving…)':L.origin==='independent'?'Your label (independent verdict)':'Your label'+(L.origin==='reviewed'&&L.agrees_with_claude===false?' (changed from Claude’s)':'');s.style.color='#2e7d32'}
 else if(sugg[t.id]){s.textContent='Claude’s label (AI, not yet reviewed): press A to accept, or change it';s.style.color='#b26a00'}
 else if(drafts[t.id]){s.textContent='Draft, not saved: choose U, F or X to save it';s.style.color='#b26a00'}
 else{s.textContent='';}
}
function show(first){const t=items[i],mine=labels[t.id]&&labels[t.id].overall,l=cur(t);
 badge(t);
 hdr();
 document.getElementById('txt').textContent='Scenario: '+t.text;
 document.getElementById('im').src='/'+t.file;
 document.querySelectorAll('button[data-v]').forEach(b=>b.classList.toggle('on',l.overall==b.dataset.v));
 const box=document.getElementById('checks');
 if(box.dataset.id===t.id){box.querySelectorAll('input').forEach(x=>x.checked=!!(l.checks||{})[x.dataset.c])}  // same item: update in place, so a click in progress is not lost
 else{box.dataset.id=t.id;box.innerHTML=checksFor(t).map(c=>`<label><input type=checkbox data-c="${c}" ${(l.checks||{})[c]?'checked':''}> ${c}</label>`).join('');
  box.querySelectorAll('input').forEach(x=>{x.onchange=()=>save();x.disabled=halted})}
 const nt=document.getElementById('note');if(first||document.activeElement!==nt)nt.value=l.note||''}
// Saves go through one ordered queue. Each action captures the full label (verdict, checks, note) at the moment it
// happens and updates the local copy at once, so a later action always includes earlier ones; POSTs leave in action
// order. Before any verdict exists (no saved label, no Claude suggestion), edits are kept as a local draft, shown as
// unsaved, and cleared only after the first verdict is acknowledged. If any save fails, saving stops: queued saves are
// not sent, inputs are disabled, and the page names the unsaved items and asks for a reload (no client-side merging).
// Each POST says whether Claude's suggestion was on screen, so the server records review provenance only when it was.
let q=Promise.resolve(),pending=0,halted=false,failed=[];
function halt(){halted=true;hdr();document.querySelectorAll('#side input,#side button,#note').forEach(x=>x.disabled=true);
 const s=document.getElementById('src');s.textContent='NOT SAVED ('+[...new Set(failed)].join(', ')+'): the server did not confirm, or the save was skipped after a failure. Saving has stopped so nothing is overwritten; reload the page to see what was saved.';s.style.color='#c62828'}
function save(overall){if(halted||!ready)return;const t=items[i],l=Object.assign({},cur(t));
 const shown=!(labels[t.id]&&labels[t.id].overall)&&!drafts[t.id]&&!!sugg[t.id];  // Claude's suggestion is what is on screen
 if(typeof overall=='string')l.overall=overall;
 l.checks={};document.querySelectorAll('#checks input').forEach(x=>l.checks[x.dataset.c]=x.checked);
 l.note=document.getElementById('note').value;
 if(!l.overall){drafts[t.id]={checks:l.checks,note:l.note};show();return}  // no verdict yet: keep a local draft
 const hadDraft=!!drafts[t.id];
 const prev=labels[t.id];l.unacked=true;l.origin=prev&&prev.origin||(shown?'reviewed':(prev?prev.origin:null));
 labels[t.id]=l;pending++;show();
 const body=JSON.stringify({id:t.id,overall:l.overall,checks:l.checks,note:l.note,suggestion_shown:shown});
 q=q.then(async()=>{if(halted){pending--;failed.push(t.id);halt();return}  // skipped: named in the banner
  let r=null;try{const resp=await fetch('/api/label',{method:'POST',headers:{'content-type':'application/json'},body});r=resp.ok?await resp.json():null}catch(e){r=null}
  pending--;
  if(!r||!r.ok){failed.push(t.id);halt();return}
  if(hadDraft&&labels[t.id]===l)delete drafts[t.id];
  acked.add(t.id);delete l.unacked;if(labels[t.id]===l){l.agrees_with_claude=r.agrees_with_claude;l.origin=r.origin}
  if(items[i].id===t.id&&document.activeElement.id!=='note')show();else{hdr();if(items[i].id===t.id)badge(t)}})}
document.querySelectorAll('button[data-v]').forEach(b=>b.onclick=()=>save(b.dataset.v));
document.getElementById('note').onchange=()=>save();
// Warn before leaving while a note has unsaved typing or a save is still pending.
function noteDirty(){const t=items[i];return !!t&&document.getElementById('note').value!==(cur(t).note||'')}
window.addEventListener('beforeunload',e=>{if(!halted&&(pending>0||noteDirty()||Object.keys(drafts).length)){e.preventDefault();e.returnValue=''}});
document.onkeydown=e=>{if(e.target.tagName=='TEXTAREA'||!ready||e.metaKey||e.ctrlKey||e.altKey)return;  // Cmd+F etc. are not shortcuts here
const k=e.key.toLowerCase();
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
                prev = out.get(r["id"], {})
                out[r["id"]] = {k: r.get(k) for k in ("overall", "checks", "note", "agrees_with_claude")}
                out[r["id"]]["origin"] = prev.get("origin") or (origin_of(r) if r.get("overall") else None)
    return out


def origin_of(first):
    """Where an item's verdict came from, given the author's first row with a verdict (same rule as the scorer)."""
    if is_independent(first, claude_started()):
        return "independent"
    return "reviewed" if first.get("reviewed_from") else "no review record"


def first_verdict(bid, path=None):
    """The author's first row for this item that carries a verdict (rows with a null verdict are skipped)."""
    path = path or LABELS
    if path.is_file():
        for line in path.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                if r["id"] == bid and r.get("overall"):
                    return r
    return None


def claude_started(path=None):
    path = path or CLAUDE
    ats = [json.loads(x)["at"] for x in path.read_text().splitlines() if x.strip()] if path.is_file() else []
    return min(ats, default=None)


def is_independent(first, c_at):
    """Same rule as blind_label_score.py: the first verdict was recorded before Claude's labels existed."""
    return first is not None and not first.get("reviewed_from") and (c_at is None or first["at"] < c_at)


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
        if path.startswith("/img/") and re.fullmatch(r"/img/[a-z]\d\d\.png", path):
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
        row["suggestion_shown"] = bool(r.get("suggestion_shown"))
        if c:
            first = first_verdict(r["id"])
            if is_independent(first, claude_started()):
                row["verdict_origin"] = "independent"  # first labelled before Claude's labels existed
                row["edited_after_claude"] = True
            elif first is not None:
                if first.get("reviewed_from"):
                    row["reviewed_from"] = first["reviewed_from"]  # provenance is set by the first verdict
            elif row["suggestion_shown"]:
                row["reviewed_from"] = "claude-visual"  # first verdict, made with Claude's label on screen
            row["agrees_with_claude"] = c["overall"] == row["overall"] and (c["checks"] or {}) == row["checks"]
        with open(LABELS, "a") as f:
            f.write(json.dumps(row) + "\n")
        self._send(json.dumps({"ok": True, "agrees_with_claude": row.get("agrees_with_claude"),
                               "origin": latest_labels().get(r["id"], {}).get("origin")}))


def use_set(name, labels_dir=None):
    """Point the server at the blind set runs/<name>/ and its label files notes/figures/<name>-{anuj,claude}.jsonl
    (labels_dir: a scratch directory for tests)."""
    global OUT, KEY, ITEMS, LABELS, CLAUDE
    OUT = ROOT / "runs" / name
    KEY, ITEMS = OUT / "blind-key.json", OUT / "items.json"
    ld = Path(labels_dir) if labels_dir else ROOT / "notes/figures"
    LABELS = ld / f"{name}-anuj.jsonl"
    CLAUDE = ld / f"{name}-claude.jsonl"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true", help="build the paper set (other sets have their own builder)")
    ap.add_argument("--set", default="paper-blind", help="blind set name (runs/<set>/)")
    ap.add_argument("--port", type=int, default=8767)
    ap.add_argument("--labels-dir", help="scratch label directory (tests); default notes/figures")
    a = ap.parse_args()
    use_set(a.set, a.labels_dir)
    if a.build and a.set != "paper-blind":
        raise SystemExit("--build only builds paper-blind; build other sets with their own script")
    if a.build:
        return build()
    if not ITEMS.is_file():
        raise SystemExit("run with --build first")
    print(f"http://127.0.0.1:{a.port}/")
    ThreadingHTTPServer(("127.0.0.1", a.port), H).serve_forever()


if __name__ == "__main__":
    main()

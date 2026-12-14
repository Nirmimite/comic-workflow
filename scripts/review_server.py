#!/usr/bin/env python
"""Local click-through approval for teacher-model cells (data/incoming/cells/**). Binds 127.0.0.1 only.

  ~/.venvs/comic-workflow/bin/python scripts/review_server.py      -> http://127.0.0.1:8766/
Keys: A approve · R reject · J/K or arrows next/prev · E edit caption · 1-7 reject reason.
Every decision is written straight into the cell's .json (approved, approved_by, approved_at, reject_reason, caption)
and appended to data/incoming/cells/decisions.jsonl (audit trail). `--commit` appends approved cells that are not yet
in data/manifest.jsonl to it (origin = the teacher model), which is what training data prep reads.
"""
import argparse
import datetime as dt
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
CELLS = ROOT / "data/incoming/cells"
REASONS = ["off-model", "wrong view/pose", "artifact/anatomy", "text or symbols", "style off", "duplicate", "bad crop"]


def all_cells():
    out = []
    for js in sorted(CELLS.glob("*/*.json")):
        m = json.loads(js.read_text())
        m["_json"] = str(js.relative_to(ROOT))
        out.append(m)
    return out


def stats(cells):
    by = {}
    for c in cells:
        s = by.setdefault(c["origin"], {"n": 0, "ok": 0, "rej": 0, "cost": 0.0})
        s["n"] += 1
        s["cost"] += c.get("cost_usd_per_cell", 0)
        if c["approved"] is True:
            s["ok"] += 1
        elif c["approved"] is False:
            s["rej"] += 1
    return by


PAGE = """<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Review teacher cells</title><style>
:root{--bg:#faf8f3;--fg:#222;--mut:#666;--line:#ddd;--card:#fff;--ok:#1b7f3b;--bad:#b3261e;--sel:#2a6fdb}
@media (prefers-color-scheme:dark){:root{--bg:#161616;--fg:#e8e6e1;--mut:#9a978f;--line:#333;--card:#1f1f1f;--ok:#5cc27a;--bad:#ff8a80;--sel:#7aa7ff}}
body{font:14px/1.4 -apple-system,system-ui,sans-serif;background:var(--bg);color:var(--fg);margin:0}
header{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);padding:8px 16px;z-index:2}
.small{font-size:12px;color:var(--mut)}main{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px;padding:12px 16px}
.c{background:var(--card);border:2px solid var(--line);border-radius:6px;padding:6px}.c.sel{border-color:var(--sel)}
.c.ok{border-color:var(--ok)}.c.bad{border-color:var(--bad);opacity:.6}img{width:100%;display:block;border-radius:3px;cursor:zoom-in}
textarea{width:100%;font:12px/1.3 ui-monospace,monospace;background:transparent;color:inherit;border:1px solid var(--line);border-radius:3px;box-sizing:border-box}
button{font:inherit;font-size:12px;margin:2px 2px 0 0}.st{font-weight:600;font-size:12px}.st.ok{color:var(--ok)}.st.bad{color:var(--bad)}
table{border-collapse:collapse;font-size:12px}td,th{border:1px solid var(--line);padding:2px 6px}
#zoom{position:fixed;inset:0;background:rgba(0,0,0,.88);display:none;align-items:center;justify-content:center;z-index:9}#zoom img{max-width:95vw;max-height:94vh;width:auto}
</style></head><body><header><b>Review teacher cells</b> · <span id=cnt></span> · show
<select id=flt><option value=pending>pending</option><option value=all>all</option><option value=ok>approved</option><option value=bad>rejected</option><option value=flag>approved + audit-flagged</option></select>
<span class=small>A approve · R reject (1–7 = reason) · J/K next/prev · E edit caption · click image to zoom</span>
<div id=stats class=small></div></header><main id=g></main><div id=zoom><img alt=""></div>
<script>
const REASONS=__REASONS__;let cells=[],sel=0;
const SPEC=["spectacles","dragon tails","panda ears","duplicated prop","extra/missing limbs","panda no arms","dragon no arms","panda eye patches","hybrid","limb on wrong","characters","extra character","dragon wings","dragon clothing","no hoodie","head deformed","laptop with","text/symbols","speech bubble","missing hand"];
const aflags=c=>((c.audit||{}).flags||[]).filter(f=>SPEC.some(s=>f.startsWith(s)));
async function load(){cells=await (await fetch('/api/cells')).json();render();}
function vis(){const f=flt.value;return cells.filter(c=>f==='all'||(f==='pending'&&c.approved===null)||(f==='ok'&&c.approved===true)||(f==='bad'&&c.approved===false)||(f==='flag'&&c.approved===true&&aflags(c).length>0));}
function render(){const v=vis();sel=Math.min(sel,Math.max(0,v.length-1));
 g.innerHTML=v.map((c,i)=>`<div class="c ${i===sel?'sel':''} ${c.approved===true?'ok':c.approved===false?'bad':''}" data-i=${i}>
 <img loading=lazy src="/f/${encodeURI(c.file)}"><div class=small>${c.origin.replace('openrouter-','')} · ${c.job} c${c.cell} · ${c.size.join('×')}${c.crop_method&&c.crop_method.startsWith('fallback')?' · <b style="color:var(--bad)">check crop edges</b>':''}</div>
 <div class=small>${c.cell_text||''}</div>${aflags(c).length?`<div class=small style="color:var(--bad)"><b>audit:</b> ${aflags(c).join(' · ')}${c.audit.notes?' — '+c.audit.notes:''}</div>`:''}<textarea rows=3 data-cap>${c.caption}</textarea>
 <span class="st ${c.approved===true?'ok':c.approved===false?'bad':''}">${c.approved===true?'approved':c.approved===false?'rejected: '+(c.reject_reason||''):'pending'}</span><br>
 <button data-a=1>Approve (A)</button>${REASONS.map((r,k)=>`<button data-r="${r}">${k+1} ${r}</button>`).join('')}</div>`).join('');
 const s=cells.reduce((a,c)=>{a[c.approved===null?'p':c.approved?'o':'r']++;return a},{p:0,o:0,r:0});
 cnt.textContent=`${s.o} approved · ${s.r} rejected · ${s.p} pending`;
 fetch('/api/stats').then(r=>r.json()).then(st=>{stats.innerHTML='<table><tr><th>source</th><th>cells</th><th>approved</th><th>rejected</th><th>acceptance</th><th>$ per approved</th></tr>'+
 Object.entries(st).map(([k,x])=>`<tr><td>${k}</td><td>${x.n}</td><td>${x.ok}</td><td>${x.rej}</td><td>${x.ok+x.rej?Math.round(100*x.ok/(x.ok+x.rej))+'%':'–'}</td><td>${x.ok?'$'+(x.cost/x.ok).toFixed(4):'–'}</td></tr>`).join('')+'</table>'});
 const el=g.querySelector('.sel');if(el)el.scrollIntoView({block:'nearest'});}
async function decide(i,ok,reason){const c=vis()[i];if(!c)return;const cap=g.querySelectorAll('.c')[i].querySelector('[data-cap]').value;
 const r=await fetch('/api/decide',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({json:c._json,approved:ok,reason:reason||null,caption:cap})});
 if(!r.ok){alert('save failed');return}Object.assign(c,await r.json());if(flt.value!=='pending'&&flt.value!=='flag')sel++;render();}
g.onclick=e=>{const card=e.target.closest('.c');if(!card)return;const i=+card.dataset.i;sel=i;
 if(e.target.tagName==='IMG'){zoom.querySelector('img').src=e.target.src;zoom.style.display='flex';return}
 if(e.target.dataset.a)decide(i,true);else if(e.target.dataset.r)decide(i,false,e.target.dataset.r);else if(e.target.tagName!=='TEXTAREA')render();};
zoom.onclick=()=>zoom.style.display='none';flt.onchange=()=>{sel=0;render()};
document.onkeydown=e=>{if(e.target.tagName==='TEXTAREA'){if(e.key==='Escape')e.target.blur();return}
 if(zoom.style.display==='flex'){zoom.style.display='none';return}
 const k=e.key.toLowerCase();if(k==='a')decide(sel,true);else if(k==='r')decide(sel,false,REASONS[0]);
 else if(/^[1-7]$/.test(k))decide(sel,false,REASONS[+k-1]);else if(k==='j'||k==='arrowright'){sel++;render()}
 else if(k==='k'||k==='arrowleft'){sel=Math.max(0,sel-1);render()}else if(k==='e'){e.preventDefault();g.querySelector('.sel [data-cap]').focus()}
 else if(k===' '){e.preventDefault();const im=g.querySelector('.sel img');if(im){zoom.querySelector('img').src=im.src;zoom.style.display='flex'}}};
load();
</script></body></html>"""


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        b = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        if path == "/":
            return self.send(200, PAGE.replace("__REASONS__", json.dumps(REASONS)), "text/html; charset=utf-8")
        if path == "/api/cells":
            return self.send(200, json.dumps(all_cells()))
        if path == "/api/stats":
            return self.send(200, json.dumps(stats(all_cells())))
        if path.startswith("/f/"):
            p = (ROOT / path[3:]).resolve()
            if CELLS.resolve() in p.parents and p.suffix == ".png" and p.exists():
                return self.send(200, p.read_bytes(), "image/png")
        self.send(404, '{"error":"not found"}')

    def do_POST(self):
        if urlparse(self.path).path != "/api/decide":
            return self.send(404, "{}")
        req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        js = (ROOT / req["json"]).resolve()
        if CELLS.resolve() not in js.parents or js.suffix != ".json" or not js.exists():
            return self.send(400, '{"error":"bad path"}')
        m = json.loads(js.read_text())
        m.update(approved=bool(req["approved"]), approved_by="anuj", approved_at=dt.datetime.now().isoformat(timespec="seconds"),
                 reject_reason=None if req["approved"] else req.get("reason"), caption=str(req.get("caption") or m["caption"]).strip())
        js.write_text(json.dumps(m, indent=2))
        with open(CELLS / "decisions.jsonl", "a") as f:
            f.write(json.dumps({k: m[k] for k in ("file", "origin", "approved", "reject_reason", "caption", "approved_at")}) + "\n")
        m["_json"] = req["json"]
        self.send(200, json.dumps(m))


def commit():
    """Append newly approved cells, and sync decisions/captions of cells already in the manifest (re-review)."""
    man = ROOT / "data/manifest.jsonl"
    cur = {c["file"]: c for c in all_cells()}
    rows, changed = [], 0
    for l in open(man):
        r = json.loads(l)
        c = cur.get(r["file"])
        if c and (r.get("approved") != c["approved"] or r.get("caption") != c["caption"]):
            r.update(approved=c["approved"], caption=c["caption"], reject_reason=c.get("reject_reason"),
                     approved_at=c.get("approved_at"))
            changed += 1
        rows.append(r)
    man.write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(f"synced {changed} manifest rows from re-review")
    have = {r["file"] for r in rows}
    new = [c for c in all_cells() if c["approved"] is True and c["file"] not in have]
    with open(man, "a") as f:
        for c in new:
            f.write(json.dumps({"file": c["file"], "origin": c["origin"], "char": c["char"], "caption": c["caption"],
                                "source_file": c["source_file"], "crop_box": c["crop_box"], "postprocess": c["postprocess"],
                                "approved": True, "approved_by": c.get("approved_by"), "approved_at": c.get("approved_at")}) + "\n")
    print(f"appended {len(new)} approved cells to {man.relative_to(ROOT)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--commit", action="store_true", help="append approved cells to data/manifest.jsonl and exit")
    a = ap.parse_args()
    if a.commit:
        commit()
    else:
        print(f"review: http://127.0.0.1:{a.port}/", flush=True)
        ThreadingHTTPServer(("127.0.0.1", a.port), H).serve_forever()

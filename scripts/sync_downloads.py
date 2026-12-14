#!/usr/bin/env python
"""Parse runs/fetch.log into runs/downloads.jsonl and the Trackio project `dpvd-downloads`
(one Trackio run per repo: MB received over Xet, disk MB, bandwidth, attempts, done/failed).
Idempotent: rebuilds downloads.jsonl and recreates the Trackio project each time."""
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINE = re.compile(r"^(\d\d:\d\d:\d\d) \[fetch ([^\]]+)\] (.*)$")
NUM = re.compile(r"(xet_bytes|xet_bw|disk)=(\d+)")

rows = []
for line in (ROOT / "runs/fetch.log").read_text(errors="replace").splitlines():
    m = LINE.match(line)
    if not m:
        continue
    t, repo, msg = m.groups()
    r = {"time": t, "repo": repo}
    if msg.startswith("progress"):
        r.update({k: int(v) for k, v in NUM.findall(msg)})
        r["event"] = "progress"
    elif msg.startswith("attempt"):
        r["event"], r["attempt"] = "attempt", int(msg.split()[1].rstrip(","))
    elif msg.startswith("done"):
        r["event"] = "done"
    elif "exited" in msg or "FAILED" in msg or "stalled" in msg:
        r["event"], r["detail"] = "error", msg
    else:
        continue
    rows.append(r)
(ROOT / "runs/downloads.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))

by = defaultdict(list)
for r in rows:
    by[r["repo"]].append(r)
import trackio
try:
    trackio.delete_project("dpvd-downloads", force=True)
except Exception:
    pass
for repo, rs in by.items():
    run = trackio.init(project="dpvd-downloads", name=repo.replace("/", "--"), config={"repo": repo})
    for i, r in enumerate(rs):
        if r["event"] == "progress":
            run.log({"xet_mb": r.get("xet_bytes", 0), "disk_mb": r.get("disk", 0),
                     "xet_bw_kbs": min(r.get("xet_bw", 0), 10**6)}, step=i)
    run.log({"summary/attempts": max([x.get("attempt", 0) for x in rs] or [0]),
             "summary/errors": sum(x["event"] == "error" for x in rs),
             "summary/done": int(any(x["event"] == "done" for x in rs))})
    trackio.finish()
print(f"{len(rows)} events, {len(by)} repos -> runs/downloads.jsonl + trackio dpvd-downloads")

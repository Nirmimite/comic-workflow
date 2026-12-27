#!/usr/bin/env python
"""Staging blind-round tests (notes/plan-layered-staging.md T7) on a scratch set and scratch label files:
per-item staging checks save and reload through the label server; the readout scores each pre-registered case, counts
a missing v2 as worse, and gives no success verdict while a presented item is unlabelled. Writes only
runs/scratch-staging-test/ and a temp label dir; never real data.

  python tests/test_staging_blind.py
"""
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
SET = "scratch-staging-test"
D = ROOT / "runs" / SET
fails = 0


def expect(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("PASS" if ok else "FAIL"), name, "" if ok else f"got {got!r} want {want!r}")


SPEC = {p["id"]: p["staging_checks"] for p in yaml.safe_load((ROOT / "production/layered-staging.yaml").read_text())["panels"]}
if D.exists():
    shutil.rmtree(D)  # this test's own scratch set
(D / "img").mkdir(parents=True)
key, n = {}, 0
for pid, sc in SPEC.items():
    for arm in ("v1",) if pid == "e07-s7" else ("v1", "v2"):  # e07: v2 not layered, v1 still presented
        n += 1
        key[f"s{n:02d}"] = {"panel": pid, "scenario": pid[:3], "seed": int(pid.split("-s")[1]), "arm": arm,
                            "staging_checks": sc}
ID = {(v["panel"], v["arm"]): b for b, v in key.items()}
for b in key:
    Image.new("RGB", (64, 64), "white").save(D / "img" / f"{b}.png")
(D / "items.json").write_text(json.dumps([{"id": b, "file": f"img/{b}.png", "char": "duo", "text": "t",
                                           "extra_checks": v["staging_checks"]} for b, v in key.items()]))
(D / "blind-key.json").write_text(json.dumps({"key": key, "not_layered": {"e07-s7": "not layerable (flat target kept)"}}))
tmp = Path(tempfile.mkdtemp())
LAB = tmp / f"{SET}-anuj.jsonl"
s = socket.socket()
s.bind(("127.0.0.1", 0))
port = s.getsockname()[1]
s.close()
srv = subprocess.Popen([PY, "scripts/blind_label_server.py", "--set", SET, "--port", str(port), "--labels-dir", str(tmp)],
                       cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
canon = {"matches the scenario": True, "no anatomy errors": True}


def readout():
    out = tmp / "readout.md"
    r = subprocess.run([PY, "scripts/staging_readout.py", "--set", SET, "--labels", str(LAB), "--out", str(out)],
                       cwd=ROOT, capture_output=True, text=True)
    txt = out.read_text() if out.is_file() else r.stderr
    rows = {l.split(" | ")[0][2:]: l.split(" | ") for l in txt.splitlines() if l.startswith("| e")}
    return txt, rows


try:
    base = f"http://127.0.0.1:{port}"
    for _ in range(50):
        try:
            urllib.request.urlopen(base + "/api/items", timeout=1)
            break
        except OSError:
            time.sleep(0.1)
    page = urllib.request.urlopen(base + "/").read().decode()
    expect("page appends extra_checks to the item's checks", "concat(t.extra_checks||[])" in page, True)

    def post(pid, arm, overall, staged, **over):
        sc = SPEC[pid]
        ch = {**canon, **over, **{c: staged if isinstance(staged, bool) else (c in staged) for c in sc}}
        req = urllib.request.Request(base + "/api/label", data=json.dumps({"id": ID[(pid, arm)], "overall": overall,
                                     "checks": ch, "note": f"{pid} {arm}"}).encode(), headers={"content-type": "application/json"})
        return json.loads(urllib.request.urlopen(req).read())
    # e16: rank gain, staging resolved, no regression -> better
    post("e16-s42", "v1", "fix", False)
    post("e16-s42", "v2", "usable", True)
    # e12 (its real question): rank gain, staging resolved, but a canon check lost -> worse
    post("e12-s42", "v1", "fix", False)
    post("e12-s42", "v2", "usable", True, **{"no anatomy errors": False})
    # e09: rank gain but one staging check unticked -> equal
    post("e09-s7", "v1", "fix", False)
    post("e09-s7", "v2", "usable", ["Panda standing on the floor behind Dragon", "Dragon seated at the desk"])
    # e08 s7/s42: v2 better; e07 v1 labelled, v2 missing
    for pid in ("e08-s7", "e08-s42"):
        post(pid, "v2", "usable", True)
    post("e07-s7", "v1", "fix", False)
    got = json.loads(urllib.request.urlopen(base + "/api/labels").read())
    b16 = ID[("e16-s42", "v2")]
    expect("staging checks saved and reloaded", got[b16]["checks"].get("sitting back to back, touching"), True)
    expect("labels went to the scratch dir only", LAB.is_file() and not (ROOT / "notes/figures" / f"{SET}-anuj.jsonl").exists(),
           True)
    txt, rows = readout()
    expect("incomplete (e08 v1 unlabelled): no success verdict", "not evaluated: 2 presented item(s) unlabelled" in txt, True)
    expect("incomplete: e08 rows are not counted better", rows["e08-s7"][7], "equal")
    for pid in ("e08-s7", "e08-s42"):
        post(pid, "v1", "fix", False)
    txt, rows = readout()
    expect("e16: rank gain + resolved + no regression = better", rows["e16-s42"][7], "better")
    expect("e12: rank gain but a canon check lost = worse", (rows["e12-s42"][7], "no anatomy errors" in rows["e12-s42"][6]),
           ("worse", True))
    expect("e09: rank gain with one staging check unticked = equal", (rows["e09-s7"][7], rows["e09-s7"][5]),
           ("equal", "no: Panda pointing at the monitor"))
    expect("e07: v1 presented and labelled, v2 missing = worse", (rows["e07-s7"][2], rows["e07-s7"][7], "v2 missing" in rows["e07-s7"][8]),
           ("fix", "worse", True))
    expect("tally: better 3 (e16, e08 x2), worse 2 (e12, e07), equal 1", "Better 3, worse 2, equal 1 of 6" in txt, True)
    expect("complete: success verdict given (not met)", "Success criterion (better >= 4, worse 0): not met" in txt, True)
    expect("disclosures present", all(x in txt for x in ("Prior exposure", "guessable", "eyeline", "not independent")), True)
finally:
    srv.terminate()
    srv.wait()
shutil.rmtree(D)
shutil.rmtree(tmp)
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)

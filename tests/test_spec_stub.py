#!/usr/bin/env python
"""layered_spec_stub.py round trip (notes/plan-layered-staging.md item 9, R8): a complete flat two-shot gives a stub
that passes make_layered preflight; a stub with TODO (no bbox, or a pose that rests on something) is refused.
Synthetic flat spec and image under runs/scratch-stub/; no model; never real data.

  python tests/test_spec_stub.py
"""
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
D = ROOT / "runs/scratch-stub"
fails = 0


def expect(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("PASS" if ok else "FAIL"), name, "" if ok else f"got {got!r} want {want!r}")


if D.exists():
    shutil.rmtree(D)
D.mkdir(parents=True)
flat = D / "p1__s7.png"
Image.new("RGB", (64, 64), "white").save(flat)
box = [{"id": "panda", "bbox": [450, 60, 990, 470], "desc": "Full body, three-quarter view facing right. Standing, waving"},
       {"id": "dragon", "bbox": [400, 560, 990, 960], "desc": "Full body, three-quarter view facing left. Standing, calm"}]
spec = {"seeds": [7, 42], "panels": [
    {"id": "p1", "chars": ["panda", "dragon"], "text": "Medium shot. Panda waves, Dragon calm.", "bbox": box},
    {"id": "p2", "chars": ["panda", "dragon"], "text": "Medium shot. Both stand."},
    {"id": "p3", "chars": ["panda", "dragon"], "text": "Panda seated.", "bbox": [{**box[0], "desc": "Full body. Seated on a stool"}, box[1]]},
    {"id": "p4", "chars": ["panda"], "text": "Panda alone."},
    {"id": "p5", "chars": ["panda", "dragon"], "text": "Both stand.", "bbox": [{"id": "panda", "desc": "Standing"}, box[1]]}]}
(D / "flat.yaml").write_text(yaml.safe_dump(spec))


def stub(pid, *extra):
    r = subprocess.run([PY, "scripts/layered_spec_stub.py", str(D / "flat.yaml"), "--panel", pid, "--seed", "7",
                        "--flat", str(flat), *extra], cwd=ROOT, capture_output=True, text=True)
    return r


def preflight(text, name):
    f = D / f"{name}.yaml"
    f.write_text(text)
    r = subprocess.run([PY, "scripts/make_layered.py", str(f), "--out", str(D / f"out-{name}"), "--steps", "none"],
                       cwd=ROOT, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr)


r = stub("p1", "--plate", "Medium shot of an empty office, a wooden floor at the bottom")
y = yaml.safe_load(r.stdout)["panels"][0]
expect("stub keeps text, seed and anchor", (y["text"], y["target_seed"], y["control_seed"], y["anchor"]),
       (spec["panels"][0]["text"], 7, 42, "bbox"))
expect("stub records the rejected flat and its sha256",
       (y["retry_of"]["seed"], y["retry_of"]["sha256"]), (7, hashlib.sha256(flat.read_bytes()).hexdigest()))
expect("pose comes from the bbox desc", y["layers"]["panda"]["pose"], box[0]["desc"])
expect("no staging keys added", any(k in y for k in ("props", "height_ratio", "contact")), False)
rc, out = preflight(r.stdout, "complete")
expect("complete stub passes preflight", rc, 0)
rc, out = preflight(stub("p1").stdout, "noplate")
expect("no --plate: TODO plate refused", (rc != 0, "TODO" in out), (True, True))
rc, out = preflight(stub("p2", "--plate", "x").stdout, "nobbox")
expect("no bbox: TODO refused", (rc != 0, "TODO" in out), (True, True))
rc, out = preflight(stub("p3", "--plate", "x").stdout, "seated")
expect("a seated pose without support: TODO refused", (rc != 0, "TODO" in out), (True, True))
expect("single-character panel refused", stub("p4").returncode != 0, True)
r5 = stub("p5", "--plate", "x")
rc, out = preflight(r5.stdout, "nocoords") if r5.returncode == 0 else (r5.returncode, r5.stderr)
expect("a bbox entry without coordinates: TODO refused (no crash)", (r5.returncode, rc != 0, "TODO" in out), (0, True, True))
import tempfile  # noqa: E402
with tempfile.TemporaryDirectory() as t:  # a spec outside the checkout is recorded as given
    shutil.copy(D / "flat.yaml", Path(t) / "flat.yaml")
    r6 = subprocess.run([PY, "scripts/layered_spec_stub.py", str(Path(t) / "flat.yaml"), "--panel", "p1", "--seed", "7",
                         "--flat", str(flat), "--plate", "x"], cwd=ROOT, capture_output=True, text=True)
    expect("spec outside the checkout: stub written, path recorded as given",
           (r6.returncode, yaml.safe_load(r6.stdout)["panels"][0]["retry_of"]["spec"] if r6.returncode == 0 else None),
           (0, str(Path(t) / "flat.yaml")))
shutil.rmtree(D)
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)

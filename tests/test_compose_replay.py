#!/usr/bin/env python
"""Legacy byte check (notes/plan-layered-staging.md S2/T6/U2): composes two stored fixtures through the real entry point
(`layers_phase1.py compose`) with the judge replayed from each fixture's log (LAYERS_JUDGE_REPLAY), into
runs/scratch-replay/, and requires every composite to equal the stored one byte for byte. No model loads.

  python tests/test_compose_replay.py
Fixtures: (a) runs/layered-apache-duo/e11-s7 (anchor: bbox, no staging keys); (b) runs/layers/prod/validate/s7-handover
(head placement, fit_bottom). The plan named Context r2 p1 for (b); its plate files are no longer on disk.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
FIX = ["runs/layered-apache-duo/e11-s7", "runs/layers/prod/validate/s7-handover"]
fails = 0
for f in FIX:
    F, S = ROOT / f, ROOT / "runs/scratch-replay" / Path(f).name
    if S.exists():
        shutil.rmtree(S)  # a scratch copy made by this test
    (S / "layers").mkdir(parents=True)
    shutil.copytree(F / "layers/plates", S / "layers/plates")
    env = {**os.environ, "LAYERS_JUDGE_REPLAY": str(F / "layers/phase1.jsonl")}
    r = subprocess.run([PY, "scripts/layers_phase1.py", "compose", "--scene", str(F / "scene.yaml"), "--tone", "bg",
                        "--out", str(S / "layers")], cwd=ROOT, env=env, capture_output=True, text=True)
    if r.returncode:
        fails += 1
        print("FAIL", f, "compose exited", r.returncode, r.stderr[-400:])
        continue
    comps = sorted((F / "layers/compose").glob("*__none.png"))
    if not comps:
        fails += 1
        print("FAIL", f, "fixture has no composites")
    for c in comps:
        ok = (S / "layers/compose" / c.name).read_bytes() == c.read_bytes()
        fails += not ok
        print("PASS" if ok else "FAIL", f, c.name, "byte-identical" if ok else "differs")
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)

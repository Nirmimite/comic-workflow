#!/usr/bin/env python
"""Stage 4 hookup, pass criterion 5 (plan Revision 4): with a pipeline contract, re-exporting an edited panel makes
the artwork review stale. FIXTURE ONLY: the receipts below are filled by this script, not by any reviewer, and say so.

  stage4_stale_review_test.py SRC_EPISODE CANDIDATE__layers.json
Copies SRC_EPISODE to <SRC>-pipeline-fixture, writes brief.json + stage notes + pipeline.json (artwork artifacts =
every art/<pid>.provenance.json and pick sheet), receipts through artwork via `pipeline.py prepare`, marks them pass
(fixture), checks --through artwork (must pass), re-exports p1 from CANDIDATE with export_episode.py --use, checks
again (must fail "review stale"). Exit 0 iff both checks behave as expected.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIPE = ROOT.parent / "dev-panda-and-vibe-dragon/framework/scripts/pipeline.py"
PY = str(Path.home() / ".venvs/comic-workflow/bin/python")
STAGES = ["brief", "research", "story", "art_plan", "artwork"]


def pipe(*a):
    r = subprocess.run([PY, str(PIPE), *a], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main(src, cand):
    src = Path(src).resolve()
    fx = src.with_name(src.name + "-pipeline-fixture")
    if fx.exists():
        shutil.rmtree(fx)
    shutil.copytree(src, fx, ignore=shutil.ignore_patterns("renders", "revisions"))
    note = "FIXTURE for the Stage 4 stale-review test; not a real brief, story or review."
    (fx / "brief.json").write_text(json.dumps({
        "topic": "hookup test", "audience": "fixture", "storyPromise": note,
        "footerLeft": "Dev Panda & Vibe Dragon | in the AI era", "footerRight": "© 2026 Anuj Sadani",
        "references": ["fixture"], "acceptance": [note], "panelCount": 4, "rows": 2, "columns": 2,
        "productionMode": "editable_composite"}, indent=2))
    for n in ("research", "story", "art_plan"):
        (fx / f"{n}.md").write_text(note + "\n")
    rc, out = pipe("init", str(fx))
    assert rc == 0, out
    cfg = json.loads((fx / "pipeline.json").read_text())
    arts = sorted(f"art/{p.name}" for p in (fx / "art").iterdir() if p.name.endswith((".provenance.json", ".pick-sheet.png")))
    for s in cfg["stages"]:
        cfg["stages"][s].update(ownerAgent="fixture-owner", task=note, goal=note,
                                artifacts={"brief": ["brief.json"], "artwork": arts}.get(s, [f"{s}.md"] if s in STAGES else ["brief.json"]))
    (fx / "pipeline.json").write_text(json.dumps(cfg, indent=2))
    for s in STAGES:
        rc, out = pipe("prepare", str(fx), "--through", s)
        assert rc == 0, (s, out)
        rp = fx / "reviews" / f"{s}.json"
        r = json.loads(rp.read_text())
        r.update(reviewerAgent="fixture-not-a-reviewer", status="pass", limitations=[note])
        r["checks"] = {k: {"result": "pass", "evidence": note} for k in r["checks"]}
        rp.write_text(json.dumps(r, indent=2))
    rc1, out1 = pipe("check", str(fx), "--through", "artwork")
    print("before re-export: exit", rc1, json.loads(out1)["failures"] if out1.strip().startswith("{") else out1)
    r = subprocess.run([PY, "scripts/export_episode.py", "production/stage4-hookup.yaml", str(fx), "--no-generate",
                        "--use", f"p1={cand}"], cwd=ROOT, capture_output=True, text=True)
    print("re-export p1 from", cand, "exit", r.returncode)
    rc2, out2 = pipe("check", str(fx), "--through", "artwork")
    fails = json.loads(out2)["failures"] if out2.strip().startswith("{") else out2
    print("after re-export: exit", rc2, fails)
    ok = rc1 == 0 and r.returncode == 0 and rc2 != 0 and any("stale" in f.get("error", "") for f in fails)
    print("STALE-REVIEW TEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))

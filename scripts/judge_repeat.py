#!/usr/bin/env python
"""Is the judge repeatable? Same inputs, same question, N fresh calls (and once with a fresh model load).
Cases: the 'sleepy' visible-change compare that said yes in smoke 6 and no in the 2026-12-15 calibration."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from judge import LOOP_JUDGE, Judge  # noqa: E402
print(f"[calib] judge model: {LOOP_JUDGE}", flush=True)  # recorded in the log (Codex 2026-12-15)

START = "runs/007-finish/tone/007-p2-dragon-disposable__s2__op-s1__tone.png"
CANDS = ["runs/loop-trial4/dragon-p2/r1-10-s101.png", "runs/loop-trial4/dragon-p2/r1-10-s102.png"]
instr = "make the dragon look sleepy"
vis = (f"Image 2 is an edited version of image 1. The request was: \"{instr}\". "
       "Is that change clearly visible when you compare image 2 with image 1?")
sat = f"Does this image satisfy this request: \"{instr}\"?"
rows = []
for load in (1, 2):
    J = Judge(LOOP_JUDGE)
    for c in CANDS:
        for k in range(3):
            rows.append({"load": load, "cand": c, "k": k, "vis": J.compare(START, c, vis)["raw"],
                         "sat": J.yesno(c, sat)["raw"]})
            print(json.dumps(rows[-1]), flush=True)
    # order effect: ask after other calls (the loop asks after locate/checklist), then again
    J.locate(CANDS[0]); J.checklist(CANDS[0], "vbdrgn wingless dragon", "dragon")
    for c in CANDS:
        rows.append({"load": load, "cand": c, "k": "after-other-calls", "vis": J.compare(START, c, vis)["raw"]})
        print(json.dumps(rows[-1]), flush=True)
    del J
Path("runs/judge-repeat.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))

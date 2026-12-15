#!/usr/bin/env python
"""Why did visible_change say yes inside the loop but no in isolation (same bytes)? Replays the loop's call
sequence for the sleepy candidates and asks the compare after each prefix of it."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from judge import LOOP_JUDGE, Judge  # noqa: E402
print(f"[calib] judge model: {LOOP_JUDGE}", flush=True)  # recorded in the log (Codex 2026-12-15)
START = "runs/007-finish/tone/007-p2-dragon-disposable__s2__op-s1__tone.png"
C = "runs/loop-trial5/dragon-p2/r1-10-s101.png"
instr = "make the dragon look sleepy"
vis = (f"Image 2 is an edited version of image 1. The request was: \"{instr}\". "
       "Is that change clearly visible when you compare image 2 with image 1?")
sat = f"Does this image satisfy this request: \"{instr}\"?"
J = Judge(LOOP_JUDGE)
ask = lambda tag: print(json.dumps({"after": tag, "vis": J.compare(START, C, vis)["raw"]}), flush=True)  # noqa: E731
ask("fresh")
J.locate(C); ask("locate(cand)")
J.yesno(C, sat); ask("yesno(cand)")
J.yesno(START, sat); ask("yesno(start) [edit_precheck]")
J.object_box(START, "plant"); J.compare(START, C, "Is there a plant in image 1 that is missing from image 2?"); ask("object_box+compare")
J.checklist(C, "vbdrgn wingless dragon", "dragon"); ask("checklist")
J.yesno(C, sat); ask("yesno(cand) again, immediately before")
J2 = Judge(LOOP_JUDGE); J2.yesno(C, sat)
print(json.dumps({"after": "new judge, only yesno(cand)", "vis": J2.compare(START, C, vis)["raw"]}), flush=True)

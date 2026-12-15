#!/usr/bin/env python
"""other_change for turns on a context crop (character box + 0.15) instead of the full panel (Codex 2026-12-15).
Labelled trial-4 turn candidates; prints full vs crop answers next to the human label."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from judge import LOOP_JUDGE, Judge  # noqa: E402
print(f"[calib] judge model: {LOOP_JUDGE}", flush=True)  # recorded in the log (Codex 2026-12-15)
from iterate import crop_to  # noqa: E402

H = {json.loads(l)["image"]: json.loads(l) for l in open("notes/figures/loop-trial4-human.jsonl")}
J, rows = Judge(LOOP_JUDGE), []
for log in sorted(Path("runs/loop-trial4").glob("*/loop.jsonl")):
    recs = [json.loads(l) for l in open(log)]
    st = next(r for r in recs if r["event"] == "start")
    for r in recs:
        if r["event"] != "candidate" or r["action"]["kind"] != "face" or r["image"] not in H:
            continue
        b = st["boxes"].get(r["action"]["who"])
        q = ("Image 1 is the original comic panel and image 2 is an edited version. The requested edit was: "
             f"\"{r['instruction']}\". Apart from that requested edit, was any other object added, removed or "
             "clearly changed in image 2?")
        row = {"image": r["image"], "human_good": H[r["image"]]["human_good"], "note": H[r["image"]].get("note", ""),
               "full": r.get("other_change"), "crop": J.compare(crop_to(st["image"], b, .15), crop_to(r["image"], b, .15), q)["answer"]}
        rows.append(row)
        print(json.dumps(row), flush=True)
Path("runs/turn-other-calibration.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))

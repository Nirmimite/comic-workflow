#!/usr/bin/env python
"""Offline removal-aware re-score of Phase 3 character removals (notes/plan-layers-phase3.md "v2" item 3, Codex-reviewed).

The loop cannot accept "remove the <character>": its checks expect both characters, score the removed character's
identity and count the removed character's props as lost objects. This custom scorer reuses the loop's own judge calls
(iterate.Tools with judge.LOOP_JUDGE) and changes only what a removal makes wrong:
  - anatomy flags: checklist for the REMAINING character only; new flags = those not already flagged on the start
  - identity: only the remaining character (same id_drop <= 0.05 limit as the loop)
  - lost objects: same guard, but an object is ignored when its START-image box lies inside the removed character's
    start box (+0.03); an object without a start box stays lost (fail closed)
  - other_change: the loop's question is kept and reported; the verdict is given with and without it
check_ok is taken from the loop record (the judge's own "is the request satisfied" check). Nothing in the loop changes.
  rescore_removals.py            -> runs/layers/phase3/removal-rescore.jsonl + a summary
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.argv = sys.argv[:1]
from iterate import Tools  # noqa: E402
from judge import LOOP_JUDGE  # noqa: E402

SCENES = {"p3": "runs/layers/phase1/compose/plate-flux3__s1__none.png", "s2": "runs/layers/s2/compose/plate-flux3__s1__none.png"}
M = 0.03


def inside(ob, b):
    return bool(ob) and ob[0] >= b[0] - M and ob[1] >= b[1] - M and ob[2] <= b[2] + M and ob[3] <= b[3] + M


def main():
    T = Tools(LOOP_JUDGE)
    out = open(ROOT / "runs/layers/phase3/removal-rescore.jsonl", "w")
    for sc, start in SCENES.items():
        sb, _ = T.boxes(Path(start))
        objs = T.inventory(Path(start))
        for arm in ("layers", "blend"):
            recs = [json.loads(l) for l in open(ROOT / f"runs/layers/phase3/{sc}/{arm}/loop.jsonl")]
            for r in recs:
                if r.get("event") != "candidate" or r["step"] not in (1, 2):
                    continue
                who = r["action"]["who"]
                rem = "dragon" if who == "panda" else "panda"
                base_fl, _ = T.flags(Path(start), [rem])
                fl, _ = T.flags(Path(r["image"]), [rem])
                cb, _ = T.boxes(Path(r["image"]))
                id_drop = T.identity(Path(start), rem, sb.get(rem, {}).get("box")) - \
                    T.identity(Path(r["image"]), rem, cb.get(rem, {}).get("box"))
                g = T.guards(Path(start), Path(r["image"]), r["instruction"], objs, composite=False)
                lost = [o for o in g["lost_objects"] if not inside(T.obj_box.get((str(Path(start)), o)), sb[who]["box"])]
                new_fl = [f for f in fl if f not in base_fl]
                core = r["check_ok"] and not new_fl and id_drop <= 0.05 and not lost
                rec = {"scene": sc, "arm": arm, "image": r["image"], "step": r["step"], "removed": who,
                       "check_ok": r["check_ok"], "new_flags": new_fl, "id_drop_remaining": round(id_drop, 4),
                       "lost_raw": g["lost_objects"], "lost_after_filter": lost, "other_change": g["other_change"],
                       "pass_removal_aware": core and not g["other_change"], "pass_without_other_change": core,
                       "loop_pass": r["pass"], "judge": LOOP_JUDGE}
                out.write(json.dumps(rec) + "\n")
                out.flush()
                print(json.dumps(rec), flush=True)


if __name__ == "__main__":
    main()

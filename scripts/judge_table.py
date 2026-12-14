#!/usr/bin/env python
"""Markdown table of the local-judge bake-off (data/judge/*.summary.json)."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
rows = [json.loads(p.read_text()) for p in sorted((ROOT / "data/judge").glob("*.summary.json"))]
rows.sort(key=lambda r: r.get("peak_gb", 0))
cols = ["model", "s/img", "peak GB", "parse", "false alarm (published)", "catch (cloud-flagged)", "flag (cloud-clean)",
        "human-rej", "eye patches", "spectacles", "wings", "tails", "view", "L/R locate"]
print("| " + " | ".join(cols) + " |\n|" + "---|" * len(cols))
for r in rows:
    a = r["agree_with_cloud"]
    print("| " + " | ".join(str(x) for x in [r["model"].split("/")[-1], r["s_per_image_med"], r["peak_gb"], r["parse_ok"],
          r["false_alarm_rate_published"], r["catch_rate_cloud_flagged"], r["flag_rate_cloud_clean"], r["human_rejected_caught"],
          a["eye_patches"], a["spectacles"], a["dragon_wings"], a["dragon_tails"], a["view_coarse"],
          r["locate_left_right_ok"]]) + " |")

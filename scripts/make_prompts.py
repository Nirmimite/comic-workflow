#!/usr/bin/env python
"""Turn data/coverage.yaml cells into a prompt pack for Nano Banana / Codex / local FLUX.

  make_prompts.py --batch 1      -> data/prompts/batch-01.md (one file, copy-paste friendly)
                                    + data/prompts/batch-01.jsonl (machine-readable, used by intake + local runs)
"""
import argparse
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def build(cell: dict, canon: dict) -> str:
    if cell["char"] == "none":
        who = "No characters at all."
    elif cell["char"] == "duo":
        who = f"Two characters in one scene.\n{canon['panda']}\n{canon['dragon']}"
    else:
        who = canon[cell["char"]]
    lines = [
        "Using the attached reference images only for character identity and art style, draw ONE new "
        "single-panel illustration (not a copy of any reference).",
        f"Characters: {who}",
        f"Shot: {cell['shot']}. View: {cell['view']}.",
        f"Pose/action: {cell['pose']}.",
    ]
    if cell.get("expr") and cell["expr"] != "n/a":
        lines.append(f"Expression: {cell['expr']}.")
    lines += [
        "Setting: simple warm-paper background with only a light hint of a modern office; keep it uncluttered.",
        f"Style: {canon['style']}",
        f"Strict: {canon['forbid']}",
        "Square 1:1 image.",
    ]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", type=int, required=True)
    a = ap.parse_args()
    cov = yaml.safe_load((ROOT / "data/coverage.yaml").read_text())
    canon, refs = cov["canon"], cov["refs"]
    cells = [c for c in cov["cells"] if c.get("batch") == a.batch]
    tag = f"batch-{a.batch:02d}"
    md = [f"# Prompt pack {tag}\n",
          "For each prompt: attach the listed reference images from `data/refs/`, paste the prompt, generate "
          "2-3 variations, and save every image you would keep as `<id>__<n>.png` into "
          "`data/incoming/<source>/` where source is `nano-banana` or `codex`. Reject anything with text, "
          "bubbles, a robe on Dragon, or missing spectacles on Panda before saving.\n"]
    rows = []
    for i, c in enumerate(cells, 1):
        r = refs["panda"][:2] + refs["dragon"][:2] if c["char"] in ("duo", "none") else refs[c["char"]]
        prompt = build(c, canon)
        rows.append({"batch": a.batch, "id": c["id"], "char": c["char"], "refs": r, "prompt": prompt})
        md += [f"## {i:02d}. `{c['id']}`\n", "Attach: " + ", ".join(f"`{x}.png`" for x in r) + "\n",
               "```text", prompt, "```\n"]
    (ROOT / "data/prompts" / f"{tag}.md").write_text("\n".join(md))
    with open(ROOT / "data/prompts" / f"{tag}.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"{len(rows)} prompts -> data/prompts/{tag}.md")


if __name__ == "__main__":
    main()

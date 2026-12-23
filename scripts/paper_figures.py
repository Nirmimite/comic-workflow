#!/usr/bin/env python
"""Figures for the report from the 7-seed sweep (no new generation).

  paper_figures.py      # -> notes/figures/paper-fig-arms.png, paper-fig-deltas.{pdf,png}

1. paper-fig-arms.png: a fixed grid, 4 scenarios x 5 arms at seed 1 (chosen before looking: seed 1 is the first sweep
   seed; scenarios span Dragon rear view, Panda profile, and two two-shots with contact). Not cherry-picked.
2. paper-fig-deltas: paired mean differences with 95% seed-block bootstrap intervals (from notes/figures/paper-seeds.json)
   for the four identity metrics, one panel per metric on a shared x-scale, rows = comparisons (A5 − A4 > 0 means A5 higher). Filled circle = with references, open
   square = without references (shape + colour, so identity is never colour alone). Vertical line at zero.
"""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "notes/figures"
SEED = 1
SCENARIOS = ["e02-dragon-rear-server-rack", "e04-panda-phone-profile", "e08-duo-dragon-left-shoulder-pat",
             "e12-duo-dragon-leans-over-panda"]
ARMS = [("nolora-long-refs", "no LoRA\nlong prompt"), ("nolora-short3-refs", "no LoRA\nshort prompt"),
        ("A4-step0001320-short3-refs", "A4"), ("A5-step0001320-short3-refs", "A5"), ("A6-step0001320-short3-refs", "A6")]


def run_dir(arm):
    d = sorted(ROOT.glob(f"runs/*-paper-{arm}-s7"))
    if len(d) != 1:
        raise SystemExit(f"expected one run for {arm}, got {d}")
    return d[0]


def font(size):
    for f in ("/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf"):
        if Path(f).is_file():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def grid():
    tile, pad, head, side = 360, 8, 70, 0
    W = side + len(ARMS) * (tile + pad) + pad
    H = head + len(SCENARIOS) * (tile + pad) + pad
    im = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(im)
    f = font(22)
    for j, (arm, label) in enumerate(ARMS):
        x = side + pad + j * (tile + pad)
        dr.multiline_text((x + tile // 2, head // 2), label, fill="#191919", font=f, anchor="mm", align="center")
        for i, sc in enumerate(SCENARIOS):
            p = run_dir(arm) / "out" / f"{sc}__s{SEED}.png"
            t = Image.open(p).convert("RGB").resize((tile, tile), Image.LANCZOS)
            im.paste(t, (x, head + pad + i * (tile + pad)))
    out = FIG / "paper-fig-arms.png"
    im.save(out, optimize=True)
    return out


def deltas():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    res = json.loads((FIG / "paper-seeds.json").read_text())
    pairs = {(p["a"], p["b"], p["metric"]): p for p in res["pairs"] if p["seeds_set"] == "all"}
    rows = [("A5 − A4", "A4-{m}", "A5-{m}"), ("A6 − A5", "A5-{m}", "A6-{m}"), ("A6 − A4", "A4-{m}", "A6-{m}")]
    metrics = [("panda_single_margin", "Panda, singles"), ("dragon_single_margin", "Dragon, singles"),
               ("duo_panda_margin", "Panda, two-shots"), ("duo_dragon_margin", "Dragon, two-shots")]
    extra = [("A5 − no LoRA\n(same prompt)", "nolora-short3-refs", "A5-refs")]
    blue, orange, ink, mute = "#257de0", "#f47230", "#191919", "#666666"
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 9, "axes.edgecolor": mute, "axes.labelcolor": ink,
                         "xtick.color": mute, "ytick.color": ink})
    labels = [r[0] for r in rows] + [e[0] for e in extra]
    fig, axes = plt.subplots(1, len(metrics), figsize=(7.2, 2.6), sharey=True, sharex=True)
    for ax, (m, title) in zip(axes, metrics):
        ax.axvline(0, color=mute, lw=0.8, zorder=0)
        ax.grid(axis="x", color="#e5e5e5", lw=0.6, zorder=0)
        for y, (label, a_t, b_t) in enumerate(rows):
            for k, (mode, col, mk, face) in enumerate((("refs", blue, "o", blue), ("norefs", orange, "s", "white"))):
                p = pairs.get((a_t.format(m=mode), b_t.format(m=mode), m))
                if not p:
                    continue
                yy = y + (-0.15 if k == 0 else 0.15)
                ax.plot(p["ci95"], [yy, yy], color=col, lw=1.6, solid_capstyle="round", zorder=2)
                ax.plot(p["delta"], yy, mk, ms=5.5, mfc=face, mec=col, mew=1.6, zorder=3)
        for y, (label, a, b) in enumerate(extra, start=len(rows)):
            p = pairs.get((a, b, m))
            if p:
                ax.plot(p["ci95"], [y - 0.15, y - 0.15], color=blue, lw=1.6, solid_capstyle="round", zorder=2)
                ax.plot(p["delta"], y - 0.15, "o", ms=5.5, mfc=blue, mec=blue, mew=1.6, zorder=3)
        ax.set_title(title, fontsize=9, color=ink)
        ax.tick_params(length=0)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
    axes[0].set_xticks([-0.1, 0, 0.1])
    axes[0].set_xlim(-0.15, 0.12)
    axes[0].set_yticks(range(len(labels)))
    axes[0].set_yticklabels(labels)
    axes[0].invert_yaxis()
    fig.supxlabel("paired difference in DINOv2 identity margin (positive = the first-named arm scores higher)", fontsize=8, color=mute)
    fig.legend(handles=[Line2D([], [], color=blue, marker="o", mfc=blue, lw=1.6, label="with reference images"),
                        Line2D([], [], color=orange, marker="s", mfc="white", mew=1.6, lw=1.6, label="without")],
               loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(0.55, 0.99), fontsize=8)
    fig.tight_layout(rect=(0, 0.02, 1, 0.88))
    out = FIG / "paper-fig-deltas"
    fig.savefig(f"{out}.pdf")
    fig.savefig(f"{out}.png", dpi=200)
    return out


if __name__ == "__main__":
    print(grid())
    print(deltas())

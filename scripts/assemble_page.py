#!/usr/bin/env python
"""Draft 2x2 page from chosen panel images (no balloons/lettering; the real compositor adds those), plus a side-by-side
with the published original.  assemble_page.py OUT_DIR ORIGINAL.png PANEL1.png PANEL2.png PANEL3.png PANEL4.png"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw
out, orig, panels = Path(sys.argv[1]), Image.open(sys.argv[2]).convert("RGB"), sys.argv[3:7]
W, H = orig.size
pw, ph, g = (W - 3 * 12) // 2, (H - 3 * 12 - 40) // 2, 12  # 12 px gutters, 40 px footer like the original
page = Image.new("RGB", (W, H), (236, 231, 222))
for k, p in enumerate(panels):
    im = Image.open(p).convert("RGB").resize((pw, ph), Image.LANCZOS)
    x, y = g + (k % 2) * (pw + g), g + (k // 2) * (ph + g)
    page.paste(im, (x, y))
    ImageDraw.Draw(page).rectangle((x, y, x + pw - 1, y + ph - 1), outline=(40, 40, 40), width=3)
page.save(out / "page-draft.png")
both = Image.new("RGB", (W * 2 + 20, H + 30), "white")
both.paste(orig, (0, 30)); both.paste(page, (W + 20, 30))
d = ImageDraw.Draw(both); d.text((5, 8), "published (ChatGPT)", fill="black"); d.text((W + 25, 8), "local: A5 4B+LoRA+refs / FLUX 3+bbox (no lettering)", fill="black")
both.save(out / "page-vs-original.png")
print(out / "page-draft.png", out / "page-vs-original.png")

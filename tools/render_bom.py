#!/usr/bin/env python3
"""Render main-board.csv as a poster-style PNG.

Setup (once):  python3 -m venv .venv && .venv/bin/pip install pillow
Usage:         .venv/bin/python render_bom.py path/to/main-board.csv [out.png]
"""
import csv
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SRC = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).with_name("main-board.csv"))
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else SRC.with_suffix(".png"))
S = 2  # supersampling: output is 2x the layout size

# Category colours keyed by reference prefix
CATS = {
    "C": ("#4fc3f7", "Capacitor"),
    "R": ("#ffb74d", "Resistor"),
    "D": ("#e57373", "Diode / LED"),
    "U": ("#ba68c8", "IC"),
    "Q": ("#f06292", "Transistor"),
    "J": ("#81c784", "Connector"),
    "SW": ("#fff176", "Switch"),
    "F": ("#ff8a65", "Fuse"),
    "TP": ("#90a4ae", "Test point"),
}

BG, PANEL, GRID, STRIPE = "#0b1a12", "#10261a", "#1d3b2a", "#14291d"
TEXT, DIM, ACCENT = "#e8f5e9", "#7fa58c", "#c8e6c9"
GRAD = ((0x66, 0xBB, 0x6A), (0x26, 0xC6, 0xDA))

FONT_FILE = "/System/Library/Fonts/Menlo.ttc"


def font(size, bold=False):
    try:
        return ImageFont.truetype(FONT_FILE, size * S, index=1 if bold else 0)
    except OSError:
        return ImageFont.truetype("DejaVuSansMono-Bold.ttf" if bold else "DejaVuSansMono.ttf", size * S)


def prefix(ref):
    return re.match(r"[A-Z]+", ref).group(0)


def package(fp):
    name = fp.split(":", 1)[-1]
    name = re.sub(r"_Pad[\dx.]+mm|_HandSolder(ing)?|_\d+Metric|_ThermalVias", "", name, flags=re.I)
    return name.replace("_", " ")


def clip(s, f, max_w):
    """Trim s with an ellipsis so it fits in max_w layout pixels."""
    max_w *= S
    if f.getlength(s) <= max_w:
        return s
    while s and f.getlength(s + "…") > max_w:
        s = s[:-1]
    return s.rstrip() + "…"


def tracked(d, xy, s, f, fill, spacing=3, anchor_right=False):
    """Draw text with letter-spacing (layout px)."""
    sp = spacing * S
    width = sum(f.getlength(c) for c in s) + sp * (len(s) - 1)
    x, y = xy[0] * S, xy[1] * S
    if anchor_right:
        x -= width
    for c in s:
        d.text((x, y), c, font=f, fill=fill, anchor="ls")
        x += f.getlength(c) + sp


rows = list(csv.DictReader(SRC.open(newline="")))
total = sum(len(r["Reference"].split(",")) for r in rows)

W, ROW_H, TOP, PAD = 1720, 44, 210, 60
H = TOP + ROW_H * (len(rows) + 1) + 100
# (x, header, max width in layout px)
COLS = [(PAD + 30, "REF", 290), (PAD + 330, "VALUE", 300), (PAD + 650, "PACKAGE", 370), (PAD + 1040, "DESCRIPTION", W - 2 * PAD - 1060)]

img = Image.new("RGB", (W * S, H * S), BG)
d = ImageDraw.Draw(img)

# Background grid
for gx in range(0, W, 40):
    d.line([(gx * S, 0), (gx * S, H * S)], fill="#11241a", width=S)
for gy in range(0, H, 40):
    d.line([(0, gy * S), (W * S, gy * S)], fill="#11241a", width=S)

# Header: gradient title
title_f = font(54, bold=True)
title = "AETHER-NODE · CIRRUS"
mask = Image.new("L", img.size, 0)
tracked(ImageDraw.Draw(mask), (PAD, 95), title, title_f, 255, spacing=4)
grad = Image.new("RGB", img.size)
gd = ImageDraw.Draw(grad)
x0, x1 = PAD * S, (PAD + 820) * S
for x in range(x0, x1):
    t = (x - x0) / (x1 - x0)
    gd.line([(x, 0), (x, H * S)], fill=tuple(int(a + (b - a) * t) for a, b in zip(*GRAD)))
img.paste(grad, (0, 0), mask)

sub_f = font(22)
tracked(d, (PAD, 140), "MAIN BOARD — BILL OF MATERIALS", sub_f, DIM)
d.text(((W - PAD) * S, 95 * S), str(total), font=title_f, fill=TEXT, anchor="rs")
tracked(d, (W - PAD, 140), f"PARTS · {len(rows)} LINES", sub_f, DIM, anchor_right=True)

# Table panel
panel_h = ROW_H * (len(rows) + 1) + 20
d.rounded_rectangle([PAD * S, (TOP - 40) * S, (W - PAD) * S, (TOP - 40 + panel_h) * S],
                    radius=14 * S, fill=PANEL, outline=GRID, width=2 * S)

hdr_f = font(16)
for x, label, _ in COLS:
    tracked(d, (x, TOP), label, hdr_f, DIM)
d.line([((PAD + 20) * S, (TOP + 14) * S), ((W - PAD - 20) * S, (TOP + 14) * S)], fill=GRID, width=2 * S)

cell_f, bold_f = font(18), font(18, bold=True)
for i, r in enumerate(rows):
    y = TOP + ROW_H * (i + 1)
    colour = CATS.get(prefix(r["Reference"]), ("#ffffff", ""))[0]
    if i % 2:
        d.rectangle([(PAD + 10) * S, (y - 29) * S, (W - PAD - 10) * S, (y + 15) * S], fill=STRIPE)
    cx, cy, rad = (PAD + 14) * S, (y - 6) * S, 6 * S
    d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=colour)
    vals = [r["Reference"].replace(",", " "), r["Value"], package(r["Footprint"]), r["Description"]]
    styles = [(bold_f, colour), (bold_f, TEXT), (cell_f, ACCENT), (cell_f, DIM)]
    for (x, _, max_w), v, (f, fill) in zip(COLS, vals, styles):
        d.text((x * S, y * S), clip(v, f, max_w), font=f, fill=fill, anchor="ls")

# Legend
leg_f = font(16)
used = {prefix(r["Reference"]) for r in rows}
x, y = PAD + 10, H - 35
for key, (colour, name) in CATS.items():
    if key not in used:
        continue
    cx, cy, rad = (x + 6) * S, (y - 6) * S, 6 * S
    d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=colour)
    d.text(((x + 20) * S, y * S), name, font=leg_f, fill=DIM, anchor="ls")
    x += 20 + leg_f.getlength(name) / S + 32

img.save(OUT)
print(f"wrote {OUT} ({img.width}x{img.height})")

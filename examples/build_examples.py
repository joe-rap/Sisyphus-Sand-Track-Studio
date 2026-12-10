#!/usr/bin/env python3
"""Rebuild the generic example set (sources are drawn here, so the repo has no outside art).

python examples/build_examples.py      -> examples/src/*.png, examples/out/*, examples/gallery.png
Also serves as the regression test: exits non-zero if any example fails its checks.
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, OUT = os.path.join(HERE, "src"), os.path.join(HERE, "out")
MAKE = os.path.join(HERE, "..", "scripts", "make_track.py")
os.makedirs(SRC, exist_ok=True); os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(3)


def line_art(path):
    """Black-on-white ink: crescent moon over hatched hills (tests trace + hatch)."""
    W = 1200; im = Image.new("L", (W, W), 255); d = ImageDraw.Draw(im)
    d.ellipse((700, 160, 980, 440), outline=0, width=9)
    d.ellipse((760, 130, 1020, 400), fill=255)
    for k, (x0, peak, x1, base) in enumerate([(60, 420, 620, 900), (380, 560, 1140, 900)]):
        pts = [(x0, base), ((x0 + x1) // 2, peak), (x1, base)]
        d.line(pts, fill=0, width=8)
        for t in np.linspace(0.08, 0.92, 26):            # hatching on the lit flank
            px = x0 + (pts[1][0] - x0) * t; py = base + (peak - base) * t
            d.line((px, py, px + 26, py + 34), fill=0, width=6)
    d.line((40, 930, 1160, 930), fill=0, width=7)
    for _ in range(14):
        x, y = rng.integers(60, 1140), rng.integers(60, 360)
        d.ellipse((x, y, x + 7, y + 7), fill=0)        # stars: removed as specks
    im.save(path)


def yin_yang(path):
    """Solid tonal shapes (tests spiral)."""
    W = 1200; im = Image.new("L", (W, W), 0); d = ImageDraw.Draw(im)
    c, R = W // 2, 540
    d.ellipse((c - R, c - R, c + R, c + R), fill=255)
    d.pieslice((c - R, c - R, c + R, c + R), 90, 270, fill=0)
    d.ellipse((c - R // 2, c - R, c + R // 2, c), fill=255)
    d.ellipse((c - R // 2, c, c + R // 2, c + R), fill=0)
    d.ellipse((c - 70, c - R // 2 - 70, c + 70, c - R // 2 + 70), fill=0)
    d.ellipse((c - 70, c + R // 2 - 70, c + 70, c + R // 2 + 70), fill=255)
    im.save(path)


def portal(path):
    """Irregular silhouette (tests rings)."""
    W = 1200; im = Image.new("L", (W, W), 0); d = ImageDraw.Draw(im)
    a = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    r = 430 + sum(rng.uniform(15, 45) * np.sin(f * a + rng.uniform(0, 6)) for f in (2, 3, 5, 9))
    pts = [(600 + rr * math.sin(t) * 0.92, 620 - rr * math.cos(t)) for t, rr in zip(a, r)]
    d.polygon(pts, fill=255)
    im.save(path)


def crescent(path):
    """Solid silhouette, two islands: crescent moon + star (tests fill + badge)."""
    W = 1000; im = Image.new("L", (W, W), 0); d = ImageDraw.Draw(im)
    d.ellipse((150, 150, 850, 850), fill=255); d.ellipse((330, 90, 990, 750), fill=0)
    d.polygon([(760 + (110 if i % 2 == 0 else 45) * math.sin(i * math.pi / 5),
                640 - (110 if i % 2 == 0 else 45) * math.cos(i * math.pi / 5)) for i in range(10)], fill=255)
    im.save(path)


SOURCES = {"moon_hills.png": line_art, "yin_yang.png": yin_yang, "portal.png": portal, "crescent.png": crescent}
JOBS = [
    ("moon_hills", ["--image", "src/moon_hills.png", "--method", "trace"]),
    ("yin_yang", ["--image", "src/yin_yang.png", "--method", "spiral"]),
    ("portal", ["--image", "src/portal.png", "--method", "rings"]),
    ("rose_7", ["--pattern", "rose", "--k", "7"]),
    ("spirograph_5_3", ["--pattern", "spirograph", "--R", "5", "--r", "3", "--d", "5"]),
    ("wave_spiral", ["--pattern", "wave_spiral", "--k", "7"]),
    ("text_sisyphus", ["--text", "SISYPHUS"]),
    ("text_two_lines", ["--text", "HAPPY\\nBIRTHDAY!"]),
    ("crescent_fill", ["--image", "src/crescent.png", "--method", "fill"]),
    ("badge_movie_night", ["--image", "src/crescent.png", "--centre-style", "fill",
                           "--ring-top", "STARLIGHT CINEMA", "--ring-bottom", "MOVIE NIGHT!"]),
]


def main():
    os.chdir(HERE)
    for n, fn in SOURCES.items():
        fn(os.path.join(SRC, n))
    fails, reps = 0, []
    for name, args in JOBS:
        res = subprocess.run([sys.executable, MAKE, *args, "--name", name, "--out", "out", "--texture", "bold", "--fill-style", "wavy"],
                             capture_output=True, text=True)
        rep = json.load(open(os.path.join(OUT, name + "_report.json")))
        reps.append(rep)
        status = "PASS" if rep["ok"] and res.returncode == 0 else "FAIL"
        fails += status == "FAIL"
        print(f"{status}  {name:16s} {rep['type']:5s} {rep['points']:6,d} pts  {rep['estimate'].split(': ')[-1]}")
    T, cols = 360, 4
    rows_ = math.ceil(len(reps) / cols)
    g = Image.new("RGB", (cols * T, rows_ * T), "#14120e")
    for i, rep in enumerate(reps):
        im = Image.open(os.path.join(OUT, rep["name"] + "_preview.png")).resize((T, T), Image.LANCZOS)
        g.paste(im, ((i % cols) * T, (i // cols) * T))
    g.save(os.path.join(HERE, "gallery.png"))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Orientation test: find out which way your table draws.

Builds one short track (about 7 minutes at ~27% speed): an arrow pointing to the top of
the picture and the word UP, with NO rotation applied.

  python orientation_test.py [--settings settings.json] [--out out]

1. Upload it, tick **Force Orientation** in the track's settings, and play it after an Erase.
2. From your main seat, see where the arrow points and set `view_rotation_deg`:
     away from you -> 0      toward you -> 180
     to your right -> 270    to your left -> 90
Re-run it if the table is ever moved or turned.
"""
import argparse
import math

import numpy as np

import lettering as L
import sandtrack as st


def build():
    R = st.SET["sand_radius_mm"]
    yb = -0.35 * R
    xe = math.sqrt(R ** 2 - yb ** 2)
    t = np.linspace(0, 2 * np.pi, 4400)
    rim = np.column_stack([np.sin(t), np.cos(t)]) * R
    base = np.array([(-xe, yb), (xe, yb)])
    polys = [np.array([(0, yb), (0, 0.72 * R)]),                                  # shaft
             np.array([(-0.22 * R, 0.48 * R), (0, 0.72 * R), (0.22 * R, 0.48 * R)]),  # head
             np.array([(0, yb), (0, -R)])]                                        # stem to the rim
    cap = 0.23 * R
    u = cap / L.CAP_UNITS
    ss, _ = L.strokes("UP", u, 0.25, "rail")
    for s in ss:
        polys.append(np.column_stack([0.2 * R + s[:, 0] * u, yb + s[:, 1] * u]))
    start = np.array([-xe, yb]) / R
    return L.walk([p / R for p in polys] + [rim / R], [base / R], start, end="far")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--settings", default=None)
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    if a.settings:
        st.SET.update(st.load_settings(a.settings))
    st.SET["view_rotation_deg"] = 0                    # the point of the test: nothing is turned
    xy, bridges = build()
    rep = st.finish("orientation_test", xy, a.out, tol_mm=0.2,
                    meta={"method": "orientation test (no rotation)", "connectors_mm": bridges})
    print(st.output_block(rep))
    print("Tick Force Orientation, play it after an Erase, and note where the arrow points from your seat:")
    print("away from you -> view_rotation_deg 0 · toward you -> 180 · to your right -> 270 · to your left -> 90")

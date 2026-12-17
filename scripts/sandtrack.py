"""sandtrack: build, check, preview, time and export Sisyphus .thr tracks.

Sisyphus-Sand-Track-Studio, MIT License, (c) 2026 Joe Rap (github.com/joe-rap)

Coordinates: designs are (x, y) in the unit disk, y up, centre (0, 0), rim r = 1.
Polar convention matches Sandify's exporter: theta = atan2(x, y) (0 = "up" on the
table, clockwise positive), continuous/unwrapped; rho = r. The table moves theta and
rho linearly between consecutive points, so every segment is a small Archimedean
spiral. The simplifier keeps exactly the points needed for that motion to stay within
`tol_mm` of the intended cartesian path.

This module only reads/writes local files. It makes no network calls.
"""
from __future__ import annotations
import json
import math
import os

import numpy as np

# ------------------------------------------------------------------ settings
DEFAULTS = {
    # 36" Sisyphus Metal / Hardwood Coffee Table: 27.25" visible sand -> 346 mm radius
    "sand_radius_mm": 346.0,
    "groove_mm": 4.7,             # spacing of the Erase grooves (measured from a ruler photo, 36" table)
    "lag_mm": 5.0,                # how far the ball trails its magnet (estimated from photos of lettering)
    "line_mm": 12.0,              # width of the trough one pass of the ball leaves (measured, ~ball width)
    "address": "http://sisyphus.local",
    "erase_time": "55:37",        # stopwatch time of the factory Erase at YOUR speed
    "speed_label": "",           # optional, e.g. "~27%"
    "texture": "ask",            # ask | bold | fine
    "fill": "ask",               # ask | wavy | straight (solid fills)
    "view_rotation_deg": 0,      # turn every track clockwise by this much so its bottom faces where you sit
}


def load_settings(path=None):
    s = dict(DEFAULTS)
    cands = [path] if path else []
    here = os.path.dirname(os.path.abspath(__file__))
    cands += [os.path.join(here, "..", "settings.json"), os.path.join(os.getcwd(), "settings.json")]
    for p in cands:
        if p and os.path.exists(p):
            with open(p) as f:
                s.update({k: v for k, v in json.load(f).items() if v not in (None, "")})
            break
    return s


SET = load_settings()


def configure(**kw):
    """Override settings at runtime (e.g. configure(address=..., erase_time=...))."""
    SET.update({k: v for k, v in kw.items() if v not in (None, "")})


def mm(v):
    """millimetres on the table -> unit-disk units"""
    return v / SET["sand_radius_mm"]


def parse_time(t):
    """'55:37', '1:02:17' or seconds -> seconds"""
    if isinstance(t, (int, float)):
        return float(t)
    parts = [float(p) for p in str(t).strip().split(":")]
    sec = 0.0
    for p in parts:
        sec = sec * 60 + p
    return sec


def hms(sec):
    sec = int(round(sec))
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


# ------------------------------------------------------------------ geometry
def densify(xy, step):
    """Resample a polyline so no segment is longer than `step` (unit-disk units)."""
    xy = np.asarray(xy, float)
    if len(xy) < 2:
        return xy
    d = np.diff(xy, axis=0)
    L = np.hypot(d[:, 0], d[:, 1])
    n = np.maximum(1, np.ceil(L / step).astype(int))
    out = [xy[:1]]
    for k in range(len(d)):
        t = (np.arange(1, n[k] + 1) / n[k])[:, None]
        out.append(xy[k] + t * d[k])
    return np.vstack(out)


def to_polar(xy):
    xy = np.asarray(xy, float)
    r = np.hypot(xy[:, 0], xy[:, 1])
    raw = np.arctan2(xy[:, 0], xy[:, 1])
    small = r < 1e-9
    if small.any() and (~small).any():       # angle is undefined at the centre
        idx = np.where(~small)[0]
        for i in np.where(small)[0]:
            raw[i] = raw[idx[np.argmin(np.abs(idx - i))]]
    return np.unwrap(raw), r


def polar_to_xy(th, r):
    return np.column_stack([r * np.sin(th), r * np.cos(th)])


def rotate(xy, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    xy = np.asarray(xy, float)
    return np.column_stack([c * xy[:, 0] + s * xy[:, 1], -s * xy[:, 0] + c * xy[:, 1]])  # clockwise


def machine_path(th, r, step=None):
    """Densely sample the motion the table actually makes for a thr sequence."""
    step = step or mm(0.75)
    pts = [polar_to_xy(th[:1], r[:1])]
    for k in range(len(th) - 1):
        dth, dr = th[k + 1] - th[k], r[k + 1] - r[k]
        L = math.hypot(dth * max(r[k], r[k + 1]), dr)
        n = max(1, int(math.ceil(L / step)))
        t = np.arange(1, n + 1) / n
        pts.append(polar_to_xy(th[k] + t * dth, r[k] + t * dr))
    return np.vstack(pts)


def _seg_err(P, th, r, i, j):
    if j <= i + 1:
        return 0.0
    mid = P[i + 1:j]
    L = abs(th[j] - th[i]) * max(r[i], r[j]) + abs(r[j] - r[i])
    m = int(min(4000, max(24, 3 * (j - i), L / mm(0.25))))
    t = np.linspace(0, 1, m)
    C = polar_to_xy(th[i] + t * (th[j] - th[i]), r[i] + t * (r[j] - r[i]))
    d2 = ((mid[:, None, :] - C[None, :, :]) ** 2).sum(-1).min(1)
    return math.sqrt(d2.max())


def simplify_polar(xy, tol_mm=0.5, max_span=3000):
    """Greedy simplification aware of the table's spiral interpolation."""
    P = np.asarray(xy, float)
    th, r = to_polar(P)
    tol = mm(tol_mm)
    keep, i, N = [0], 0, len(P)
    while i < N - 1:
        jmax = min(N - 1, i + max_span)
        s = 1
        while i + 2 * s <= jmax and _seg_err(P, th, r, i, i + 2 * s) <= tol:
            s *= 2
        lo, hi = i + s, min(i + 2 * s, jmax)
        if _seg_err(P, th, r, i, hi) <= tol:
            lo = hi
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if _seg_err(P, th, r, i, mid) <= tol:
                lo = mid
            else:
                hi = mid
        keep.append(lo)
        i = lo
    keep = np.array(keep)
    return th[keep], r[keep]


# ------------------------------------------------------------------ run time
# Calibrated with a STOPWATCH on a 36" Metal Coffee Table (slider ~27%, Dec 2026):
#   factory Erase (471.2227 rad, 1 rho) = 55:37  -> rotation 0.14119 rad/s
#   a ripple-heavy 3,653-point track    = 46:32  -> radial   0.02145 rho/s (~7.4 mm/s)
# The Sisyphus app's own timer over-states in/out-heavy tracks by up to ~2.4x.
# Speed is expressed as the user's Erase time; both axes are assumed to scale with it
# (verified for rotation; assumed for radial motion).
ERASE_THETA = 471.2227
CAL = {"erase_s": 3337.45, "omega": 0.14119, "v_rho": 0.02145}


def estimate_seconds(th, r, erase_time=None):
    erase_s = parse_time(erase_time or SET["erase_time"])
    k = CAL["erase_s"] / erase_s
    dth, dr = np.abs(np.diff(th)), np.abs(np.diff(r))
    return float(np.maximum(dth / (CAL["omega"] * k), dr / (CAL["v_rho"] * k)).sum())


def estimate_line(th, r, erase_time=None):
    et = erase_time or SET["erase_time"]
    lab = f"{SET['speed_label']} speed, " if SET.get("speed_label") else "your speed, "
    return f"Estimated time on {lab}Erase = {et}: {hms(estimate_seconds(th, r, et))}"


# ------------------------------------------------------------------ export
def write_thr(path, th, r, header=()):
    r = np.clip(r, 0.0, 1.0)
    lines = [f"# {h}" for h in header]
    lines += [f"{a:.5f} {b:.5f}" for a, b in zip(th, r)]
    txt = "\n".join(lines) + "\n"
    with open(path, "w") as f:
        f.write(txt)
    return len(txt.encode())


def read_thr(path):
    th, r = [], []
    with open(path) as f:
        for ln in f:
            ln = ln.strip()
            if not ln or ln.startswith("#"):
                continue
            a, b = ln.split()[:2]
            th.append(float(a)); r.append(float(b))
    return np.array(th), np.array(r)


def write_svg(path, xy, size=1000):
    """Square SVG of the path (circle = table rim). Imports cleanly into sandify.org."""
    xy = np.asarray(xy, float)
    h = size / 2
    pts = " ".join(f"{h + x * h:.2f},{h - y * h:.2f}" for x, y in xy)
    with open(path, "w") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
                f'viewBox="0 0 {size} {size}">\n'
                f'<circle cx="{h}" cy="{h}" r="{h}" fill="none" stroke="#ccc" stroke-width="1"/>\n'
                f'<polyline fill="none" stroke="black" stroke-width="1" points="{pts}"/>\n</svg>\n')


# ------------------------------------------------------------------ checks
THR_LINE = __import__("re").compile(r"^[0-9.e-]+\s+[0-9.e-]+")   # what the table firmware keeps


def validate(th, r, design_xy=None, max_points=25000, thr_path=None):
    rep = {"points": int(len(th)), "start_rho": float(r[0]), "end_rho": float(r[-1])}
    rep["type"] = f"{int(round(r[0]))}->{int(round(r[-1]))}"
    rep["endpoints_ok"] = bool(r[0] in (0.0, 1.0) and r[-1] in (0.0, 1.0))
    rep["rho_in_range"] = bool(r.min() >= 0 and r.max() <= 1.0)
    rep["points_ok"] = rep["points"] <= max_points
    mp = machine_path(th, r)
    seg = np.diff(mp, axis=0)
    rep["path_length_m"] = round(float(np.hypot(seg[:, 0], seg[:, 1]).sum()) * SET["sand_radius_mm"] / 1000, 1)
    if design_xy is not None:
        from scipy.spatial import cKDTree
        d, _ = cKDTree(mp).query(np.asarray(design_xy)[::3])
        rep["max_dev_mm"] = round(float(d.max()) * SET["sand_radius_mm"], 2)
    if thr_path:
        bad = 0
        with open(thr_path) as f:
            for ln in f:
                if ln.startswith("#") or not ln.strip():
                    continue
                if not THR_LINE.match(ln) or ln != ln.lstrip() or "+" in ln:
                    bad += 1
        rep["unparseable_lines"] = bad
    rep["ok"] = rep["endpoints_ok"] and rep["rho_in_range"] and rep["points_ok"] and not rep.get("unparseable_lines")
    return rep


# ------------------------------------------------------------------ preview
def preview(path, th, r, title=None, px=1400, ball_smooth_mm=1.5, erase=True):
    """Approximate the finished sand, calibrated against photos of a real 36" table:
    a fresh Erase leaves fine concentric grooves ~groove_mm apart, and every pass of the
    ball cuts a trough ~line_mm wide (about the ball's width) with a bright ridge on each
    side, wiping what was under it. The ball trails its magnet by ~lag_mm, like a weight
    on a short string, so corners are cut and a short out-and-back stroke is barely drawn:
    a T bar 12 mm either side of its stem disappears, as it did in sand. Lines show at full strength whichever way they run
    (a ring is as visible as a spoke). Passes closer together than line_mm overlap, which
    is why tight rows read as fine stripes. This is a model, not a photograph."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    from matplotlib.patches import Circle
    from scipy.ndimage import gaussian_filter1d
    mp = machine_path(th, r, step=mm(0.5))
    lag = mm(SET.get("lag_mm", 5.0))
    if lag > 0:                                   # the ball follows its magnet like a weight on a short string
        b = mp[0].copy()
        out = np.empty_like(mp)
        for i in range(len(mp)):
            v = mp[i] - b
            d = math.hypot(v[0], v[1])
            if d > lag:
                b = mp[i] - v * (lag / d)
            out[i] = b
        mp = out
    if ball_smooth_mm:
        sig = ball_smooth_mm / 0.5
        mp = np.column_stack([gaussian_filter1d(mp[:, 0], sig, mode="nearest"),
                              gaussian_filter1d(mp[:, 1], sig, mode="nearest")])
    dpi = 200
    fig = plt.figure(figsize=(px / dpi, px / dpi), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(-1.04, 1.04); ax.set_ylim(-1.04, 1.04); ax.set_aspect("equal"); ax.axis("off")
    fig.patch.set_facecolor("#1a1712")
    disc = Circle((0, 0), 1.0, color="#b9a987", zorder=0)
    ax.add_patch(disc)
    pt = (px / 2.08) * 72 / dpi / SET["sand_radius_mm"]          # points per mm
    if erase:
        turns = 1.0 / mm(SET["groove_mm"])
        u = np.linspace(0, 1, int(turns * 360))
        ln, = ax.plot(u * np.sin(2 * np.pi * turns * u), u * np.cos(2 * np.pi * turns * u), color="#e6dabd",
                      lw=0.5 * SET["groove_mm"] * pt, solid_capstyle="round", zorder=0.5)
        ln.set_clip_path(disc)
    w = SET.get("line_mm", 12.0)
    n = 16                                                        # ~8 mm pieces, drawn in path order
    segs, cols, lws = [], [], []
    for i in range(0, len(mp) - 1, n):
        segs += [mp[i:i + n + 1], mp[max(i - 3, 0):i + n + 1]]   # ridge, then trough (overlapping the seam)
        cols += ["#efe5cd", "#a39069"]; lws += [w * pt, (w - 3.0) * pt]
    lc = LineCollection(segs, colors=cols, linewidths=lws, capstyle="butt", joinstyle="round", zorder=2)
    lc.set_clip_path(disc)
    ax.add_collection(lc)
    ax.add_patch(Circle((0, 0), 1.0, fill=False, ec="#3b3126", lw=3, zorder=4))
    if title:
        ax.text(0, -1.025, title, ha="center", va="top", color="#cbbd9f", fontsize=8)
    fig.savefig(path, dpi=dpi, facecolor=fig.get_facecolor())
    plt.close(fig)


# ------------------------------------------------------------------ finish
def snap_endpoints(xy):
    """Force exact rho 0/1 at both ends (the table requires it)."""
    xy = np.array(xy, float)
    for k in (0, -1):
        rr = math.hypot(*xy[k])
        if rr < 0.5:
            xy[k] = (0.0, 0.0)
        else:
            xy[k] = xy[k] / rr
    return xy


def finish(name, design_xy, outdir, rotate_deg=0.0, tol_mm=0.5, header=(), meta=None):
    """Rotate, simplify, export (.thr/.svg/preview/report), validate and time a design.
    Returns the report dict (also written to <name>_report.json)."""
    os.makedirs(outdir, exist_ok=True)
    xy = np.asarray(design_xy, float)
    view = float(SET.get("view_rotation_deg", 0) or 0)     # the table's standing orientation
    if rotate_deg or view:
        xy = rotate(xy, rotate_deg + view)
    xy = snap_endpoints(xy)
    rr = np.hypot(xy[:, 0], xy[:, 1])
    over = rr > 1
    xy[over] /= rr[over][:, None]                      # never past the rim
    dense = densify(xy, mm(0.5))
    th, r = simplify_polar(dense, tol_mm=tol_mm)
    r = np.clip(r, 0, 1)
    r[0], r[-1] = round(r[0]), round(r[-1])
    est = estimate_line(th, r)
    base = os.path.join(outdir, name)
    size = write_thr(base + ".thr", th, r,
                     [name, *header, est, "Sisyphus-Sand-Track-Studio (MIT) github.com/joe-rap"])
    write_svg(base + ".svg", polar_to_xy(th, r))
    preview(base + "_preview.png", th - math.radians(view), r)   # shown as seen from the viewing side
    rep = validate(th, r, dense, thr_path=base + ".thr")
    rep.update({"name": name, "file_kb": round(size / 1024, 1), "estimate": est,
                "estimate_s": round(estimate_seconds(th, r)), "address": SET["address"],
                "view_rotation_deg": view})
    if meta:
        rep.update(meta)
    with open(base + "_report.json", "w") as f:
        json.dump(rep, f, indent=1)
    return rep


def output_block(rep):
    """The fixed ending every track delivery uses (markdown)."""
    a = SET["address"].rstrip("/")
    start = "rim" if rep["type"].startswith("1") else "centre"
    end = "rim" if rep["type"].endswith("1") else "centre"
    return "\n".join([
        f"**{rep['estimate']}** (±6%; the app's own timer may show much longer)",
        f"Track: {start} → {end} · {rep['points']:,} points · {rep['file_kb']} KB · run an Erase first",
        f"Upload: [{a}]({a}) → Settings → Advanced → Upload → wait for the thumbnail → Save → in the track's settings tick **Force Orientation**",
    ])

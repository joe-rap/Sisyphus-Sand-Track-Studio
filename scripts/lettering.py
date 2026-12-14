"""lettering: legible text and badge layouts for Sisyphus sand tables.

Sisyphus-Sand-Track-Studio, MIT License, (c) 2026 Joe Rap (github.com/joe-rap)

Text is drawn with a single-stroke plotter font (Hershey "futural"): every letter is the
clean line a pen plotter would draw, so the ball writes it exactly once. Everything here
is built in vector (no rasterising): the letter strokes and their guide rails are sampled
every 0.5 mm, welded where they touch, and walked as one continuous path that retraces
drawn lines instead of adding new ones. (Treating the lettering as a graph and walking it
with little retracing follows the approach of Sandify's FancyText shape; Sandify is MIT.)

  text_track(text)            straight text (multi-line), sized and wrapped for legibility
  ring_tour(top, bottom)      curved text on two guide rings
  fill_rows(polygons)         solid fill of silhouettes with back-and-forth rows
  mask_polygons(ink, frame)   outlines of a mask as table-space polygons
  badge(centre_xy, ring)      centre design + text ring in one track, joined by
                              erase-style spirals (no connector lines)

Calibrated on a sand test (36" table): one pass of the ball leaves a trough ~12 mm wide,
and a line shows at full strength whichever way it runs, so the guide rails are visible
parts of the design and letters can stand directly on them.
  * cap height >= 35 mm (warning), < 30 mm fails the check
  * >= 14 mm clear between letter tops and any other line
  * dots (! ? i : ; .) are small loops the ball turns into a round pit
  * the same letter spacing on every line; top ring text spans <= 170 degrees
This module only reads/writes local data. It makes no network calls.
"""
from __future__ import annotations

import math

import cv2
import numpy as np

import sandtrack as st
import methods as M

FONT = "futural"
CAP_UNITS = 21.0            # Hershey cap height (y from -12 to 9)
MIN_CAP_MM = 35.0           # warn below
FAIL_CAP_MM = 30.0          # fail below
CLEAR_MM = 14.0             # letter tops <-> the other guide rail
LIFT_MM = 11.0              # "rail" style: bottom of L, E, Z ... raised so it is not lost in the rail
STILT_MM = 12.0             # "stilts" style: every letter stands this far above the rail on one stem
DOT_MM = 3.5                # dot loop radius (the 12 mm trough makes it a ~19 mm round pit)
TRACK = 0.12                # extra letter spacing, fraction of cap height, all lines
STEP_MM = 0.5               # sampling of every stroke
WELD_MM = 0.6               # strokes closer than this are joined
_HF = None

LAG_MM = 5.0                # the ball trails its magnet by about this much (estimated from sand photos)
ARM_MM = 18.0               # a side stroke must reach this far from its stem's centre to read

# Seen in sand: the ball is dragged by a magnet and trails it by a few mm, and its trough is
# ~12 mm wide. A short dead-end side stroke (a T bar 12 mm either side of the stem) is
# never really drawn: the ball barely leaves the stem and the letter reads as "I".
# So (1) every free stroke end is extended by LAG_MM, and (2) these letters get arms that
# reach at least ARM_MM from the stem. a = ARM_MM in font units.
ARMS = {
    "T": lambda g, a: [[(max(a, 7), 21), (max(a, 7), 0)], [(0, 21), (2 * max(a, 7), 21)]],
    "E": lambda g, a: [[(0, 21), (0, 0)], [(0, 21), (max(a, 13), 21)], [(0, 11), (max(a - 2, 9), 11)], [(0, 0), (max(a, 13), 0)]],
    "F": lambda g, a: [[(0, 21), (0, 0)], [(0, 21), (max(a, 13), 21)], [(0, 11), (max(a - 2, 9), 11)]],
    "G": lambda g, a: [np.vstack([g[0][:-2], [(15, 5), (15, 10)]]), [(15, 10), (15 - min(max(0.7 * a, 5), 8.5), 10)]],
    "L": lambda g, a: [[(0, 21), (0, 0)], [(0, 0), (max(a, 12), 0)]],
    "Q": lambda g, a: [g[0], [(8, 6), (18, -4)]],
}


def _font():
    global _HF
    if _HF is None:
        try:
            from HersheyFonts import HersheyFonts
        except ImportError as e:            # pragma: no cover
            raise SystemExit("Missing dependency: pip install Hershey-Fonts") from e
        _HF = HersheyFonts()
        _HF.load_default_font(FONT)
    return _HF


def _circle(cx, cy, r, n=40, start=math.pi / 2):
    t = start + np.linspace(0, 2 * np.pi, n + 1)
    return np.column_stack([cx + r * np.cos(t), cy + r * np.sin(t)])


def strokes(text, u_mm, track=TRACK, style="rail"):
    """Lay out one line. Returns (polylines, width) in font units: y up, baseline 0, cap
    height 21. u_mm = millimetres per font unit (needed to size dots for the ball).

    style "rail":   letters stand directly on the guide rail (plain print). Only a letter
                    whose bottom stroke would lie on the rail and vanish (L E Z D B 2) has
                    its bottom raised LIFT_MM on a short stem; its cap line stays put.
    style "stilts": every letter keeps its full shape and stands STILT_MM above the rail
                    on one short stem at its lowest point (nothing depends on the rail
                    being visible)."""
    hf = _font()
    rd = max(DOT_MM, 0.06 * CAP_UNITS * u_mm) / u_mm           # dot radius, units
    stilt = STILT_MM / u_mm if style == "stilts" else 0.0
    lift = LIFT_MM / u_mm
    out, x = [], 0.0
    for ch in text:
        if ch == " ":
            x += 9.0 + track * CAP_UNITS
            continue
        raw = [np.array(s, float) for s in hf.strokes_for_text(ch)]
        raw = [np.column_stack([s[:, 0], 9 - s[:, 1]]) for s in raw if len(s) > 1]
        if not raw:
            continue
        x0 = min(s[:, 0].min() for s in raw)
        wide = 1.35 if ch in "WMwm" else 1.0          # four strokes side by side need room for a 12 mm trough each
        raw = [(s - [x0, 0]) * [wide, 1] for s in raw]
        if ch in ARMS:                                # short arms redrawn long enough to survive the ball
            raw = [np.array(p, float) for p in ARMS[ch](raw, ARM_MM / u_mm)]
        raw = _extend_free_ends(raw, LAG_MM / u_mm)
        lines = [s for s in raw if (s.max(0) - s.min(0)).max() > 3.0]
        dots = [s.mean(0) for s in raw if (s.max(0) - s.min(0)).max() <= 3.0]
        g = []
        if ch == "!":
            # fat wedge from the cap line, thin neck, round dot: reads as "!" not "I" or "/"
            w = max(4.0 / u_mm, 0.07 * CAP_UNITS)
            c = max(w, rd)
            g = [np.array([[c - w, 21], [c + w, 21], [c, 8.0], [c - w, 21]]),
                 np.array([[c, 8.0], [c, 2 * rd]]), _circle(c, rd, rd)]
        elif ch in ",;":
            c = rd
            g = [_circle(c, rd, rd, start=-math.pi / 2),
                 np.array([[c, 0.0], [c - 0.2 * rd, -0.9 * rd], [c - 0.9 * rd, -1.7 * rd]])]
            if ch == ";":
                g.append(_circle(c, 13.0, rd))
        else:
            if dots:
                shift = max(0.0, rd - min(d[0] for d in dots))
                lines = [s + [shift, 0] for s in lines]
                for d in dots:
                    cy = rd if d[1] < 4 else d[1]
                    g.append(_circle(d[0] + shift, cy, rd, start=-math.pi / 2 if cy <= rd + 0.1 else math.pi / 2))
            g += lines
            flat = style == "rail" and any(
                p[i][1] <= 0.6 and p[i + 1][1] <= 0.6 and abs(p[i + 1][0] - p[i][0]) >= 6
                for p in lines for i in range(len(p) - 1))
            if flat:
                k = (CAP_UNITS - lift) / CAP_UNITS
                g = [np.column_stack([p[:, 0], lift + p[:, 1] * k]) for p in g]
                g.append(_stem(g, lift))
        if stilt:
            g = [p + [0, stilt] for p in g]
            g.append(_stem(g, stilt))
        xs = np.concatenate([p[:, 0] for p in g])
        g = [p + [x - xs.min(), 0] for p in g]
        out += g
        x += (xs.max() - xs.min()) + 6.0 + track * CAP_UNITS
    return out, max(x - track * CAP_UNITS - 6.0, 1.0)


def _extend_free_ends(g, ext):
    """Lengthen every free stroke end by ext (font units) so the ball, which trails its
    magnet, still reaches the intended end. Ends on the baseline (they meet the guide
    line), ends that touch another stroke, and closed loops are left alone."""
    out = []
    for k, p in enumerate(g):
        p = np.asarray(p, float)
        if len(p) < 2 or np.hypot(*(p[0] - p[-1])) < 0.5:
            out.append(p); continue
        others = [np.asarray(q, float) for j, q in enumerate(g) if j != k]
        dense = np.vstack([_resample(q, 0.5) for q in others]) if others else np.zeros((0, 2))
        for end in (0, -1):
            e, nb = p[end], p[1 if end == 0 else -2]
            touching = len(dense) and np.hypot(*(dense - e).T).min() < 1.0
            if e[1] <= 1.0 or touching:
                continue
            d = e - nb
            tip = e + d / (np.hypot(*d) + 1e-9) * ext
            p = np.vstack([tip, p]) if end == 0 else np.vstack([p, tip])
        out.append(p)
    return out


def _stem(g, base):
    """Short stem from the glyph's lowest point (its most upright one) down to the rail."""
    best = None
    for p in g:
        for i in range(len(p)):
            if p[i][1] <= base + 0.6:
                for j in (i - 1, i + 1):
                    if 0 <= j < len(p):
                        d = p[j] - p[i]
                        key = (-round(abs(d[1]) / (np.hypot(*d) + 1e-9), 1), p[i][0])
                        if best is None or key < best[0]:
                            best = (key, p[i])
    if best is None:
        P = np.vstack(g)
        best = (0, P[np.argmin(P[:, 1])])
    return np.array([best[1], [best[1][0], 0.0]])


# ------------------------------------------------------------------ vector walk
def _resample(p, step):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    if d[-1] <= 0:
        return p[:1]
    n = max(2, int(math.ceil(d[-1] / step)) + 1)
    s = np.linspace(0, d[-1], n)
    return np.column_stack([np.interp(s, d, p[:, 0]), np.interp(s, d, p[:, 1])])


def walk(polys, rails, start_xy, end="far"):
    """One continuous path over every stroke. polys/rails: lists of (N,2) table-space
    polylines (rails are the guide lines; strokes are finished before the rail carries on).
    Lines that touch are welded; separate pieces are bridged by the shortest straight
    line (reported). Moves between branches retrace drawn lines by the shortest route.
    end="far": finish on the drawn point farthest from the centre. Returns (xy, bridges_mm)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components, dijkstra
    from scipy.spatial import cKDTree
    step, weld = st.mm(STEP_MM), st.mm(WELD_MM)
    P, sid, is_rail, ea, eb = [], [], [], [], []
    n0 = 0
    for k, (p, r) in enumerate([(p, False) for p in polys] + [(p, True) for p in rails]):
        q = _resample(np.asarray(p, float), step)
        P.append(q); sid += [k] * len(q); is_rail += [r] * len(q)
        ea += list(range(n0, n0 + len(q) - 1)); eb += list(range(n0 + 1, n0 + len(q)))
        n0 += len(q)
    P = np.vstack(P); sid = np.array(sid); is_rail = np.array(is_rail)
    idx = np.arange(len(P))
    pairs = cKDTree(P).query_pairs(weld, output_type="ndarray")
    keep = (sid[pairs[:, 0]] != sid[pairs[:, 1]]) | (np.abs(pairs[:, 0] - pairs[:, 1]) > 3)
    pairs = pairs[keep]
    ea = np.r_[ea, pairs[:, 0]].astype(int); eb = np.r_[eb, pairs[:, 1]].astype(int)
    n = len(P)
    bridges = []
    root = int(np.argmin(np.hypot(*(P - start_xy).T)))
    while True:                                        # bridge separate pieces, nearest first
        G = coo_matrix((np.ones(len(ea)), (ea, eb)), shape=(n, n))
        nc, lab = connected_components(G, directed=False)
        if nc == 1:
            break
        main = lab == lab[root]
        d, j = cKDTree(P[main]).query(P[~main])
        b = int(np.argmin(d))
        u, v = idx[main][j[b]], idx[~main][b]
        ea = np.r_[ea, u]; eb = np.r_[eb, v]
        if d[b] > st.mm(3):
            bridges.append(round(float(d[b]) * st.SET["sand_radius_mm"], 1))
    w = np.hypot(*(P[ea] - P[eb]).T) + 1e-9
    G = coo_matrix((np.r_[w, w], (np.r_[ea, eb], np.r_[eb, ea])), shape=(n, n)).tocsr()
    nbrs = [[] for _ in range(n)]
    for a, b in zip(ea, eb):
        nbrs[a].append(int(b)); nbrs[b].append(int(a))
    for a in range(n):                                 # strokes before rail
        nbrs[a].sort(key=lambda b: (is_rail[b], b))
    seen = np.zeros(n, bool); seen[root] = True
    path, cur = [root], root
    stack = [(root, iter(nbrs[root]))]

    def route(a, b):
        _, pred = dijkstra(G, indices=a, return_predecessors=True)
        seg, c = [], b
        while c != a and c >= 0:
            seg.append(c); c = pred[c]
        return seg[::-1]

    while stack:
        u, it = stack[-1]
        v = next((v for v in it if not seen[v]), None)
        if v is None:
            stack.pop()
            continue
        if cur != u:
            path += route(cur, u)
        seen[v] = True
        path.append(v); cur = v
        stack.append((v, iter(nbrs[v])))
    if end in ("far", "in"):                           # nearest (along drawn lines) of the outermost / innermost points
        rr = np.hypot(*P.T)
        dist, pred = dijkstra(G, indices=cur, return_predecessors=True)
        far = np.where(rr >= rr.max() - st.mm(0.3))[0] if end == "far" else np.where(rr <= rr.min() + st.mm(0.3))[0]
        c = int(far[np.argmin(dist[far])])
        seg = []
        while c != cur and c >= 0:
            seg.append(c); c = pred[c]
        path += seg[::-1]
    return P[np.array(path)], bridges


def to_farthest(tour):
    """A closed tour retraced (invisibly) to its point farthest from the centre."""
    rr = np.hypot(*tour.T)
    k = int(np.argmax(rr))
    return np.vstack([tour, tour[1:k + 1]]) if k <= len(tour) - k else np.vstack([tour, tour[::-1][1:len(tour) - k]])


# ------------------------------------------------------------------ straight text
def _wrap(text, max_lines=3):
    """Candidate line breaks at spaces, for when one line would be too small."""
    words = text.split()
    cands = [text]
    if len(words) > 1:
        for nl in range(2, min(max_lines, len(words)) + 1):
            tot = sum(len(w) for w in words) + len(words) - 1
            lines, cur = [], ""
            for w in words:
                if cur and len(cur) + 1 + len(w) > math.ceil(tot / nl) and len(lines) < nl - 1:
                    lines.append(cur); cur = w
                else:
                    cur = (cur + " " + w).strip()
            lines.append(cur)
            cands.append("\n".join(lines))
    return cands


def text_track(text, max_r=0.86, line_gap=0.75, track=TRACK, centre_radius=1.0, style="rail", wrap=True):
    """Straight single-stroke text, one or more lines ('\\n'), centred, as large as fits.
    If a single line would come out under MIN_CAP_MM it is re-broken at spaces (wrap=False
    keeps the user's lines). Every line stands on a ruled baseline. Full table: the rules
    run to the rim and are joined along it (track 1->1). As a badge centre
    (centre_radius < 1) the rules span the text and the path runs centre -> farthest point."""
    R = st.SET["sand_radius_mm"]
    full = centre_radius >= 0.999

    def layout(t):
        lines = t.split("\n")
        w0 = max(strokes(l, 1.0, track, style)[1] for l in lines)
        H = CAP_UNITS * (len(lines) + line_gap * (len(lines) - 1))
        s = max_r * centre_radius / math.hypot(w0 / 2, H / 2)
        return lines, H, s

    best = text
    if wrap and "\n" not in text and layout(text)[2] * CAP_UNITS * R < MIN_CAP_MM:
        best = max(_wrap(text), key=lambda t: layout(t)[2])
    lines, H, s = layout(best)
    for _ in range(2):                                   # dot sizes depend on the scale
        lay = [strokes(l, s * R, track, style) for l in lines]
        W = max(w for _, w in lay)
        s = max_r * centre_radius / math.hypot(W / 2, H / 2)
    polys, rails, ys = [], [], []
    edge = 0.995
    for i, (ss, w) in enumerate(lay):
        ox, oy = -w / 2, H / 2 - CAP_UNITS - i * CAP_UNITS * (1 + line_gap)
        polys += [(p + [ox, oy]) * s for p in ss]
        y = oy * s
        ys.append(y)
        xr = math.sqrt(max(edge ** 2 - y ** 2, 0)) if full else w / 2 * s + st.mm(6)
        rails.append(np.array([[-xr, y], [xr, y]]))
    for i in range(len(ys) - 1):                         # join consecutive rules
        if full:
            side = 1 if i % 2 == 0 else -1
            t = np.linspace(math.asin(ys[i] / edge), math.asin(ys[i + 1] / edge), 60)
            rails.append(np.column_stack([side * edge * np.cos(t), edge * np.sin(t)]))
        else:
            xl = -max(lay[i][1], lay[i + 1][1]) / 2 * s - st.mm(6)
            rails.append(np.array([[xl, ys[i]], [xl, ys[i + 1]]]))
    start = rails[0][0] if full else np.zeros(2)
    xy, bridges = walk(polys, rails, start)
    if full:
        xy = np.vstack([xy[0] / np.hypot(*xy[0]), xy, xy[-1] / np.hypot(*xy[-1])])
        gap = 0.0
    else:
        gap = float(np.hypot(*xy[0])) * R
        xy = np.vstack([[0.0, 0.0], xy])
    cap = CAP_UNITS * s * R
    meta = {"method": "text (single-stroke)", "cap_height_mm": round(cap, 1), "ripple_share": 0.0,
            "lines": best.split("\n"), "connectors_mm": bridges + ([round(gap, 1)] if gap > 3 else [])}
    _size_check(meta, cap, "Shorten the text or split it into more lines.")
    return xy, meta


def _size_check(meta, cap, advice):
    if cap < FAIL_CAP_MM:
        meta["fail"] = f"letters would be {cap:.0f} mm tall; under {FAIL_CAP_MM:.0f} mm they are unreadable in sand. {advice}"
    elif cap < MIN_CAP_MM:
        meta["warning"] = f"letters are {cap:.0f} mm tall; under {MIN_CAP_MM:.0f} mm they get hard to read. {advice}"


# ------------------------------------------------------------------ curved text ring
def ring_tour(top="", bottom="", r_in_mm=270.0, top_arc_deg=170.0, cap_mm=None, clear_mm=CLEAR_MM,
              track=TRACK, stars=True, style="rail", bottom_style=None, upper=True, start="inner",
              start_deg=180.0, end="far"):
    """Curved lettering between two guide rings, as one path.
    top: reads clockwise across the top, standing on the inner ring.
    bottom: reads left to right across the bottom, tops toward the centre, standing on
    the outer ring. The rings are concentric, so in sand they melt into the Erase
    grooves; they are what joins the letters without connector lines. Small four-point
    stars in the side gaps tie the two rings together.
    Returns (xy, info). The path starts on the inner ring (start="inner") or the outer
    ring, and ends on the outer ring, ready for a spiral out to the rim."""
    R = st.SET["sand_radius_mm"]
    if upper:
        top, bottom = top.upper(), bottom.upper()
    bottom_style = bottom_style or style
    wt = strokes(top, 2.0, track, style)[1] if top else 0.0
    wb = strokes(bottom, 2.0, track, bottom_style)[1] if bottom else 0.0
    st_t = STILT_MM if style == "stilts" else 0.0
    st_b = STILT_MM if bottom_style == "stilts" else 0.0
    band_max = R - 18 - r_in_mm                      # keep ~18 mm of calm sand at the rim
    cap_lim = band_max - clear_mm - max(st_t, st_b)
    if cap_mm is None:
        A = math.radians(top_arc_deg)
        den = wt / CAP_UNITS - A / 2
        cap_mm = min(A * (r_in_mm + st_t) / den, cap_lim) if (top and den > 0) else cap_lim
        for _ in range(40):                          # both lines must share the circle
            r_out = r_in_mm + cap_mm + clear_mm + max(st_t, st_b)
            sa = wt * cap_mm / CAP_UNITS / (r_in_mm + st_t + cap_mm / 2) if top else 0.0
            sb = wb * cap_mm / CAP_UNITS / (r_out - st_b - cap_mm / 2) if bottom else 0.0
            if math.degrees(sa + sb) / 2 <= 160 and math.degrees(max(sa, sb)) <= 300:
                break
            cap_mm *= 0.95
    if not cap_mm > 0:
        raise ValueError("text ring does not fit: lower r_in_mm")
    r_out = r_in_mm + cap_mm + clear_mm + max(st_t, st_b)
    u = cap_mm / CAP_UNITS

    def bend(p, width, base, centre_deg, is_top):
        p = _resample(p, 1.0)                        # so straight strokes follow the curve evenly
        r_ref = base + (cap_mm / 2 if is_top else -cap_mm / 2)
        x, h = (p[:, 0] - width / 2) * u, p[:, 1] * u
        a = math.radians(centre_deg) + (x / r_ref if is_top else -x / r_ref)
        r = base + h if is_top else base - h
        return np.column_stack([r * np.sin(a), r * np.cos(a)]) / R

    t = np.linspace(0, 2 * np.pi, 2881)
    ring = np.column_stack([np.sin(t), np.cos(t)])
    rails = [ring * r_in_mm / R, ring * r_out / R]
    polys = []
    span_t = span_b = 0.0
    if top:
        ss, wt = strokes(top, u, track, style)
        polys += [bend(p, wt, r_in_mm, 0, True) for p in ss]
        span_t = math.degrees(wt * u / (r_in_mm + cap_mm / 2))
    if bottom:
        ss, wb = strokes(bottom, u, track, bottom_style)
        polys += [bend(p, wb, r_out, 180, False) for p in ss]
        span_b = math.degrees(wb * u / (r_out - cap_mm / 2))
    band = r_out - r_in_mm
    rm = (r_in_mm + r_out) / 2
    gap = 180 - span_t / 2 - span_b / 2              # free arc on each side, degrees
    if stars and gap * math.pi / 180 * rm > 0.9 * band:
        g = span_t / 2 + gap / 2
        a_r, a_t = 0.36 * band, 0.30 * band          # arm length along / across the radius
        for deg in (g, 360 - g):
            a = math.radians(deg)
            er, et = np.array([math.sin(a), math.cos(a)]), np.array([math.cos(a), -math.sin(a)])
            c = er * rm
            k = 0.3
            pts = [c + er * a_r, c + (er + et) * k * a_t, c + et * a_t, c + (et - er) * k * a_t,
                   c - er * a_r, c - (er + et) * k * a_t, c - et * a_t, c + (er - et) * k * a_t, c + er * a_r]
            polys.append(np.array(pts) / R)
            polys.append(np.array([c + er * a_r, er * r_out]) / R)       # stems tie the rings together
            polys.append(np.array([c - er * a_r, er * r_in_mm]) / R)
    else:                                            # no room for stars: one spoke ties the rings
        a = math.radians(span_t / 2 + gap / 2) if gap > 2 else math.pi / 2
        er = np.array([math.sin(a), math.cos(a)])
        polys.append(np.array([er * r_in_mm, er * r_out]) / R)
    s0 = np.array([math.sin(math.radians(start_deg)), math.cos(math.radians(start_deg))]) * ((r_in_mm if start == "inner" else r_out) / R)
    xy, bridges = walk(polys, rails, s0, end=end)
    info = {"r_in": r_in_mm / R, "r_out": r_out / R, "cap_height_mm": round(cap_mm, 1),
            "arc_top_deg": round(span_t), "arc_bottom_deg": round(span_b), "connectors_mm": bridges}
    _size_check(info, cap_mm, "Shorten the line (or lower --ring-inner-mm).")
    return xy, info


# ------------------------------------------------------------------ solid fill
def mask_polygons(ink, frame, thresh=0.5, min_area_mm2=150, eps_mm=1.0):
    """Outer outlines of the ink as table-space polygons (largest first)."""
    m = (ink > thresh).astype(np.uint8)
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    out = []
    ppm = frame.px_per_mm()
    for c in cs:
        if cv2.contourArea(c) / ppm ** 2 < min_area_mm2:
            continue
        c = cv2.approxPolyDP(c, eps_mm * ppm, True)[:, 0, :].astype(float)
        out.append(frame.to_table(c))
    return sorted(out, key=lambda p: -abs(_area(p)))


def _area(p):
    x, y = p[:, 0], p[:, 1]
    return 0.5 * (np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))


def _dense_loop(P, step):
    P = np.vstack([P, P[:1]])
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    s = np.arange(0, d[-1], step)
    return np.column_stack([np.interp(s, d, P[:, 0]), np.interp(s, d, P[:, 1])])


def _scan(poly, y):
    xs = []
    n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        if (y1 <= y < y2) or (y2 <= y < y1):
            xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
    xs.sort()
    return [(xs[i], xs[i + 1]) for i in range(0, len(xs) - 1, 2)]


def _walk(C, i, j):
    N = len(C)
    f = (j - i) % N
    idx = (i + np.arange(f + 1)) % N if f <= N - f else (i - np.arange(N - f + 1)) % N
    return C[idx]


def _row(a, b, y, x0, x1, k, ripple_mm, wave_mm):
    """One fill row from x0 to x1 on the interval (a, b) at height y (row number k)."""
    xs = np.linspace(x0, x1, max(2, int(abs(x1 - x0) / st.mm(0.5)) + 1))
    yy = np.full_like(xs, y)
    if ripple_mm:
        fade = M.smoothstep(np.minimum(xs - a, b - xs) / st.mm(6.0))
        yy = y + st.mm(ripple_mm) * fade * np.sin(2 * np.pi * xs / st.mm(wave_mm) + math.pi * (k % 2))
    return np.column_stack([xs, yy])


def _fill_one(poly, start, row_mm, ripple_mm=0.0, wave_mm=10.0, through_y=None):
    """Rows across one island; moves between rows run along its (drawn) coast; then the
    coast once around. ripple_mm > 0 makes the rows wavy (fading out toward the coast) so
    the fill differs from the Erase grooves in texture, not only in direction.
    Returns (path, coast, coast index where it ends)."""
    sp, inset = st.mm(row_mm), st.mm(2.0)
    C = _dense_loop(poly, st.mm(0.5))
    near = lambda p: int(np.argmin(np.hypot(*(C - p).T)))
    ys = poly[:, 1]
    ty = start[1] if through_y is None else through_y
    y0 = ty + math.ceil((ys.min() - ty) / sp) * sp               # one row through the start (or through_y)
    rows = [(a + inset, b - inset, y) for y in np.arange(y0, ys.max(), sp)
            for a, b in _scan(poly, y) if b - a > 2 * inset + st.mm(1)]
    ends = [(near((a, y)), near((b, y))) for a, b, y in rows]
    iv = [(a, b) for a, b in _scan(poly, start[1]) if a <= start[0] <= b]
    c = near((iv[0][0] if start[0] - iv[0][0] < iv[0][1] - start[0] else iv[0][1], start[1])) if iv else near(start)
    path, todo, N = [np.array([start]), C[c:c + 1]], set(range(len(rows))), len(C)
    while todo:
        _, r, side = min((min((ends[r][s] - c) % N, (c - ends[r][s]) % N), r, s) for r in todo for s in (0, 1))
        todo.remove(r)
        a, b, y = rows[r]
        p0, p1 = ((a, y), (b, y)) if side == 0 else ((b, y), (a, y))
        path.append(_walk(C, c, ends[r][side]))
        path.append(_row(a, b, y, p0[0], p1[0], round((y - y0) / sp), ripple_mm, wave_mm))
        c = ends[r][1 - side]
    path.append(np.vstack([C[c:], C[:c + 1]]))                   # the whole coast, once, forward
    return np.vstack(path), C, c


FILL = {"wavy": dict(row_mm=8.0, ripple_mm=3.0), "straight": dict(row_mm=4.8, ripple_mm=0.0)}


def _fill_seq(poly, start, row_mm, ripple_mm, wave_mm, to_centre):
    """Rows in strict sequence (each row laid beside the one before, so the texture is
    even: a row drawn after both its neighbours would stand out), then the outline once
    around. to_centre: the shape contains the table centre; its rows are swept from the
    top down and from the bottom up toward the row through the centre, and after the
    outline the path runs along that last row to the centre and stops there.
    Returns (path, coast, coast index where it ends or None if it ended at the centre)."""
    sp, inset = st.mm(row_mm), st.mm(2.0)
    C = _dense_loop(poly, st.mm(0.5))
    N = len(C)
    near = lambda p: int(np.argmin(np.hypot(*(C - p).T)))
    ys = poly[:, 1]
    y0 = math.ceil(ys.min() / sp) * sp                           # a row passes through y = 0
    rows = [(a + inset, b - inset, y, round(y / sp)) for y in np.arange(y0, ys.max(), sp)
            for a, b in _scan(poly, y) if b - a > 2 * inset + st.mm(1)]
    mid = next((r for r in rows if r[3] == 0 and r[0] - inset <= 0.0 <= r[1] + inset), None) if to_centre else None
    rest = [r for r in rows if r is not mid]
    up = sorted([r for r in rest if r[3] > 0], key=lambda r: (-r[3], r[0]))      # top -> down
    dn = sorted([r for r in rest if r[3] <= 0], key=lambda r: (r[3], r[0]))      # bottom -> up
    c = near(start)
    first, second = (up, dn) if (not dn or (up and abs(C[c][1] - up[0][2]) <= abs(C[c][1] - dn[0][2]))) else (dn, up)
    path = [np.array([start]), C[c:c + 1]]

    def run(a, b, y, k, side):
        nonlocal c
        e0, e1 = near((a if side == 0 else b, y)), near((b if side == 0 else a, y))
        path.append(_walk(C, c, e0))
        path.append(_row(a, b, y, a if side == 0 else b, b if side == 0 else a, k, ripple_mm, wave_mm))
        c = e1

    for a, b, y, k in first + second:
        ea, eb = near((a, y)), near((b, y))
        side = 0 if min((ea - c) % N, (c - ea) % N) <= min((eb - c) % N, (c - eb) % N) else 1
        run(a, b, y, k, side)
    if mid is None:
        path.append(np.vstack([C[c:], C[:c + 1]]))               # the whole outline, once, forward
        return np.vstack(path), C, c
    a, b, y, k = mid
    ea = near((a, y))
    path.append(_walk(C, c, ea))                                 # far half of the centre row, out and back
    half = _row(a, b, y, a, 0.0, k, ripple_mm, wave_mm)
    path += [half, half[::-1]]
    path.append(np.vstack([C[ea:], C[:ea + 1]]))                 # outline
    path.append(_walk(C, ea, near((b, y))))
    path += [_row(a, b, y, b, 0.0, k, ripple_mm, wave_mm), np.zeros((1, 2))]
    return np.vstack(path), C, None


def fill_inward(polys, style="wavy", wave_mm=10.0):
    """Solid fill for a track that arrives from outside and ends at the centre (so it can
    follow an Erase, which leaves the ball at the rim, without a transit line).
    Starts on the outline point farthest from the centre; each shape gets its rows, then
    its outline once around (crisp edge). If the centre is inside a shape the path ends
    along the row through the centre; otherwise by an erase-style spiral to the centre.
    style "wavy": rows 8 mm apart with a 3 mm ripple, a texture clearly unlike the Erase
    grooves (tested in sand); "straight": rows 4.8 mm apart, reads as fine stripes."""
    kw = FILL[style]
    polys = [np.asarray(p, float) for p in polys]
    inside = [cv2.pointPolygonTest(p.astype(np.float32), (0.0, 0.0), False) >= 0 for p in polys]
    last = inside.index(True) if any(inside) else int(np.argmin([np.hypot(*p.T).min() for p in polys]))
    first = int(np.argmax([np.hypot(*p.T).max() for p in polys]))
    order = [first] + [i for i in range(len(polys)) if i not in (first, last)] + ([last] if last != first else [])
    C0 = _dense_loop(polys[first], st.mm(0.5))
    pos = C0[int(np.argmax(np.hypot(*C0.T)))]
    out, conns = [], []
    for k, i in enumerate(order):
        path, C, c = _fill_seq(polys[i], pos, kw["row_mm"], kw["ripple_mm"], wave_mm, to_centre=(i == last and inside[i]))
        out.append(path)
        if k + 1 < len(order):
            Cn = _dense_loop(polys[order[k + 1]], st.mm(0.5))
            dd = np.hypot(C[:, None, 0] - Cn[None, :, 0], C[:, None, 1] - Cn[None, :, 1])
            a, b = np.unravel_index(np.argmin(dd), dd.shape)
            out.append(_walk(C, c, a))
            conns.append(round(float(dd[a, b]) * st.SET["sand_radius_mm"], 1))
            pos = Cn[b]
    if c is not None:                                            # centre lies outside the shapes
        q = int(np.argmin(np.hypot(*C.T)))
        out += [_walk(C, c, q), _calm_spiral(C[q], 0.0)]
    return np.vstack(out), {"method": f"fill ({style} rows)", "fill_style": style, "ripple_share": 0.0, "connectors_mm": conns}


def fill_rows(polys, row_mm=4.8, start=(0.0, 0.0), ripple_mm=0.0):
    """Solid fill of one or more silhouettes with back-and-forth rows (the ball ploughs
    the whole area), each outline traced last so the edge stays crisp. Starts at `start`,
    ends on the outline point farthest from the centre (so a calm spiral can carry on
    outward with no line). Returns (xy, meta). Joins between islands are reported."""
    polys = [np.asarray(p, float) for p in polys]
    far_i = int(np.argmax([np.hypot(*p.T).max() for p in polys]))
    inside = lambda p: cv2.pointPolygonTest(p.astype(np.float32), tuple(map(float, start)), False) >= 0
    st_i = next((i for i, p in enumerate(polys) if inside(p)), 0)
    order = [st_i] + [i for i in range(len(polys)) if i not in (st_i, far_i)]
    if far_i != st_i:
        order.append(far_i)
    out, conns = [], []
    C = c = None
    for k, i in enumerate(order):
        if k == 0:
            if inside(polys[i]):
                path, C, c = _fill_one(polys[i], np.asarray(start, float), row_mm, ripple_mm)
            else:
                # nothing is drawn inside the nearest outline point's radius, so an
                # erase-style spiral gets there without a visible line
                C0 = _dense_loop(polys[i], st.mm(0.5))
                q = C0[int(np.argmin(np.hypot(*C0.T)))]
                out.append(_calm_spiral(np.array([0.0, 0.0]), float(np.hypot(*q)), math.atan2(q[0], q[1])))
                path, C, c = _fill_one(polys[i], q, row_mm, ripple_mm)
        else:
            Cn = _dense_loop(polys[i], st.mm(0.5))
            dd = np.hypot(C[:, None, 0] - Cn[None, :, 0], C[:, None, 1] - Cn[None, :, 1])
            a, b = np.unravel_index(np.argmin(dd), dd.shape)
            out.append(_walk(C, c, a))
            conns.append(round(float(dd[a, b]) * st.SET["sand_radius_mm"], 1))
            path, C, c = _fill_one(polys[i], Cn[b], row_mm, ripple_mm)
        out.append(path)
    out.append(_walk(C, c, int(np.argmax(np.hypot(*C.T)))))
    return np.vstack(out), {"method": "fill (rows)", "ripple_share": 0.0, "connectors_mm": conns}


# ------------------------------------------------------------------ stitching
def _calm_spiral(p, r1, th1=None, pitch_mm=5.0):
    """Erase-style spiral from point p to radius r1 (optionally arriving at angle th1)."""
    r0 = float(np.hypot(*p))
    th0 = math.atan2(p[0], p[1]) if r0 > 1e-9 else (th1 or 0.0)
    turns = abs(r1 - r0) / st.mm(pitch_mm)
    if th1 is not None:
        turns = math.floor(turns) + ((th1 - th0) % (2 * np.pi)) / (2 * np.pi)
    u = np.linspace(0, 1, max(2, int(turns * 4000)))
    th, r = th0 + 2 * np.pi * turns * u, r0 + (r1 - r0) * u
    return np.column_stack([r * np.sin(th), r * np.cos(th)])


def badge(centre_in, ring, info):
    """centre_in: path from its farthest point in to the centre (rho 0), or None.
    ring/info: from ring_tour(start="outer", end="in") with a centre, or
    ring_tour(start="outer") without. The track starts at the rim (where an Erase leaves
    the ball, so the table draws no transit line): spiral in to the lettering, the
    lettering, spiral in to the centre design, end at the centre. The joining spirals are
    erase-style and peel off the rings. Track 1->0 (1->1 with no centre)."""
    lead = _calm_spiral(ring[0], 1.0)[::-1]
    if centre_in is None:
        return np.vstack([lead, ring, _calm_spiral(ring[-1], 1.0)])
    r_far = float(np.hypot(*centre_in[0]))
    if r_far > float(np.hypot(*ring[-1])) - st.mm(12):
        raise ValueError("centre design reaches into the text ring: make it smaller")
    band = _calm_spiral(ring[-1], r_far, math.atan2(centre_in[0][0], centre_in[0][1]))
    return np.vstack([lead, ring, band, centre_in])

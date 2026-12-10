"""lettering: legible text and badge layouts for Sisyphus sand tables.

Sisyphus-Sand-Track-Studio, MIT License, (c) 2026 Joe Rap (github.com/joe-rap)

Why this exists: bold outline fonts thinned to a centre line turn into blobs in sand.
Text here is drawn with a single-stroke plotter font (Hershey "futural"): every letter is
the same clean line a pen plotter would draw, so the ball writes it exactly once.

What is in here
  text_track(text)                 straight text (multi-line), sized for legibility
  ring_tour(top, bottom)           curved text on two guide rings (top reads clockwise,
                                   bottom reads left-to-right with tops toward the centre)
  fill_rows(polygons)              solid fill of silhouettes with back-and-forth rows
  mask_polygons(ink, frame)        outlines of a mask as table-space polygons
  badge(centre_xy, ring)           stitch a centre design and a text ring into one track
                                   with no connector lines (erase-style spirals between)

Legibility rules baked in (36" table, 4.6 mm groove, 13 mm ball):
  * cap height >= 35 mm (warns below), strokes ~ one groove wide
  * >= 14 mm clear between letter tops and any guide ring (closer and they merge)
  * dots (! ? i : ;) are tiny loops that the ball turns into a round blob
  * top ring text spans <= ~170 degrees so the end letters are not sideways
This module only reads/writes local data. It makes no network calls.
"""
from __future__ import annotations

import math

import cv2
import numpy as np
from PIL import Image, ImageDraw

import sandtrack as st
import methods as M

FONT = "futural"
CAP_UNITS = 21.0            # Hershey cap height (y from -12 to 9)
MIN_CAP_MM = 35.0
STROKE_MM = 4.0             # mask stroke width (about one groove)
CLEAR_MM = 14.0             # letter tops <-> guide ring
RAIL_MM = 10.0              # letters stand this far off their guide rail / rule, joined by
                            # one short stub each, so baseline strokes (E, L, Z) stay readable
_HF = None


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


def strokes(text, track=0.0, rail_units=None, far_units=None):
    """Single-stroke layout of one line. Returns (strokes, dots, width) in font units,
    y up, baseline 0, cap height 21. `track` = extra letter spacing (fraction of cap).

    With rail_units (the guide rail sits that far below the baseline) the letters are
    also linked so the ball can draw them in one pass without new lines across the sand:
      * letters with a foot on the baseline (A B D E F H I K L M N P R T X Y Z ...) get one
        short stub straight down to the rail, from their most upright foot;
      * round letters with no foot (C G J O Q S U V W ...) join their neighbour in the same
        word at the baseline, like joined-up print (a stub under an O would read as Q);
      * a comma's tail runs on down to the rail; ! and ? hang from the far rail (far_units
        above the baseline) when there is one, else join the letter before at cap height."""
    hf = _font()
    out, dots, chars, x = [], [], [], 0.0
    for ch in text:
        ss = [np.array(s, float) for s in hf.strokes_for_text(ch)]
        xs = [p[0] for s in ss for p in s]
        adv = (max(xs) - min(xs) + 6) if xs else 9.0
        x0 = min(xs) if xs else 0.0
        mine = []
        for s_ in ss:
            p = np.column_stack([s_[:, 0] - x0 + x, 9 - s_[:, 1]])
            span = p.max(0) - p.min(0)
            if span.max() <= 3.0:
                dots.append(p.mean(0))
            else:
                out.append(p); mine.append(p)
        chars.append((ch, mine))
        x += adv + track * CAP_UNITS
    width = max(x - track * CAP_UNITS - 6, 1.0)
    if rail_units is None:
        return out, dots, width

    def foot(parts):
        best = None
        for p in parts:
            for k, nb in ((0, 1), (-1, -2)):
                if len(p) > 1 and p[k][1] <= 0.6:
                    d = p[nb] - p[k]
                    upright = abs(d[1]) / (np.hypot(*d) + 1e-9)
                    key = (-round(upright, 1), p[k][0])
                    if best is None or key < best[0]:
                        best = (key, p[k])
        return None if best is None else best[1]

    def low_pts(parts, h=8.5):
        P = np.vstack(parts)
        return P[P[:, 1] <= h] if (P[:, 1] <= h).any() else P[[np.argmin(P[:, 1])]]

    words, cur = [], []
    for i, (ch, parts) in enumerate(chars):
        if ch == " " or not parts:
            if cur:
                words.append(cur); cur = []
        else:
            cur.append(i)
    if cur:
        words.append(cur)
    for w in words:
        anchored = set()
        for i in w:
            ch, parts = chars[i]
            if ch in "!?":
                if far_units is not None:
                    P = np.vstack(parts); t = P[np.argmax(P[:, 1])]
                    out.append(np.array([t, [t[0], far_units]]))
                    anchored.add(i)
                continue
            if ch in ",;":                        # comma tail simply runs on down to the rail
                P = np.vstack(parts); t = P[np.argmin(P[:, 1])]
                out.append(np.array([t, [t[0], -rail_units]]))
                anchored.add(i)
                continue
            if ch in ".:":
                continue
            f = foot(parts)
            if f is not None:
                out.append(np.array([f, [f[0], -rail_units]]))
                anchored.add(i)
        for k, i in enumerate(w):
            if i in anchored:
                continue
            ch, parts = chars[i]
            nbrs = ([w[k - 1]] if k > 0 else []) if ch in ",.;:!?" else \
                   [j for j in (w[k + 1] if k + 1 < len(w) else None, w[k - 1] if k > 0 else None) if j is not None]
            done = False
            for j in nbrs:
                if ch in "!?":                      # join at cap height: a ligature, not a stem
                    hi = lambda q: (lambda P: P[P[:, 1] >= 12] if (P[:, 1] >= 12).any() else P)(np.vstack(q))
                    A_, B_ = hi(parts), hi(chars[j][1])
                else:
                    A_, B_ = low_pts(parts), low_pts(chars[j][1])
                dd = np.hypot(A_[:, None, 0] - B_[None, :, 0], A_[:, None, 1] - B_[None, :, 1])
                a, b = np.unravel_index(np.argmin(dd), dd.shape)
                out.append(np.array([A_[a], B_[b]]))
                done = True
                break
            if not done:                                  # lone round letter: stub from its lowest point
                P = np.vstack(parts); t = P[np.argmin(P[:, 1])]
                out.append(np.array([t, [t[0], -rail_units]]))
    return out, dots, width


# ------------------------------------------------------------------ mask + trace helpers
def _canvas(px_mm=3.0):
    R = st.SET["sand_radius_mm"]
    W = int(2 * R * px_mm) + 8
    im = Image.new("L", (W, W), 0)
    return im, ImageDraw.Draw(im), M.Frame(W / 2, W / 2, R * px_mm), px_mm


def _draw(d, fr, xy, px_mm, width_mm=STROKE_MM):
    px, py = fr.to_px(xy[:, 0], xy[:, 1])
    d.line(list(zip(px, py)), fill=255, width=max(2, int(width_mm * px_mm)), joint="curve")


def add_dots(tour, dots, r_mm=2.5):
    """Insert each dot as a tiny double loop hung off the nearest drawn point."""
    tour = np.asarray(tour, float)
    ins = []
    for c in dots:
        j = int(np.argmin(np.hypot(*(tour - c).T)))
        rd = st.mm(r_mm)
        v = tour[j] - c
        t0 = math.atan2(v[0], v[1])
        loop = np.array([[c[0] + rd * math.sin(t0 + q), c[1] + rd * math.cos(t0 + q)]
                         for q in np.linspace(0, 4 * np.pi, 60)])
        ins.append((j, np.vstack([tour[j], loop, tour[j]])))
    for j, seg in sorted(ins, key=lambda z: -z[0]):
        tour = np.vstack([tour[:j], seg, tour[j + 1:]])
    return tour


def _trace(img, fr, endpoint):
    ink = np.asarray(img, float) / 255
    return M.trace(ink, fr, hatch=False, endpoint=endpoint, spur_mm=2.0)


# ------------------------------------------------------------------ straight text
def text_track(text, max_r=0.86, line_gap=0.75, track=0.12, centre_radius=1.0, endpoint="auto"):
    """Straight single-stroke text, one or more lines ('\\n'), centred and as large as
    fits inside `max_r * centre_radius`. Returns (xy, meta).

    Full table (centre_radius=1): every line stands on a ruled baseline that runs to the
    rim, and consecutive rules are joined by arcs hugging the rim, so the letters are
    connected with no stray lines (the rules read as part of the design). Track 1->1.
    As a badge centre (centre_radius<1) the rule spans the text only and the lines are
    joined at their left ends. Track 0->...: the caller stitches it."""
    lines = text.split("\n")
    lay = [strokes(t, track) for t in lines]
    W = max(w for _, _, w in lay)
    H = CAP_UNITS * (len(lines) + line_gap * (len(lines) - 1))
    s = max_r * centre_radius / math.hypot(W / 2, H / 2)
    rail_u = st.mm(RAIL_MM) / s
    lay = [strokes(t, track, rail_units=rail_u) for t in lines]
    img, d, fr, pxm = _canvas()
    dots, ys = [], []
    full = centre_radius >= 0.999
    edge = 0.975
    for i, (ss, dd, w) in enumerate(lay):
        ox, oy = -w / 2, H / 2 - CAP_UNITS - i * CAP_UNITS * (1 + line_gap)
        for p in ss:
            _draw(d, fr, (p + [ox, oy]) * s, pxm)
        dots += [(np.asarray(q) + [ox, oy]) * s for q in dd]
        y = oy * s - st.mm(RAIL_MM)
        ys.append(y)
        if full:
            x = math.sqrt(max(edge ** 2 - y ** 2, 0))
            _draw(d, fr, np.array([[-x, y], [x, y]]), pxm)
        else:
            _draw(d, fr, np.array([[-w / 2 * s - st.mm(6), y], [w / 2 * s + st.mm(6), y]]), pxm)
    for i in range(len(ys) - 1):                    # join consecutive rules
        y0, y1 = ys[i], ys[i + 1]
        if full:
            side = 1 if i % 2 == 0 else -1
            a0, a1 = math.asin(max(-1, min(1, y0 / edge))), math.asin(max(-1, min(1, y1 / edge)))
            t = np.linspace(a0, a1, 60)
            _draw(d, fr, np.column_stack([side * edge * np.cos(t), edge * np.sin(t)]), pxm)
        else:
            xl = -max(lay[i][2], lay[i + 1][2]) / 2 * s - st.mm(6)
            _draw(d, fr, np.array([[xl, y0], [xl, y1]]), pxm)
    xy, meta = _trace(img, fr, "rim" if (full and endpoint == "auto") else endpoint)
    end0, end1 = xy[0], xy[-1]
    body = add_dots(xy[1:-1], dots)
    xy = np.vstack([end0, body, end1])
    cap = CAP_UNITS * s * st.SET["sand_radius_mm"]
    meta.update({"method": "text (single-stroke)", "cap_height_mm": round(cap, 1), "ripple_share": 0.0})
    if cap < MIN_CAP_MM:
        meta["warning"] = f"letters are {cap:.0f} mm tall; under {MIN_CAP_MM:.0f} mm they get hard to read. Shorten the text or split it into lines."
    return xy, meta


# ------------------------------------------------------------------ curved text ring
def ring_tour(top="", bottom="", r_in_mm=270.0, top_arc_deg=170.0, cap_mm=None,
              clear_mm=CLEAR_MM, bottom_track=0.35, stars=True):
    """Curved lettering on two guide rings, traced as one closed tour.
    top: reads clockwise across the top, standing on the inner ring.
    bottom: reads left-to-right across the bottom, tops toward the centre, baseline on
    the outer ring. Guide rings are concentric, so in sand they melt into the Erase
    grooves; they exist to connect the letters without connector lines.
    Returns (tour, info). tour starts and ends at its innermost point."""
    R = st.SET["sand_radius_mm"]
    top_s, top_d, top_w = strokes(top) if top else ([], [], 0.0)
    bot_s, bot_d, bot_w = strokes(bottom, bottom_track) if bottom else ([], [], 0.0)
    W_top, W_bot = top_w, bot_w
    if cap_mm is None:
        A = math.radians(top_arc_deg)
        if top:
            cap_mm = A * (r_in_mm + RAIL_MM) / (top_w / CAP_UNITS - A / 2)
        else:
            cap_mm = 0.13 * R
        cap_mm = min(cap_mm, R - 18 - clear_mm - RAIL_MM - r_in_mm)   # keep ~18 mm of calm sand at the rim
        if bottom:                                          # both lines must share the circle
            for _ in range(20):
                r_out = r_in_mm + cap_mm + clear_mm + RAIL_MM
                st_ = math.degrees(top_w * cap_mm / CAP_UNITS / (r_in_mm + RAIL_MM + cap_mm / 2)) if top else 0
                sb_ = math.degrees(bot_w * cap_mm / CAP_UNITS / (r_out - RAIL_MM - cap_mm / 2))
                if st_ / 2 + sb_ / 2 <= 160:
                    break
                cap_mm *= 0.95
    r_out = r_in_mm + cap_mm + clear_mm + RAIL_MM
    if r_out > R - 8:
        raise ValueError("text ring does not fit: lower r_in_mm or cap_mm")
    u = cap_mm / CAP_UNITS
    ru, fu = RAIL_MM / u, CAP_UNITS + clear_mm / u          # rail below / far rail above baseline
    if top:
        top_s, top_d, top_w = strokes(top, 0.0, ru, fu)
    if bottom:
        bot_s, bot_d, bot_w = strokes(bottom, bottom_track, ru, fu)

    def bend(pts, width, base, centre_deg, is_top):
        r_ref = base + (cap_mm / 2 if is_top else -cap_mm / 2)
        x = (pts[:, 0] - width / 2) * u
        h = pts[:, 1] * u
        a = math.radians(centre_deg) + (x / r_ref if is_top else -x / r_ref)
        r = base + h if is_top else base - h
        return np.column_stack([r * np.sin(a), r * np.cos(a)]) / R

    img, d, fr, pxm = _canvas()
    for rr in (r_in_mm, r_out):
        t = np.linspace(0, 2 * np.pi, 1441)
        _draw(d, fr, np.column_stack([np.sin(t), np.cos(t)]) * rr / R, pxm)
    dots = []
    bt, bb = r_in_mm + RAIL_MM, r_out - RAIL_MM          # baselines, lifted off the rails
    for p in top_s:
        _draw(d, fr, bend(p, top_w, bt, 0, True), pxm)
    dots += [bend(np.atleast_2d(q), top_w, bt, 0, True)[0] for q in top_d]
    for p in bot_s:
        _draw(d, fr, bend(p, bot_w, bb, 180, False), pxm)
    dots += [bend(np.atleast_2d(q), bot_w, bb, 180, False)[0] for q in bot_d]
    span_t = math.degrees(top_w * u / (bt + cap_mm / 2)) if top else 0.0
    span_b = math.degrees(bot_w * u / (bb - cap_mm / 2)) if bottom else 0.0
    if stars and top and bottom and span_t / 2 + span_b / 2 < 150:
        g = (span_t / 2 + 180 - span_b / 2) / 2
        rm, sr = (r_in_mm + r_out) / 2, (r_out - r_in_mm) * 0.5
        for deg in (g, 360 - g):
            a = math.radians(deg)
            pts = [((rm * math.sin(a) + (sr if i % 2 == 0 else sr * 0.42) * math.sin(a + i * math.pi / 5)) / R,
                    (rm * math.cos(a) + (sr if i % 2 == 0 else sr * 0.42) * math.cos(a + i * math.pi / 5)) / R)
                   for i in range(11)]
            _draw(d, fr, np.array(pts), pxm)
    xy, meta = _trace(img, fr, "centre")
    tour = add_dots(xy[1:-1], dots)
    info = {"r_in": r_in_mm / R, "r_out": r_out / R, "cap_height_mm": round(cap_mm, 1),
            "arc_top_deg": round(span_t), "arc_bottom_deg": round(span_b),
            "connectors_mm": meta["connectors_mm"][:-1] if meta["connectors_mm"] else []}
    if cap_mm < MIN_CAP_MM:
        info["warning"] = f"letters are {cap_mm:.0f} mm tall; shorten the top line for bigger letters."
    return tour, info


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


def _fill_one(poly, start, row_mm):
    """Rows across one island; moves between rows run along its (drawn) coast; then the
    coast once around. Returns (path, coast, coast index where it ends)."""
    sp, inset = st.mm(row_mm), st.mm(2.0)
    C = _dense_loop(poly, st.mm(0.5))
    near = lambda p: int(np.argmin(np.hypot(*(C - p).T)))
    ys = poly[:, 1]
    y0 = start[1] + math.ceil((ys.min() - start[1]) / sp) * sp   # one row through the start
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
        xs = np.linspace(p0[0], p1[0], max(2, int(abs(p1[0] - p0[0]) / st.mm(1)) + 1))
        path.append(np.column_stack([xs, np.full_like(xs, y)]))
        c = ends[r][1 - side]
    path += [_walk(C, c, (c + N // 2) % N), _walk(C, (c + N // 2) % N, c)]
    return np.vstack(path), C, c


def fill_rows(polys, row_mm=4.8, start=(0.0, 0.0)):
    """Solid fill of one or more silhouettes with back-and-forth rows about one groove
    apart (the ball ploughs the whole area). Starts at `start`, ends on the coast point
    farthest from the centre (so a calm spiral can carry on outward with no line).
    Returns (xy, meta). Connectors between islands are reported."""
    polys = [np.asarray(p, float) for p in polys]
    far_i = int(np.argmax([np.hypot(*p.T).max() for p in polys]))
    st_i = next((i for i, p in enumerate(polys)
                 if cv2.pointPolygonTest(p.astype(np.float32), tuple(map(float, start)), False) >= 0), 0)
    order = [st_i] + [i for i in range(len(polys)) if i not in (st_i, far_i)]
    if far_i != st_i:
        order.append(far_i)
    out, conns = [], []
    pos = np.asarray(start, float)
    C = c = None
    for k, i in enumerate(order):
        if k == 0:
            inside = cv2.pointPolygonTest(polys[i].astype(np.float32), tuple(map(float, start)), False) >= 0
            if inside:
                path, C, c = _fill_one(polys[i], pos, row_mm)
            else:
                # nearest outline point to the centre: nothing is drawn inside that radius,
                # so an erase-style spiral gets there without a visible line
                C0 = _dense_loop(polys[i], st.mm(0.5))
                q = C0[int(np.argmin(np.hypot(*C0.T)))]
                out.append(_calm_spiral(np.array([0.0, 0.0]), float(np.hypot(*q)), math.atan2(q[0], q[1])))
                path, C, c = _fill_one(polys[i], q, row_mm)
            gap = 0.0
        else:
            Cn = _dense_loop(polys[i], st.mm(0.5))
            dd = np.hypot(C[:, None, 0] - Cn[None, :, 0], C[:, None, 1] - Cn[None, :, 1])
            a, b = np.unravel_index(np.argmin(dd), dd.shape)
            out.append(_walk(C, c, a))
            gap = float(dd[a, b])
            path, C, c = _fill_one(polys[i], Cn[b], row_mm)
        if gap > st.mm(3):
            conns.append(round(gap * st.SET["sand_radius_mm"], 1))
        out.append(path)
    j = int(np.argmax(np.hypot(*C.T)))
    out.append(_walk(C, c, j))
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


def to_farthest(tour):
    """A closed tour retraced (invisibly) to its point farthest from the centre."""
    rr = np.hypot(*tour.T)
    k = int(np.argmax(rr))
    return np.vstack([tour, tour[1:k + 1]]) if k <= len(tour) - k else np.vstack([tour, tour[::-1][1:len(tour) - k]])


def badge(centre_xy, ring, info):
    """centre_xy: path that starts at the centre (rho 0) and ends at its farthest point.
    ring/info: from ring_tour(). Track 0->1 (or 1->1 with no centre)."""
    rr = np.hypot(*ring.T)
    r_out = info["r_out"]
    ko = next(j for j in range(len(ring)) if rr[j] > r_out - st.mm(2.5))
    kb = next(j for j in range(len(ring) - 1, -1, -1) if rr[j] > r_out - st.mm(2.5))
    if centre_xy is None:
        # rim -> calm spiral in -> lettering -> back out the same band to the rim
        p_in = ring[ko]
        tour = np.vstack([ring[ko:], ring[1:ko + 1]])
        entry = _calm_spiral(p_in / np.hypot(*p_in), r_out + st.mm(4), math.atan2(*p_in))
        exit_ = _calm_spiral(tour[-1] * (r_out + st.mm(4)) / np.hypot(*tour[-1]), 1.0)
        return np.vstack([entry, tour, exit_])
    r_far = float(np.hypot(*centre_xy[-1]))
    r_b = rr[0] - st.mm(4)
    if r_far > r_b - st.mm(5):
        raise ValueError("centre design reaches into the text ring: make it smaller")
    band_in = _calm_spiral(centre_xy[-1], r_b, math.atan2(ring[0][0], ring[0][1]))
    tour = np.vstack([ring, ring[1:ko + 1]]) if ko <= len(ring) - kb else np.vstack([ring, ring[::-1][1:len(ring) - kb]])
    p = tour[-1]
    band_out = _calm_spiral(p * (np.hypot(*p) + st.mm(4)) / np.hypot(*p), 1.0)
    return np.vstack([centre_xy, band_in, tour, band_out])

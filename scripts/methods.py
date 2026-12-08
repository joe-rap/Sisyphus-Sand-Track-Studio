"""Drawing methods: turn an image, SVG, text or a parametric idea into a table path.

Sisyphus-Sand-Track-Studio, MIT License, (c) 2026 Joe Rap (github.com/joe-rap)

Every method returns (xy, meta): xy is a unit-disk polyline that already starts and
ends exactly at the centre or the rim; meta includes "ripple_share" (fraction of the
path that is rippled) and "connectors_mm" (any new straight joins it had to draw).

Sand language: INK = rippled (churned) sand, BACKGROUND = calm grooves. "Ink" is
whatever differs from the image's border colour, so white-on-black and black-on-white
art both work. Ripple wavelength comes from the texture: bold (default) or fine.
"""
from __future__ import annotations
import math
from collections import defaultdict

import numpy as np
import cv2
from PIL import Image
from scipy.ndimage import gaussian_filter1d, map_coordinates

import sandtrack as st

Image.MAX_IMAGE_PIXELS = None
# ripple wavelength (mm) per method; "fine" = what Joe's v0.1 used, "bold" = 1.5x (tested)
LAMBDA = {"spiral": 7.0, "rows": 6.0, "rings": 8.0, "fill": 7.0, "hatch": 3.6}
TEXTURE_SCALE = {"fine": 1.0, "bold": 1.5}


def lam(kind, texture):
    return st.mm(LAMBDA[kind] * TEXTURE_SCALE.get(texture, 1.5))


def smoothstep(f):
    f = np.clip(f, 0, 1)
    return f * f * (3 - 2 * f)


# ------------------------------------------------------------------ images
def load_image(path, max_side=1800):
    im = Image.open(path)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        a = np.array(im)[..., 3].astype(float) / 255
        g = np.array(im.convert("L")).astype(float) / 255
        border = np.r_[g[0], g[-1], g[:, 0], g[:, -1]]
        g = g * a + np.median(border) * (1 - a) if a.min() < 1 else g
        im = Image.fromarray((g * 255).astype(np.uint8))
    s = min(1.0, max_side / max(im.size))
    if s < 1:
        im = im.convert("L").resize((int(im.size[0] * s), int(im.size[1] * s)), Image.LANCZOS)
    return np.array(im.convert("L")).astype(float) / 255


def ink_map(g, polarity="auto"):
    """1 = ink, 0 = background. polarity: auto | dark (dark ink) | light (light ink)."""
    if polarity == "auto":
        border = np.r_[g[0], g[-1], g[:, 0], g[:, -1]]
        polarity = "dark" if np.median(border) > 0.5 else "light"
    return (1 - g) if polarity == "dark" else g.copy()


class Frame:
    """Maps image pixels <-> unit disk. (cx, cy) = image point at the table centre,
    R = image pixels per table radius."""

    def __init__(self, cx, cy, R):
        self.cx, self.cy, self.R = float(cx), float(cy), float(R)

    def to_table(self, pxy):
        pxy = np.asarray(pxy, float)
        return np.column_stack([(pxy[:, 0] - self.cx) / self.R, -(pxy[:, 1] - self.cy) / self.R])

    def to_px(self, x, y):
        return self.cx + np.asarray(x) * self.R, self.cy - np.asarray(y) * self.R

    def px_per_mm(self):
        return self.R / st.SET["sand_radius_mm"]


def ink_mask(ink, thresh=0.5, min_area_frac=2e-5):
    m = (ink > thresh).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m)
    keep = np.where(stats[1:, 4] >= max(4, min_area_frac * m.size))[0] + 1
    return np.isin(lab, keep)


def frame_auto(ink, mode="contain", fill=0.955, center=None, zoom=1.0):
    """contain: the whole drawing fits (largest extent at `fill` of the radius).
    cover: the image's shorter side spans the table. center=(fx, fy) in 0..1 overrides."""
    H, W = ink.shape
    if mode == "cover":
        cx, cy, R = W / 2, H / 2, min(W, H) / 2
    else:
        m = ink_mask(ink)
        ys, xs = np.nonzero(m) if m.any() else np.nonzero(np.ones_like(ink))
        cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
        if center:
            cx, cy = center[0] * W, center[1] * H
        R = np.hypot(xs - cx, ys - cy).max() / fill
    if center and mode == "cover":
        cx, cy = center[0] * W, center[1] * H
    return Frame(cx, cy, R / zoom)


def sample(img, frame, x, y):
    px, py = frame.to_px(x, y)
    H, W = img.shape
    return map_coordinates(img, [np.clip(py, 0, H - 1), np.clip(px, 0, W - 1)], order=1, cval=0.0)


def auto_contrast(vals, lo_pct=8, hi_pct=97, detail=0.45):
    """Linear stretch blended with rank equalisation, so subtle differences inside a
    mostly-light or mostly-dark area (stipple, arms, texture) still show as ripple."""
    lo, hi = np.percentile(vals, [lo_pct, hi_pct])
    lin = np.clip((vals - lo) / max(hi - lo, 1e-3), 0, 1)
    if detail <= 0:
        return lin
    q = np.quantile(vals, np.linspace(0, 1, 257))
    eq = np.interp(vals, q, np.linspace(0, 1, 257))
    return np.clip((1 - detail) * lin + detail * eq * (lin > 0.02), 0, 1)


# ------------------------------------------------------------------ method: spiral
def spiral(ink, frame, texture="bold", pitch_mm=11.5, gain=1.0):
    """One squiggle spiral, centre -> rim. Ripple amplitude follows ink density.
    Best for tonal images, photos, big light/dark shapes. Track 0->1."""
    pitch = st.mm(pitch_mm)
    turns = int(round(1 / pitch))
    pitch = 1.0 / turns
    b = cv2.GaussianBlur(ink, (0, 0), max(0.5, pitch * frame.R * 0.45))
    u = np.linspace(0, turns, turns * 9000 + 1)
    phi = 2 * np.pi * u
    r0 = pitch * u
    x0, y0 = r0 * np.sin(phi), r0 * np.cos(phi)
    f = smoothstep(auto_contrast(sample(b, frame, x0, y0)) * gain)
    amp = np.minimum(0.48 * pitch * f, np.minimum(r0, 1 - r0))
    s = np.r_[0, np.cumsum(np.hypot(np.diff(x0), np.diff(y0)))]
    rr = r0 + amp * np.sin(2 * np.pi * s / lam("spiral", texture))
    xy = np.column_stack([rr * np.sin(phi), rr * np.cos(phi)])
    return xy, {"method": "spiral", "ripple_share": float((f > 0.15).mean()), "connectors_mm": []}


# ------------------------------------------------------------------ method: rows
def rows(ink, frame, texture="bold", spacing_mm=8.0, angle_deg=0.0):
    """Back-and-forth parallel rows joined along the rim; rows ripple over ink.
    Best when straight horizontal texture suits the subject (water, landscapes).
    SLOW: straight rows need lots of in/out motion. Track 1->1."""
    SP = st.mm(spacing_mm)
    b = cv2.GaussianBlur(ink, (0, 0), sigmaX=1.5 * frame.px_per_mm(), sigmaY=SP * frame.R * 0.35)
    allv = sample(b, frame, *np.random.default_rng(0).uniform(-0.7, 0.7, (2, 4000)))
    lo, hi = np.percentile(allv, [8, 97])
    parts, prev_end, rip = [], None, []
    ca, sa = math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg))
    for k, yr in enumerate(np.arange(1 - SP / 2, -1, -SP)):
        half = math.sqrt(max(1 - yr * yr, 0))
        x = np.linspace(-half, half, max(50, int(2 * half / st.mm(0.4))))
        if k % 2:
            x = x[::-1]
        xr, yrr = ca * x - sa * yr, sa * x + ca * yr
        f = smoothstep((sample(b, frame, xr, yrr) - lo) / max(hi - lo, 1e-3))
        rip.append(f > 0.15)
        y = yr + 0.47 * SP * f * np.sin(2 * np.pi * (x - x[0]) / lam("rows", texture))
        row = np.column_stack([ca * x - sa * y, sa * x + ca * y])
        rr = np.hypot(*row.T); row[rr > 1] /= rr[rr > 1][:, None]
        row[0] /= np.hypot(*row[0]); row[-1] /= np.hypot(*row[-1])
        if prev_end is not None:
            a0, a1 = math.atan2(*prev_end), math.atan2(*row[0])
            da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
            aa = a0 + da * np.linspace(0, 1, max(3, int(abs(da) / 0.01)))
            parts.append(np.column_stack([np.sin(aa), np.cos(aa)]))
        parts.append(row)
        prev_end = row[-1]
    return np.vstack(parts), {"method": "rows", "ripple_share": float(np.concatenate(rip).mean()),
                              "connectors_mm": []}


# ------------------------------------------------------------------ method: rings
def _radial_profile(mask, cx, cy, A=1440, smooth=7):
    H, W = mask.shape
    phis = np.linspace(-np.pi, np.pi, A, endpoint=False)
    rs = np.arange(0, np.hypot(H, W), 0.5)
    out = np.zeros(A)
    for i, p in enumerate(phis):
        px, py = cx + rs * np.sin(p), cy - rs * np.cos(p)
        ok = (px >= 0) & (px < W) & (py >= 0) & (py < H)
        v = np.zeros_like(rs, bool)
        v[ok] = mask[py[ok].astype(int), px[ok].astype(int)]
        out[i] = rs[np.where(v)[0].max()] if v.any() else 0
    k = np.ones(smooth) / smooth
    out = np.convolve(np.r_[out[-smooth:], out, out[:smooth]], k, "same")[smooth:-smooth]
    return phis, out


def rings(ink, frame=None, texture="bold", n_rings=9, inner_frac=0.16, gamma=1.35,
          wobble=0.35, center=None, seed=7):
    """Rippled rings that follow the drawing's own silhouette, then a solid rippled core
    that ends exactly at the centre (no stray finishing line). Best for tunnels,
    portals, eyes, tree rings, contour-like subjects. Track 1->0.
    center=(fx, fy) in 0..1 picks the rings' focus (default: silhouette centroid)."""
    m = ink_mask(ink, 0.5).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41)))
    n, lab, stats, cent = cv2.connectedComponentsWithStats(m)
    i = np.argmax(stats[1:, 4]) + 1
    sil = (lab == i).astype(np.uint8)
    ff = sil.copy(); mk = np.zeros((sil.shape[0] + 2, sil.shape[1] + 2), np.uint8)
    cv2.floodFill(ff, mk, (0, 0), 1); sil = (sil | (1 - ff)).astype(bool)
    H, W = ink.shape
    cx, cy = (center[0] * W, center[1] * H) if center else cent[i]
    phis, r_out_px = _radial_profile(sil, cx, cy)
    frame = Frame(cx, cy, r_out_px.max() / 0.985)   # outer ring nearly touches the rim: short entry
    r_out = r_out_px / frame.R
    r_in = r_out * inner_frac
    rng = np.random.default_rng(seed)
    WOB = [(f, rng.uniform(0, 6.28), rng.uniform(-1.2, 1.2)) for f in (3, 5, 8, 13)]

    def interp(prof, phi):
        return np.interp(np.mod(phi + np.pi, 2 * np.pi) - np.pi, phis, prof, period=2 * np.pi)

    i0 = int(np.argmax(r_out)); phi0 = phis[i0]

    def churn(ra_p, rb_p, turns, amp_frac, lamk, g=1.0, wob=0.0, phi_start=0.0, ease=0.08, end_zero=False):
        u = np.linspace(0, turns, int(turns * 6000) + 1)
        phi = phi_start + 2 * np.pi * u
        fr = (u / turns) ** g
        ra, rb = interp(ra_p, phi), (np.zeros_like(phi) if end_zero else interp(rb_p, phi))
        span = rb - ra
        fr2 = np.clip((u + 1) / turns, 0, 1) ** g
        spacing = np.maximum(np.abs(span * (fr2 - fr)), np.abs(span) / turns * 0.3)
        wv = sum(np.sin(f * phi + p + d * u) / (k + 1) for k, (f, p, d) in enumerate(WOB))
        base = ra + span * fr + wob * spacing * wv * np.sin(np.pi * np.clip(u / turns, 0, 1))
        xy = np.column_stack([base * np.sin(phi), base * np.cos(phi)])
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
        amp = amp_frac * spacing * np.clip(u / ease, 0, 1) * np.clip((turns - u) / ease, 0, 1)
        amp = np.minimum(amp, np.maximum(base, 0) * 0.9)
        rr = np.maximum(base + amp * np.sin(2 * np.pi * s / lam(lamk, texture)), 0)
        return np.column_stack([rr * np.sin(phi), rr * np.cos(phi)])

    entry = np.array([[math.sin(phi0), math.cos(phi0)]])
    ring_part = churn(r_out, r_in, n_rings, 0.27, "rings", g=1 / gamma, wob=wobble, phi_start=phi0)
    core_turns = max(3, int(math.ceil(r_in.max() * st.SET["sand_radius_mm"] / 6.0)))
    core = churn(r_in, None, core_turns, 0.45, "fill", phi_start=phi0 + 2 * np.pi * n_rings,
                 ease=0.02, end_zero=True)
    xy = np.vstack([entry, ring_part, core, [[0.0, 0.0]]])
    gap = (1 - r_out[i0]) * st.SET["sand_radius_mm"]
    return xy, {"method": "rings", "ripple_share": 0.9, "connectors_mm": [round(gap, 1)] if gap > 3 else [],
                "frame": [frame.cx, frame.cy, frame.R]}


# ------------------------------------------------------------------ method: trace
def _skeleton_tour(mask):
    from skimage.morphology import skeletonize
    from scipy.spatial import cKDTree
    sk = skeletonize(mask)
    pts = np.argwhere(sk)
    if len(pts) == 0:
        raise ValueError("nothing to trace: the image has no line work at this size")
    H, W = mask.shape
    idx = -np.ones(sk.shape, int); idx[sk] = np.arange(len(pts))
    nb = defaultdict(list)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == dx == 0:
                continue
            yy, xx = pts[:, 0] + dy, pts[:, 1] + dx
            ok = (yy >= 0) & (yy < H) & (xx >= 0) & (xx < W)
            j = np.full(len(pts), -1); j[ok] = idx[yy[ok], xx[ok]]
            for a in np.where(j >= 0)[0]:
                nb[a].append(int(j[a]))
    return pts, nb


def _prune(nb, L):
    removed = set()
    for _ in range(3):
        ends = [i for i in nb if i not in removed and len(set(nb[i]) - removed) == 1]
        for e in ends:
            path, prev, cur = [e], None, e
            while True:
                live = set(nb[cur]) - removed
                nx = [j for j in live if j != prev and j not in path]
                if len(live) >= 3 or not nx:
                    break
                prev, cur = cur, nx[0]; path.append(cur)
            if len(set(nb[cur]) - removed) >= 3 and len(path) - 1 < L:
                removed.update(path[:-1])
    return removed


def trace(ink, frame, texture="bold", hatch=True, spur_mm=4.0, min_feature_mm=3.0,
          thresh=0.3, endpoint="auto"):
    """Trace line art as ONE continuous path: a depth-first walk over the skeleton that
    retraces dead ends (invisible in sand), so no connector lines are drawn except the
    shortest joins between separate pieces. With hatch=True, thick ink (hatching, bold
    strokes) becomes a zigzag as wide as the stroke. Track 1->1 or 0->0."""
    from scipy.spatial import cKDTree
    # work at ~1 px per mm of table
    ppm = frame.px_per_mm()
    s = 1.0 / ppm
    H0, W0 = ink.shape
    small = cv2.resize(ink.astype(np.float32), (max(8, int(W0 * s)), max(8, int(H0 * s))), interpolation=cv2.INTER_AREA)
    fr = Frame(frame.cx * s, frame.cy * s, frame.R * s)
    H, W = small.shape
    m = (small > thresh).astype(np.uint8)
    n, lab, stt, _ = cv2.connectedComponentsWithStats(m)
    keep = np.where(stt[1:, 4] >= max(3, min_feature_mm ** 2))[0] + 1
    yy, xx = np.mgrid[0:H, 0:W]
    inside = np.hypot(xx - fr.cx, yy - fr.cy) < fr.R * 0.985
    mask = np.isin(lab, keep) & inside
    mask = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)).astype(bool)
    pts, nb = _skeleton_tour(mask)
    removed = _prune(nb, int(spur_mm))
    adj = {i: [j for j in nb[i] if j not in removed] for i in range(len(pts)) if i not in removed}
    # components + minimum-spanning connectors
    comp, cid = {}, 0
    for s0 in adj:
        if s0 in comp:
            continue
        stack = [s0]; comp[s0] = cid
        while stack:
            u = stack.pop()
            for v in adj[u]:
                if v not in comp:
                    comp[v] = cid; stack.append(v)
        cid += 1
    members = defaultdict(list)
    for i, c in comp.items():
        members[c].append(i)
    for c in [c for c, mm_ in members.items() if len(mm_) < 8]:
        for i in members.pop(c):
            adj.pop(i, None)
    cids = list(members)
    trees = {c: cKDTree(pts[members[c]]) for c in cids}
    edges = []
    for a in range(len(cids)):
        for b in range(a + 1, len(cids)):
            d, j = trees[cids[b]].query(pts[members[cids[a]]])
            k = int(np.argmin(d))
            edges.append((float(d[k]), members[cids[a]][k], members[cids[b]][j[k]], cids[a], cids[b]))
    edges.sort()
    parent = {c: c for c in cids}

    def find(c):
        while parent[c] != c:
            parent[c] = parent[parent[c]]; c = parent[c]
        return c

    connectors = []
    for d, i, j, ca, cb in edges:
        if find(ca) != find(cb):
            parent[find(ca)] = find(cb)
            adj[i].append(j); adj[j].append(i)
            connectors.append(round(d, 1))   # working image is ~1 px per mm
    ids = np.array(list(adj))
    rad = np.hypot(pts[ids, 1] - fr.cx, pts[ids, 0] - fr.cy) / fr.R
    if endpoint == "auto":
        endpoint = "rim" if (1 - rad.max()) <= rad.min() else "centre"
    root = int(ids[np.argmax(rad)] if endpoint == "rim" else ids[np.argmin(rad)])
    # depth-first tour (dead ends walked out and back)
    seq, seen = [root], {root}
    stack = [(root, iter(sorted(adj[root])))]
    while stack:
        u, it = stack[-1]
        v = next((v for v in it if v not in seen), None)
        if v is None:
            stack.pop()
            if stack:
                seq.append(stack[-1][0])
            continue
        seen.add(v); seq.append(v); stack.append((v, iter(sorted(adj[v]))))
    # hatch: zigzag as wide as the ink band, on first visits only
    dt = cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 3)
    first, seen2 = [], set()
    for v in seq:
        first.append(v not in seen2); seen2.add(v)
    amp = (np.clip(np.array([dt[pts[v][0], pts[v][1]] for v in seq]) - 1.3, 0, 6.0) * np.array(first)
           if hatch else np.zeros(len(seq)))
    P = np.column_stack([pts[seq][:, ::-1].astype(float), amp])
    d = np.hypot(*np.diff(P[:, :2], axis=0).T)
    sl = np.r_[0, np.cumsum(d)]
    ss = np.arange(0, sl[-1], 0.35) if sl[-1] > 0 else np.array([0.0])
    P = np.column_stack([np.interp(ss, sl, P[:, k]) for k in range(3)])
    for k, sg in ((0, 2.0), (1, 2.0), (2, 3.0)):
        P[:, k] = gaussian_filter1d(P[:, k], sg, mode="nearest")
    tx = np.gradient(gaussian_filter1d(P[:, 0], 4)); ty = np.gradient(gaussian_filter1d(P[:, 1], 4))
    nr = np.hypot(tx, ty) + 1e-9
    z = P[:, 2] * np.sin(2 * np.pi * ss / (LAMBDA["hatch"] * TEXTURE_SCALE.get(texture, 1.5)))
    coords = np.column_stack([P[:, 0] - ty / nr * z, P[:, 1] + tx / nr * z])
    xy = fr.to_table(coords)
    end = xy[0] / max(np.hypot(*xy[0]), 1e-9) if endpoint == "rim" else np.zeros(2)
    gap_mm = float(np.hypot(*(xy[0] - end)) * st.SET["sand_radius_mm"])
    xy = np.vstack([end, xy, end])
    return xy, {"method": "trace", "ripple_share": float((P[:, 2] > 0.5).mean()),
                "connectors_mm": connectors + ([round(gap_mm, 1)] if gap_mm > 3 else []),
                "endpoint": endpoint}


# ------------------------------------------------------------------ SVG + text -> trace
def svg_mask(path, px=1400, stroke_px=None):
    """Rasterise an SVG's paths into a stroke mask (then use trace)."""
    from svgelements import SVG, Path, Shape
    svg = SVG.parse(path)
    polys = []
    for el in svg.elements():
        if isinstance(el, Shape) and not isinstance(el, SVG):
            p = Path(el)
            for sub in p.as_subpaths():
                sp = Path(sub)
                L = sp.length(error=1e-3) or 0
                if L <= 0:
                    continue
                t = np.linspace(0, 1, max(8, int(L)))
                pts = np.array([(q.x, q.y) for q in (sp.point(tt) for tt in t) if q is not None])
                if len(pts) > 1:
                    polys.append(pts)
    if not polys:
        raise ValueError("no drawable paths found in the SVG")
    allp = np.vstack(polys)
    lo, hi = allp.min(0), allp.max(0)
    sc = (px * 0.9) / max(hi - lo)
    img = np.zeros((px, px), np.uint8)
    off = (px - (hi - lo) * sc) / 2
    sw = stroke_px or max(2, px // 300)
    for p in polys:
        q = ((p - lo) * sc + off).astype(np.int32)
        cv2.polylines(img, [q], False, 255, sw, cv2.LINE_AA)
    return img.astype(float) / 255


def text_mask(text, px=1400, font_path=None, stroke_frac=0.045):
    """Render text as single-stroke-friendly bold letters (centreline is traced)."""
    from PIL import ImageDraw, ImageFont
    fp = font_path or "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    lines = text.split("\n")
    size = int(px * 0.8 / max(len(max(lines, key=len)), 1) * 1.6)
    font = ImageFont.truetype(fp, size)
    img = Image.new("L", (px, px), 0)
    d = ImageDraw.Draw(img)
    bb = d.multiline_textbbox((0, 0), text, font=font, align="center")
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    sc = min(1.0, px * 0.82 / max(w, h))
    if sc < 1:
        font = ImageFont.truetype(fp, int(size * sc))
        bb = d.multiline_textbbox((0, 0), text, font=font, align="center")
        w, h = bb[2] - bb[0], bb[3] - bb[1]
    d.multiline_text(((px - w) / 2 - bb[0], (px - h) / 2 - bb[1]), text, fill=255, font=font, align="center")
    return np.array(img).astype(float) / 255


# ------------------------------------------------------------------ parametric patterns
def rose(k=7, wobble=0.0, turns=None):
    """r = |cos(k*theta)| style rose; ends at the rim. Track 1->1."""
    turns = turns or (1 if k % 1 == 0 and int(k) % 2 else 2)
    a = np.linspace(0, 2 * np.pi * turns, 20000 * turns)
    r = np.abs(np.cos(k * a)) * (1 - wobble) + wobble * np.abs(np.cos(k * a)) ** 0.5
    xy = np.column_stack([r * np.sin(a), r * np.cos(a)])
    return xy, {"method": "rose", "ripple_share": 0.0, "connectors_mm": []}


def spirograph(R=5, r=3, d=5, loops=None):
    """Hypotrochoid, normalised so its farthest point is the rim (starts there). 1->1."""
    from math import gcd
    loops = loops or r // gcd(R, r)
    t = np.linspace(0, 2 * np.pi * loops, 6000 * loops)
    x = (R - r) * np.cos(t) + d * np.cos((R - r) / r * t)
    y = (R - r) * np.sin(t) - d * np.sin((R - r) / r * t)
    xy = np.column_stack([y, x]) / (R - r + d)
    return xy, {"method": "spirograph", "ripple_share": 0.0, "connectors_mm": []}


def wave_spiral(turns=28, petals=7, depth=0.35, twist=0.0):
    """Archimedean spiral whose radius breathes in `petals` waves; centre -> rim. 0->1."""
    u = np.linspace(0, turns, turns * 3000 + 1)
    phi = 2 * np.pi * u
    pitch = 1.0 / turns
    r = pitch * u + depth * pitch * np.sin(petals * phi + twist * u) * np.minimum(u, turns - u).clip(0, 1)
    r = np.clip(r, 0, 1)
    xy = np.column_stack([r * np.sin(phi), r * np.cos(phi)])
    return xy, {"method": "wave_spiral", "ripple_share": 0.0, "connectors_mm": []}


# ------------------------------------------------------------------ choosing a method
def suggest_method(ink):
    """Heuristic: thin strokes -> trace; large solid/tonal areas -> spiral."""
    m = ink_mask(ink, 0.5)
    if m.mean() == 0:
        return "spiral"
    dt = cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 3)
    thick = (dt > 0.012 * max(ink.shape)).sum() / m.sum()     # share of ink in solid areas
    return "spiral" if (thick > 0.08 or m.mean() > 0.35) else "trace"

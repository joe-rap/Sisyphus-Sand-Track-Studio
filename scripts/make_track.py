#!/usr/bin/env python3
"""make_track.py: one command from image / SVG / text / pattern to a checked .thr.

Sisyphus-Sand-Track-Studio, MIT License, (c) 2026 Joe Rap (github.com/joe-rap)

Examples
  python make_track.py --image art.png --out out/                    # auto method
  python make_track.py --image art.png --method rings --texture both  # fine vs bold
  python make_track.py --svg drawing.svg
  python make_track.py --text "SISYPHUS"                              # single-stroke lettering
  python make_track.py --image map.png --method fill                  # solid silhouette
  python make_track.py --image map.png --centre-style fill \
         --ring-top "STARLIGHT CINEMA" --ring-bottom "MOVIE NIGHT!"  # badge
  python make_track.py --pattern rose --k 7
  python make_track.py --image photo.jpg --method spiral --fit cover --rotate 90

Prints the delivery block (time estimate + clickable upload link) and writes
<name>.thr, <name>.svg, <name>_preview.png, <name>_report.json
(+ <name>_texture_compare.png with --texture both).
"""
import argparse
import json
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sandtrack as st          # noqa: E402
import methods as M             # noqa: E402
import lettering as L           # noqa: E402

ASK_THRESHOLD = 0.15            # ask fine-vs-bold when at least this share of the path ripples


def _source_ink(args):
    if args.image:
        return M.ink_map(M.load_image(args.image), args.polarity)
    return M.svg_mask(args.svg)


def _centre(args):
    """Centre design for a badge: a path from its farthest point in to rho 0, or None."""
    cr = args.centre_radius
    if args.text:
        xy, meta = L.text_track(args.text.replace("\\n", "\n"), centre_radius=cr, style=args.letter_style,
                                wrap=not args.no_wrap)
        return xy[::-1], meta
    if not (args.image or args.svg):
        return None, {}
    ink = _source_ink(args)
    f = M.frame_auto(ink, "contain", fill=0.985, center=tuple(args.center) if args.center else None, zoom=args.zoom)
    frame = M.Frame(f.cx, f.cy, f.R / cr)
    if args.centre_style == "fill":
        return L.fill_inward(L.mask_polygons(ink, frame), style=args.fill_style)
    xy, meta = M.trace(ink, frame, hatch=not args.no_hatch, endpoint="centre")
    return np.vstack([xy[:1], L.to_farthest(xy[1:-1])])[::-1], meta


def build(args, texture):
    if args.ring_top or args.ring_bottom:
        centre, meta = _centre(args)
        ring, info = L.ring_tour(args.ring_top or "", args.ring_bottom or "", r_in_mm=args.ring_inner_mm,
                                 top_arc_deg=args.ring_arc, style=args.letter_style, upper=not args.keep_case,
                                 start="outer", end="in" if centre is not None else "far")
        meta = dict(meta)
        meta["connectors_mm"] = list(meta.get("connectors_mm", [])) + info.pop("connectors_mm")
        for k in ("fail", "warning"):
            if k in meta and k in info:
                info.pop(k)
        meta.update({"method": f"badge ({meta.get('method', 'text ring only')} + lettering ring)", "tol_mm": 0.2, **info})
        return L.badge(centre, ring, info), meta
    if args.pattern:
        fn = {"rose": lambda: M.rose(k=args.k),
              "spirograph": lambda: M.spirograph(args.R, args.r, args.d),
              "wave_spiral": lambda: M.wave_spiral(petals=args.k)}[args.pattern]
        return fn()
    if args.text and args.method in ("auto", "trace"):
        xy, meta = L.text_track(args.text.replace("\\n", "\n"), style=args.letter_style, wrap=not args.no_wrap)
        meta["tol_mm"] = 0.2
        return xy, meta
    if args.image or args.svg:
        ink = _source_ink(args)
    else:
        ink = M.text_mask(args.text)
    method = args.method
    if method == "auto":
        method = "trace" if (args.svg or args.text) else M.suggest_method(ink)
    center = tuple(args.center) if args.center else None
    if method == "rings":
        xy, meta = M.rings(ink, texture=texture, n_rings=args.rings, center=center)
    elif method == "fill":
        frame = M.frame_auto(ink, args.fit, fill=0.955, center=center, zoom=args.zoom)
        xy, meta = L.fill_inward(L.mask_polygons(ink, frame), style=args.fill_style)
        xy = np.vstack([L._calm_spiral(xy[0], 1.0)[::-1], xy])     # from the rim in, no line
        meta["tol_mm"] = 0.2
    else:
        fill = 0.985 if method == "trace" else 0.955
        frame = M.frame_auto(ink, args.fit, fill=fill, center=center, zoom=args.zoom)
        if method == "trace":
            xy, meta = M.trace(ink, frame, texture=texture, hatch=not (args.no_hatch or args.text))
        elif method == "rows":
            xy, meta = M.rows(ink, frame, texture=texture, spacing_mm=args.row_mm, angle_deg=args.row_angle)
        else:
            xy, meta = M.spiral(ink, frame, texture=texture)
    return xy, meta


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:48] or "track"


FILL_NOTE = {"wavy": "wavy rows, 8 mm apart", "straight": "straight rows, 4.8 mm apart"}


def compare_sheet(reps, outdir, name, kind="texture"):
    from PIL import Image, ImageDraw, ImageFont
    T, pad = 560, 20
    sheet = Image.new("RGB", (2 * T + 3 * pad, T + 90), "#14120e")
    d = ImageDraw.Draw(sheet)
    try:
        f1 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
        f2 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    except OSError:
        f1 = f2 = ImageFont.load_default()
    for i, (tex, rep) in enumerate(reps):
        im = Image.open(os.path.join(outdir, rep["name"] + "_preview.png"))
        w = im.size[0]
        crop = im.crop((int(w * .2), int(w * .2), int(w * .8), int(w * .8))).resize((T, T), Image.LANCZOS)
        x = pad + i * (T + pad)
        sheet.paste(crop, (x, pad))
        if kind == "fill":
            note = FILL_NOTE[tex]
        else:
            k = {"trace": "hatch", "rings": "rings", "rows": "rows"}.get(rep.get("method"), "spiral")
            note = "~%d mm waves" % round(M.LAMBDA[k] * M.TEXTURE_SCALE[tex])
        d.text((x, T + pad + 8), tex.upper(), fill="#e8dcc0", font=f1)
        d.text((x, T + pad + 38), f"{note}  ·  {st.hms(rep['estimate_s'])}", fill="#b9ab8c", font=f2)
    p = os.path.join(outdir, name + f"_{kind}_compare.png")
    sheet.save(p)
    return p


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=False)
    src.add_argument("--image"); src.add_argument("--svg"); src.add_argument("--text")
    src.add_argument("--pattern", choices=["rose", "spirograph", "wave_spiral"])
    ap.add_argument("--method", default="auto", choices=["auto", "trace", "spiral", "rings", "rows", "fill"])
    ap.add_argument("--texture", default=None, choices=["bold", "fine", "both"])
    ap.add_argument("--fit", default="contain", choices=["contain", "cover"])
    ap.add_argument("--zoom", type=float, default=1.0)
    ap.add_argument("--center", type=float, nargs=2, metavar=("FX", "FY"))
    ap.add_argument("--rotate", type=float, default=0.0, help="clockwise degrees on the table")
    ap.add_argument("--polarity", default="auto", choices=["auto", "dark", "light"])
    ap.add_argument("--rings", type=int, default=9)
    ap.add_argument("--row-mm", type=float, default=8.0); ap.add_argument("--row-angle", type=float, default=0.0)
    ap.add_argument("--no-hatch", action="store_true")
    ap.add_argument("--fill-style", default=None, choices=["wavy", "straight", "both"],
                    help="solid fills: wavy rows (most distinct, default) or straight rows; both = build a comparison")
    ap.add_argument("--letter-style", default="rail", choices=["rail", "stilts"],
                    help="rail: letters stand on the guide line; stilts: every letter 12 mm above it on a stem")
    ap.add_argument("--no-wrap", action="store_true", help="keep long text on the lines given")
    ap.add_argument("--keep-case", action="store_true", help="do not upper-case ring text")
    lt = ap.add_argument_group("badge: curved lettering around a centre design")
    lt.add_argument("--ring-top", help="text across the top, reads clockwise")
    lt.add_argument("--ring-bottom", help="text across the bottom, reads left to right")
    lt.add_argument("--ring-arc", type=float, default=170.0, help="degrees the top line may span (default 170)")
    lt.add_argument("--ring-inner-mm", type=float, default=270.0, help="baseline radius of the top line")
    lt.add_argument("--centre-style", default="trace", choices=["trace", "fill"])
    lt.add_argument("--centre-radius", type=float, default=0.6, help="centre design size, fraction of the radius")
    ap.add_argument("--k", type=float, default=7); ap.add_argument("--R", type=int, default=5)
    ap.add_argument("--r", type=int, default=3); ap.add_argument("--d", type=float, default=5)
    ap.add_argument("--name"); ap.add_argument("--out", default="out")
    ap.add_argument("--settings"); ap.add_argument("--erase-time"); ap.add_argument("--address")
    ap.add_argument("--speed-label"); ap.add_argument("--sand-diameter-in", type=float)
    a = ap.parse_args()
    if not (a.image or a.svg or a.text or a.pattern or a.ring_top or a.ring_bottom):
        ap.error("give --image, --svg, --text, --pattern or --ring-top/--ring-bottom")

    if a.settings:
        st.SET.update(st.load_settings(a.settings))
    st.configure(erase_time=a.erase_time, address=a.address, speed_label=a.speed_label,
                 sand_radius_mm=(a.sand_diameter_in * 25.4 / 2) if a.sand_diameter_in else None)
    base = a.name or slug(os.path.splitext(os.path.basename(a.image or a.svg or ""))[0] or a.text or a.pattern
                         or a.ring_top or a.ring_bottom)
    texture = a.texture or (st.SET["texture"] if st.SET["texture"] in ("bold", "fine") else "bold")
    uses_fill = a.method == "fill" or bool((a.ring_top or a.ring_bottom) and a.centre_style == "fill"
                                           and (a.image or a.svg))
    fill_set = st.SET.get("fill", "ask")
    ask_fill = uses_fill and a.fill_style is None and fill_set not in ("wavy", "straight")
    if a.fill_style is None:
        a.fill_style = fill_set if fill_set in ("wavy", "straight") else "wavy"
    if uses_fill and a.fill_style == "both":
        kind, variants = "fill", ["wavy", "straight"]
    else:
        kind, variants = "texture", (["fine", "bold"] if texture == "both" else [texture])

    reps = []
    for v in variants:
        if kind == "fill":
            a.fill_style = v
        tex = texture if kind == "fill" else v
        xy, meta = build(a, tex)
        name = base if len(variants) == 1 else f"{base}_{v}"
        meta["texture"] = tex
        rep = st.finish(name, xy, a.out, rotate_deg=a.rotate, tol_mm=meta.pop("tol_mm", 0.5), meta=meta)
        if rep.get("fail"):
            rep["ok"] = False
        if rep["type"].startswith("0") and rep.get("method") not in ("spiral",):
            rep["note"] = ("starts at the centre: after an Erase the ball is at the rim, so the table will draw a "
                           "line from the rim to the centre before this track unless the track covers it")
        reps.append((v, rep))
    if len(reps) == 2:
        reps[0][1]["compare_png"] = compare_sheet(reps, a.out, base, kind)
    for v, rep in reps:
        ask = rep.get("ripple_share", 0) >= ASK_THRESHOLD and st.SET["texture"] == "ask" and len(reps) == 1
        rep["ask_texture"] = bool(ask)
        rep["ask_fill"] = bool(ask_fill and len(reps) == 1)
        with open(os.path.join(a.out, rep["name"] + "_report.json"), "w") as f:
            json.dump(rep, f, indent=1)
        print(json.dumps({k: rep[k] for k in ("name", "ok", "type", "points", "file_kb", "estimate",
                                               "ripple_share", "connectors_mm", "cap_height_mm", "fill_style",
                                               "ask_texture", "ask_fill", "warning", "fail", "note") if k in rep}))
        print(st.output_block(rep))
        print()
    if not all(r["ok"] for _, r in reps):
        sys.exit("CHECK FAILED: do not upload. See the report.")


if __name__ == "__main__":
    main()

---
name: sisyphus-sand-track-studio
description: Turn images, drawings, SVGs, text or described ideas into checked .thr tracks for Sisyphus kinetic sand tables (and other theta-rho tables), with a sand-realistic preview, a real run-time estimate and a clickable upload link.
---

# Sisyphus Sand Track Studio

Turns an image, sketch, SVG, text or a described concept into a `.thr` track a Sisyphus
table can draw, plus a preview of how the sand will look, a real run-time estimate and
the upload link. Built and calibrated on a real 36" Sisyphus Metal Coffee Table.

**Trust:** the scripts only read input files and write output files. No network calls,
no telemetry, no obfuscated code. Dependencies: numpy, scipy, opencv-python-headless,
pillow, scikit-image, matplotlib, svgelements (only for SVG input).

## 0. Setup (once per session)

1. **Find the scripts.** They are in this skill's `scripts/` folder
   (`sandtrack.py`, `methods.py`, `make_track.py`). If this skill was saved without its
   folder, get them from https://github.com/joe-rap/Sisyphus-Sand-Track-Studio. Copy them
   into the working directory; run them from there.
2. **Install what's missing:** `pip install numpy scipy opencv-python-headless pillow scikit-image matplotlib svgelements`
   (add `--break-system-packages` where pip requires it).
3. **Settings.** Use, in order: values the user gives in chat → a `settings.json` next
   to the scripts → defaults. Pass them as flags (`--address`, `--erase-time`,
   `--speed-label`, `--sand-diameter-in`). Ask once, only if unknown and it matters:
   - **Table address**: default `http://sisyphus.local`; an IP like `http://192.168.1.50` is more reliable.
   - **Erase time**: stopwatch time of the factory **Erase** track at their usual speed.
     It is the speed setting; every estimate scales from it. Default `55:37`.
   - **Sand diameter**: default 27.25" (36" coffee tables). Ask for other models.

## 1. Understand the input

| Input | Do |
|---|---|
| Image / photo / scan | Look at it. Decide what must survive (subject, figure, horizon). |
| SVG | Use `--svg` (traced as line art). |
| Words to write | `--text "..."` (short; ≤ ~10 characters per line reads best). |
| A described idea ("a moon over waves", "something hypnotic") | Make **2–3 small concept previews** first: parametric patterns (`--pattern rose|spirograph|wave_spiral`, or your own maths) or an image/SVG you draw with code. Show them; let the user pick before building a long track. |

## 2. Choose the method

| Subject | Method | Track | Notes |
|---|---|---|---|
| Line art, ink, engravings, maps | `trace` | 1→1 or 0→0 | One continuous path; dead ends are retraced (invisible). Thick ink/hatching becomes zigzag as wide as the stroke. |
| Photos, tonal art, big light/dark shapes | `spiral` | 0→1 | One spiral that ripples where there is ink. Fastest rich method. |
| Tunnels, portals, eyes, tree rings, anything concentric | `rings` | 1→0 | Rippled rings follow the subject's own outline, then a solid rippled core ending exactly at the centre. |
| Horizontal subjects (water, horizons) | `rows` | 1→1 | Beautiful but **slow** (straight rows are in/out-heavy). Offer `spiral` as the faster alternative. |
| Geometry / generative | `--pattern` or custom maths | varies | Roses and spirographs are very fast. |

`--method auto` picks between `trace` and `spiral` only; choose `rings`/`rows` yourself.

## 3. The sand language and hard rules

- **Ink = rippled sand, background = calm grooves.** A fresh Erase leaves the whole table
  covered in fine concentric grooves (~5 mm apart), so contrast comes from *texture
  difference*, not from lines alone. "Ink" is whatever differs from the image border;
  flip with `--polarity light|dark`.
- **Detail limit:** features smaller than ~10 mm, or lines closer than ~5 mm, will not
  survive. Name them to the user *before* building ("the stars and the tiny figure
  will be lost unless I enlarge/crop") and offer a crop (`--center fx fy --zoom z`).
- **Every track starts and ends exactly at the centre or the rim** (the table refuses
  anything else). **The ends must land on drawn content or the rim, never on a new
  line across calm sand.** The methods do this; custom code must too.
- **No new connector lines across calm sand.** Prefer retracing existing lines. The
  report lists `connectors_mm`; any connector > 15 mm crossing calm sand → reframe,
  merge pieces, or tell the user exactly where the line will appear.
- Never past the rim; ≤ 25,000 points (aim ≤ 15,000); every line must parse
  (the scripts check all of this and print `CHECK FAILED` otherwise; never deliver a
  failed file).
- Orientation: theta 0 = the top of the picture = the table's 0° (Sandify's convention).
  If it appears rotated on the user's table, rebuild with `--rotate <clockwise degrees>`.

## 4. Build

```
python make_track.py --image IN.png --method spiral --out out [--fit contain|cover]
       [--center FX FY] [--zoom Z] [--rotate DEG] [--polarity auto|dark|light]
       [--texture bold|fine|both] [--address URL] [--erase-time MM:SS] [--speed-label "~27%"]
python make_track.py --svg IN.svg | --text "WORDS" | --pattern rose --k 7
```

For a **signature piece** (the user's own art, a gift, anything that must hold a small
key detail), write a short custom design script instead: import `methods` and
`sandtrack`, adjust the ink map (e.g. paint a small figure back in so it stays calm,
boost contrast per region, place the table centre on the subject), build the path, and
finish with `sandtrack.finish(name, xy, outdir, meta=...)`. Same checks, same outputs.

## 5. Check before showing anything

1. The report says `"ok": true`.
2. **Look at `<name>_preview.png` yourself** next to the source. Does the subject read?
   Is anything important lost? Any stray connector? Fix and rebuild before showing.
3. Run time: if over ~2 hours, say so and offer a faster variant (bold texture,
   `spiral` instead of `rows`, fewer rings, smaller rippled area).

## 6. Fine vs bold texture (ask only when it matters)

Ripple wavelength: **bold** (~10–12 mm waves, default, tested in real sand, reads from
across the room, ~30% faster) or **fine** (~7–8 mm, denser, more tonal).

- If the report has `"ask_texture": true` (≥15% of the path ripples) and the user has no
  standing preference, rebuild with `--texture both`, show `<name>_texture_compare.png`
  (this design, both textures, each with its run time) and ask **"Fine or bold?"**
- No answer / unattended → deliver **bold** and say so.
- The user can switch any time ("make it fine/bold") → rebuild, same composition.
- "Always fine/bold" → use it as a standing setting and stop asking.

## 7. Delivery (every time, in this order)

1. The preview image (and the source beside it when there is one).
2. The files: `<name>.thr` (to upload) and `<name>.svg` (opens in sandify.org for more effects).
3. The three-line block printed by `make_track.py`, verbatim:
   - `**Estimated time on <speed>, Erase = <time>: H:MM:SS** (±6%; the app's own timer may show much longer)`
   - `Track: <start> → <end> · N points · KB · run an Erase first`
   - `Upload: [address](address) → Settings → Advanced → Upload → wait for the thumbnail → Save`
4. One line on anything lost or approximated, if any.

## 8. Upload & play (tell users when they ask)

- The phone app cannot import files. Open the table's address **in a browser on the same
  Wi-Fi** → Settings → Advanced → Upload → wait for the thumbnail → **Save**.
- If `sisyphus.local` drops or won't load, use the table's IP (router app, or
  `ping -c 1 sisyphus.local` on a Mac).
- Put an **Erase** before each track in a playlist. To keep a finished picture, turn on
  **Pause between tracks** (Loop alone does not stop the next track).
- The app's countdown is reliable for spinning-heavy tracks (Erase) but can overstate
  ripple-heavy tracks by up to ~2.4×. Trust this skill's estimate.

## 9. Run-time model (for transparency)

Each segment takes as long as its slower axis: rotation and in/out motion are separate
speeds. Calibrated with a stopwatch on a 36" table: Erase 55:37 → rotation 0.141 rad/s;
a ripple-heavy track 46:32 → in/out ~7.4 mm/s. Both scale with the user's Erase time
(verified for rotation, assumed for in/out). Accuracy ≈ ±6%. Users who time other tracks
can improve it: see the README.

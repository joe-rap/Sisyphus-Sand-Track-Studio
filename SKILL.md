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
pillow, scikit-image, matplotlib, Hershey-Fonts (single-stroke lettering), svgelements
(only for SVG input).

## 0. Setup (once per session)

1. **Find the scripts.** They are in this skill's `scripts/` folder
   (`sandtrack.py`, `methods.py`, `lettering.py`, `make_track.py`). If this skill was saved without its
   folder, get them from https://github.com/joe-rap/Sisyphus-Sand-Track-Studio. Copy them
   into the working directory; run them from there.
2. **Install what's missing:** `pip install numpy scipy opencv-python-headless pillow scikit-image matplotlib Hershey-Fonts svgelements`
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
| Words to write | `--text "..."` (use `\n` for more lines; ≤ ~10 characters per line reads best). Follow **section 4 (Text)**. |
| Words around a picture (badge, party sign, gift) | `--ring-top` / `--ring-bottom` with an optional centre `--image/--svg/--text`. Follow **section 4 (Text)**. |
| A silhouette that should read as filled (map, icon, animal shape) | `--method fill` (or `--centre-style fill` inside a badge). **Ask which fill** (section 6). |
| A described idea ("a moon over waves", "something hypnotic") | Make **2–3 small concept previews** first: parametric patterns (`--pattern rose|spirograph|wave_spiral`, or your own maths) or an image/SVG you draw with code. Show them; let the user pick before building a long track. |

## 2. Choose the method

| Subject | Method | Track | Notes |
|---|---|---|---|
| Line art, ink, engravings, maps | `trace` | 1→1 or 0→0 | One continuous path; dead ends are retraced (invisible). Thick ink/hatching becomes zigzag as wide as the stroke. |
| Photos, tonal art, big light/dark shapes | `spiral` | 0→1 | One spiral that ripples where there is ink. Fastest rich method. |
| Tunnels, portals, eyes, tree rings, anything concentric | `rings` | 1→0 | Rippled rings follow the subject's own outline, then a solid rippled core ending exactly at the centre. |
| Horizontal subjects (water, horizons) | `rows` | 1→1 | Beautiful but **slow** (straight rows are in/out-heavy). Offer `spiral` as the faster alternative. |
| Filled silhouettes (maps, icons, shapes that should read filled in) | `fill` | 1→0 | Back-and-forth rows laid in strict sequence, then the outline traced once so the edge stays crisp. Two styles: **wavy** (most distinct, default) or **straight** (fine stripes). Ask the user, section 6. |
| Text | `--text`, `--ring-top/--ring-bottom` | 1→1 / 1→0 | Single-stroke lettering, see section 4 (Text). |
| Geometry / generative | `--pattern` or custom maths | varies | Roses and spirographs are very fast. |

`--method auto` picks between `trace` and `spiral` only; choose `rings`/`rows`/`fill` yourself.

## 3. The sand language and hard rules

- **What the sand really does** (measured on a test strip, ruler and photos, 36" table):
  - A fresh Erase leaves fine concentric grooves about **4.7 mm** apart.
  - **One pass of the ball leaves a trough about 12 mm wide** (roughly the ball's width)
    with a bright ridge on each side. Two lines closer than ~12 mm merge.
  - **A line shows at full strength whichever way it runs.** A ring is as visible as a
    spoke: a single concentric line does *not* melt into the Erase grooves. Guide lines,
    connectors and entry lines are all visible parts of the picture, so design them in.
  - **The ball trails its magnet by a few millimetres** (about 5), like a weight on a
    short string. Corners are cut, and a short out-and-back side stroke is barely drawn:
    a T bar 12 mm either side of its stem vanished completely and the T read as "I".
  - Re-ploughing a whole band with a tight spiral (~5 mm apart) gives even concentric
    grooves, slightly bolder than Erase: it reads as a calm textured band (seen in sand).
- **Ink = rippled sand, background = calm grooves.** Contrast comes from *texture
  difference* and from single bold lines. "Ink" is whatever differs from the image
  border; flip with `--polarity light|dark`.
- **Detail limit:** features smaller than ~12 mm, or lines closer than ~12 mm, will not
  survive. Name them to the user *before* building ("the stars and the tiny figure
  will be lost unless I enlarge/crop") and offer a crop (`--center fx fy --zoom z`).
- **Start where the ball is.** The factory Erase ends at the **rim**. A track that starts
  at the centre makes the table carry the ball from rim to centre first, which draws a
  long line across the fresh sand. Text, fills and badges therefore start at the rim.
  For any other track whose report says `"note": "starts at the centre..."` (and that
  does not cover the whole table, as `spiral` does), warn the user about that line or
  rebuild it to start at the rim.
- **Every track starts and ends exactly at the centre or the rim** (the table refuses
  anything else). **The ends must land on drawn content or the rim, never on a new
  line across calm sand.** The methods do this; custom code must too.
- **No new connector lines across calm sand.** Prefer retracing existing lines. The
  report lists `connectors_mm`; any connector > 15 mm crossing calm sand → reframe,
  merge pieces, or tell the user exactly where the line will appear.
- Never past the rim; ≤ 25,000 points (aim ≤ 15,000); every line must parse
  (the scripts check all of this and print `CHECK FAILED` otherwise; never deliver a
  failed file).
- **Orientation:** theta 0 = the top of the picture = the table's 0° (Sandify's
  convention). Which side of the room that is depends on how the table stands. If
  pictures face the wrong way for the people looking at them, set `view_rotation_deg`
  in `settings.json` once (clockwise degrees; **180** if designs read upside down from
  the main seat) and every track is turned from then on; the preview still shows the
  picture upright, as seen from that seat. `--rotate <clockwise degrees>` turns a single
  track on top of that. Ask the user which side they view from the first time a design
  has a clear top and bottom.
- **Orientation only holds with Force Orientation on.** The table has a per-track
  setting, **Force Orientation** ("makes the track always play with the same up
  direction"). It is off by default, and with it off the table starts the track at
  whatever angle the ball is at, so the same file can come out at any angle and no
  rotation in the file can correct it (seen on a real table: three tracks with the same
  180° turn came out at three different angles). Every track with words or a clear top
  must be played with it ticked; say so at every delivery.
- **Never assume which way 0° faces: measure it.** For a new table, or after one is
  moved, run `python orientation_test.py` (an arrow pointing to the picture's top plus
  the word UP, built with no rotation), have the user play it with Force Orientation on
  and say where the arrow points from their main seat. Arrow away from them → 0;
  toward them → 180; to their right → 270; to their left → 90. Save the result as
  `view_rotation_deg`. If pictures come out turned, check Force Orientation first, then
  re-run the test; do not change the rotation on a guess.

## 4. Build

```
python make_track.py --image IN.png --method spiral --out out [--fit contain|cover]
       [--center FX FY] [--zoom Z] [--rotate DEG] [--polarity auto|dark|light]
       [--texture bold|fine|both] [--address URL] [--erase-time MM:SS] [--speed-label "~27%"]
python make_track.py --svg IN.svg | --text "WORDS" | --pattern rose --k 7
python make_track.py --image IN.png --method fill [--fill-style wavy|straight|both]
python make_track.py [--image IN.png --centre-style fill|trace --centre-radius 0.6] \
       --ring-top "TOP" --ring-bottom "BOTTOM" [--ring-arc 170] [--ring-inner-mm 270]
```

### Text (always, for any words in a track)

Text is the easiest thing to make unreadable in sand. These rules are built into
`lettering.py` and were checked on a real sand test; keep them in custom code too.

- **Single-stroke font, drawn in vector.** Letters come from a plotter font (Hershey
  "futural"), one clean line per stroke, walked as a graph (the approach of Sandify's
  FancyText). Never thin a bold outline font to a centre line, and never rasterise
  lettering: both blur it.
- **Plain standalone print standing on a guide line.** Letters stand directly on a ruled
  baseline (straight text) or a ring (curved text). The guide line is clearly visible in
  sand and is what joins the letters, so words are drawn in one pass with no stray lines
  and it closes the bottoms of O, U, C, S cleanly. Never join letters to each other and
  do not put letters on stems: both were tested and read worse. The one adjustment: a
  letter whose bottom stroke would lie on the guide line (L, E, Z, D, B, 2) keeps its
  cap line but has its bottom raised 11 mm on a short stem.
- **Size for a 12 mm line:** cap height **≥ 35 mm** (40 mm was tested and reads well;
  the report gives `cap_height_mm`, a `warning` under 35 and **fails under 30**). Long
  straight text is re-broken into more lines automatically (`--no-wrap` to keep the
  user's lines). If a ring line is too long, shorten it; say so before building.
- **Room between strokes:** letter spacing is the same on every line and wide enough
  that neighbouring letters do not merge; W and M are drawn wider; ≥ 14 mm between
  letter tops and any other line.
- **Side strokes must be long.** A side stroke only reads if the ball ends up at least
  ~18 mm from the stem's centre (one line-width clear of the stem's own trough). So T,
  E, F, L and G are drawn with longer arms than the font's, and every free stroke end is
  extended 5 mm to make up for the ball's lag. In custom lettering or line art, treat any
  dead-end branch shorter than ~25 mm as lost.
- **Punctuation:** dots are small loops the ball turns into a round pit; "!" is a wedge
  over a dot; a comma is a dot with a tail (all seen in sand; they read, small).
- **Curved text (badges):** `--ring-top` reads clockwise across the top, standing on the
  inner ring; `--ring-bottom` reads left to right along the bottom, tops toward the
  centre. Ring text is upper-cased (`--keep-case` to stop that). The band sits as far out
  as the table allows, the top line spans ≤ 170° (`--ring-arc`), and four-point stars in
  the side gaps tie the two rings together. Both rings are visible: they are the badge's
  border.
- **Check text at high resolution:** render `sandtrack.preview(..., px=2400)` and crop
  the lettering; check every letter (E vs F, L vs I, T bars, O vs Q, W and M, dots).

```
python make_track.py --text "HAPPY\nBIRTHDAY!"
python make_track.py --image map.png --centre-style fill --ring-top "STARLIGHT CINEMA" --ring-bottom "MOVIE NIGHT!"
python make_track.py --ring-top "TOP LINE" --ring-bottom "BOTTOM LINE"          # lettering only
```

In custom scripts: `lettering.text_track`, `lettering.ring_tour`, `lettering.fill_inward`,
`lettering.badge(centre_in, ring, info)` (centre path runs from its farthest point in to
rho 0; `fill_inward` does that, other paths can be reversed).

For a **signature piece** (the user's own art, a gift, anything that must hold a small
key detail), write a short custom design script instead: import `methods` and
`sandtrack`, adjust the ink map (e.g. paint a small figure back in so it stays calm,
boost contrast per region, place the table centre on the subject), build the path, and
finish with `sandtrack.finish(name, xy, outdir, meta=...)`. Same checks, same outputs.

## 5. Check before showing anything

1. The report says `"ok": true`.
2. **Look at `<name>_preview.png` yourself** next to the source. Does the subject read?
   Is anything important lost? Any stray connector? Fix and rebuild before showing.
   For text, also check a high-resolution crop (section 4, Text) and every letter:
   E vs F, L vs I, T bars, O vs Q, dots present.
   The preview is calibrated to photos of real sand (12 mm lines over Erase grooves,
   the ball trailing its magnet); it is still a model, so say so when a detail is
   borderline. If a letter's arm looks stubby in the preview it will be gone in sand.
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

### Fill style (ask whenever a shape is filled)

A filled shape can be drawn two ways, and they look very different in sand:
**wavy** rows (8 mm apart with a ripple: a texture clearly unlike the Erase grooves, the
most distinct, default) or **straight** rows (4.8 mm apart: fine stripes, quieter; the
shape then relies on its outline).

- If the report has `"ask_fill": true` (a fill was used and the user has no standing
  choice), rebuild with `--fill-style both`, show `<name>_fill_compare.png` (this design
  both ways, each with its run time) and ask **"Wavy or straight fill?"**
- No answer / unattended → deliver **wavy** (the most distinct) and say so.
- The user can switch any time; "always wavy/straight" → save it as `"fill"` in
  `settings.json` and stop asking.

## 7. Delivery (every time, in this order)

1. The preview image (and the source beside it when there is one).
2. The files: `<name>.thr` (to upload) and `<name>.svg` (opens in sandify.org for more effects).
3. The three-line block printed by `make_track.py`, verbatim:
   - `**Estimated time on <speed>, Erase = <time>: H:MM:SS** (±6%; the app's own timer may show much longer)`
   - `Track: <start> → <end> · N points · KB · run an Erase first`
   - `Upload: [address](address) → Settings → Advanced → Upload → wait for the thumbnail → Save → in the track's settings tick **Force Orientation**`
4. One line on anything lost or approximated, if any.

## 8. Upload & play (tell users when they ask)

- The phone app cannot import files. Open the table's address **in a browser on the same
  Wi-Fi** → Settings → Advanced → Upload → wait for the thumbnail → **Save**.
- If `sisyphus.local` drops or won't load, use the table's IP (router app, or
  `ping -c 1 sisyphus.local` on a Mac).
- After saving, open the track's settings on the table and tick **Force Orientation**
  for anything with words or a clear top and bottom. Without it the picture comes out
  at an unpredictable angle.
- Every track needs an Erase first: either tick **Erase Before Playing** in the track's
  settings, or put an **Erase** before it in the playlist. Not both, or the table
  erases twice. To keep a finished picture, turn on **Pause between tracks** (Loop
  alone does not stop the next track).
- The app's countdown is reliable for spinning-heavy tracks (Erase) but can overstate
  ripple-heavy tracks by up to ~2.4×. Trust this skill's estimate.

## 9. Run-time model (for transparency)

Each segment takes as long as its slower axis: rotation and in/out motion are separate
speeds. Calibrated with a stopwatch on a 36" table: Erase 55:37 → rotation 0.141 rad/s;
a ripple-heavy track 46:32 → in/out ~7.4 mm/s. Both scale with the user's Erase time
(verified for rotation, assumed for in/out). Accuracy ≈ ±6%. Users who time other tracks
can improve it: see the README.

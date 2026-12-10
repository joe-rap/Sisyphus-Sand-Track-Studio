# Changelog

## v1.1 (2026-12-10): legible text, solid fills, badges

Built after a real job: a watch-party sign whose first version had unreadable lettering.

### Text is now always legible
- **Single-stroke font.** Text is drawn with the Hershey "futural" plotter font: one clean
  line per stroke. The old approach (bold outline font thinned to a centre line) turned
  letters into blobs in sand. New dependency: `Hershey-Fonts`.
- **Sized for sand.** Letters are made as large as the space allows, and the report gives
  `cap_height_mm` with a `warning` under 35 mm.
- **No stray lines, no lost strokes.** Letters stand 10 mm above a guide rail. Letters with a
  foot get one short stub to the rail; round letters join their neighbour at the baseline
  (a stub under an O reads as a Q); comma tails run on to the rail. Baseline strokes never
  sit on the rail, so E stays E and L stays L.
- **Clearance.** At least 14 mm between letter tops and any other line, so T bars and the
  tops of O no longer merge into guide lines.
- **Real dots.** Dots on ! ? i : ; are drawn as tiny loops that the ball turns into a
  round dot (before, they were dropped as specks).
- **Straight text** (`--text`, `\n` for more lines) stands on ruled baselines that run to
  the rim, joined along the rim, so every word is drawn in one pass.

### New: curved text and badges
- `--ring-top` (reads clockwise across the top) and `--ring-bottom` (reads left to right
  along the bottom, tops toward the centre), with stars in the side gaps.
- The band sits as far out as the table allows and the top line spans at most 170°
  (`--ring-arc`), so letters are as big as possible and the end letters are not sideways.
- Optional centre design: `--image` / `--svg` / `--text`, drawn as line art
  (`--centre-style trace`) or solid (`--centre-style fill`), sized with `--centre-radius`.
- Moves between the centre, the lettering and the rim are erase-style spirals, so they melt
  into the Erase background instead of leaving lines.

### New: solid fills
- `--method fill`: silhouettes are ploughed with back-and-forth rows one groove apart.
  Moves between rows run along the outline, which is traced last so the edge stays crisp.
  Several separate shapes are handled; the short joins between them are reported.

### Docs and checks
- `SKILL.md` has a new **Text** section with the rules above, and the check step now asks
  for a high-resolution look at lettering (E/F, L/I, T bars, O/Q, dots).
- New examples: `text_two_lines`, `crescent_fill`, `badge_movie_night`. All 10 examples
  pass `examples/build_examples.py`.

## v1.0 (2026-12-08): first release
- Image, SVG, text and pattern input; trace, spiral, rings and rows methods.
- Sand-realistic preview, firmware-format checks, stopwatch-calibrated run-time estimate,
  fine vs bold ripple texture, clickable upload link.

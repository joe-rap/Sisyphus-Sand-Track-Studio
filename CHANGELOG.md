# Changelog

## v1.2.2 (2026-12-16): Force Orientation

- Found on a real table: a track only keeps its direction when **Force Orientation** is
  ticked in that track's settings on the table. With it off, the table draws the track at
  whatever angle the ball happens to be, so no rotation in the file can fix it (three
  tracks built with the same 180° turn came out at three different angles).
- The upload line every delivery prints now ends with "tick Force Orientation".
- New `scripts/orientation_test.py`: a short track (an arrow and the word UP, built with
  no rotation). Play it with Force Orientation on, see where the arrow points, and set
  `view_rotation_deg` from that instead of guessing.
- Upload notes now cover **Erase Before Playing** versus an Erase in the playlist.

## v1.2.1 (2026-12-13): standing table orientation

- New `view_rotation_deg` in `settings.json`: turns every track clockwise by that amount,
  so designs face the seat you view them from (use `180` if they read upside down). The
  preview keeps showing the picture upright, as seen from that seat. `--rotate` still
  turns a single track.

## v1.2 (2026-12-13): letters that survive the ball's lag

The first full badge run in sand showed every **T reading as "I"** and **G as "C"**: the
track contained the T bars, but the table never really drew them.

- **Cause, measured from the photos:** the ball trails its magnet by a few millimetres and
  its trough is 12 mm wide, so a short out-and-back side stroke (a T bar 12 mm either side
  of the stem) barely moves the ball off the stem.
- **Fix in the lettering:** T, E, F, L and G are drawn with arms that reach at least 18 mm
  from the stem, and every free stroke end is extended 5 mm to make up for the lag.
- **Fix in the preview:** it now moves the ball like a weight on a short string behind the
  magnet (`lag_mm`, default 5), so a stroke that will not survive looks stubby or missing
  in the preview too. The old preview showed those T bars as if they were fine.
- **Confirmed in sand by the same run:** wavy fill, visible guide rings, four-point stars,
  dots, commas and "!", wider W and M, the rim start (no transit line), and the tight
  spiral bands between parts (they read as a calm, slightly bolder ring texture).
- `SKILL.md`: new rule that a dead-end side stroke shorter than ~25 mm is lost.

## v1.1 (2026-12-10): legible text, filled shapes, badges, calibrated to real sand

Built after a real job (a party sign whose first lettering was unreadable), then
checked with an independent design review and a **sand test strip**: the same word drawn
two ways and two fill swatches, photographed with a ruler.

### What the sand test showed (and what changed because of it)
- **One pass of the ball leaves a trough about 12 mm wide**, not ~5 mm. Erase grooves are
  4.7 mm apart. The preview now draws 12 mm lines over the Erase grooves and looks like
  the photos; the detail limit in `SKILL.md` is now ~12 mm.
- **A line is fully visible whichever way it runs.** A ring does not melt into the Erase
  grooves, so guide lines are visible parts of the design. Letters standing directly on
  a visible guide line read best; letters on stems or joined to each other read worse.
- **Wavy fill rows read as "filled"; straight rows read as fine stripes.** Wavy is the
  default and the skill asks the user which they want.
- **The factory Erase ends at the rim.** A track that starts at the centre makes the
  table draw a long transit line across the fresh sand first. Text, fills and badges now
  start at the rim, and other centre-start tracks carry a note in their report.

### Text
- **Single-stroke plotter font** (Hershey "futural"), built **in vector**: strokes and
  guide lines are walked as a graph with drawn lines retraced instead of new ones added
  (the approach of Sandify's FancyText shape). Straight strokes are straight and corners
  sharp. New dependency: `Hershey-Fonts`.
- Letters stand on a ruled baseline or ring. Only letters whose bottom stroke would lie
  on it (L, E, Z, D, B, 2) have that stroke raised, so E stays E and L stays L.
- Sized for a 12 mm line: warning under 35 mm cap height, **check fails under 30 mm**;
  long straight text wraps onto more lines; W and M are drawn wider; the same letter
  spacing on every line.
- Punctuation redrawn for the ball: dots are small loops, "!" is a wedge over a dot.
- `--text` with `\n` for lines; `--no-wrap`, `--keep-case`.

### Curved text and badges
- `--ring-top` (reads clockwise across the top) and `--ring-bottom` (reads left to right
  along the bottom), framed by two rings and tied together by four-point stars.
- Optional centre design: `--image` / `--svg` / `--text`, as line art or filled
  (`--centre-style trace|fill`, `--centre-radius`).
- Track order: rim → lettering → centre design → ends at the centre. The parts are
  joined by tight erase-style spirals.

### Filled shapes
- `--method fill` with `--fill-style wavy|straight|both`. Rows are laid in strict
  sequence so the texture is even, then the outline is traced once so the edge is crisp
  (fixes a bug that left half the outline undrawn on some shapes).
- `--fill-style both` builds `<name>_fill_compare.png`; the report's `ask_fill` tells
  the assistant to ask "Wavy or straight fill?". `"fill"` in `settings.json` stores a
  standing choice.

### Checks and docs
- Fixed: a one- or two-letter ring line produced a scribble that passed the checks.
- `SKILL.md`: measured sand facts, a Text section, the fill question, the start-at-the-rim
  rule, and a high-resolution lettering check.
- New examples: `text_two_lines`, `crescent_fill`, `badge_movie_night`. All 10 pass
  `examples/build_examples.py`.

### Not yet verified in sand (at v1.1)
- The run-time estimate for designs with many straight lines (one loosely timed run came
  out longer than estimated). The spiral bands and punctuation were confirmed in v1.2.

## v1.0 (2026-12-08): first release
- Image, SVG, text and pattern input; trace, spiral, rings and rows methods.
- Sand-realistic preview, firmware-format checks, stopwatch-calibrated run-time estimate,
  fine vs bold ripple texture, clickable upload link.

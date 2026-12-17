# Sisyphus Sand Track Studio

Turn images, drawings, SVGs, text, or a described idea into tracks for a
**Sisyphus kinetic sand table**, using Claude.

![Example tracks](examples/gallery.png)

## About

**Sisyphus Sand Track Studio** is a skill for Claude that turns your art into motion. Give it
an image, a sketch, an SVG, a few words or just an idea, and it designs a track for a
Sisyphus kinetic sand table. It checks the file against the table's rules, shows a preview
of how the finished sand will look, tells you how long the table will take to draw it, and
hands you a link to upload it.

**The table.** Sisyphus kinetic sand tables are made by **Sisyphus Industries**, founded by
artist Bruce Shapiro. This skill was built and calibrated on a **Sisyphus 36" Metal Coffee
Table** with a walnut finish: a round steel-framed table with 27¼" of fine sand under
tempered glass and RGBW lighting around the edge. The tracks work on any Sisyphus table,
and on other "theta-rho" sand tables.

**How the ball draws.**
- **The mechanism:** under the sand, a small two-motor robot arm moves a magnet. One motor
  spins the arm around the center; the other slides the magnet in and out along it.
- **The ball:** the magnet drags a steel ball (about ½" on this table) through the sand
  above it, leaving a groove.
- **The track file:** a `.thr` file is a list of angle and distance points, and the table
  glides from point to point.
- **Speed:** spinning is fast, but moving in and out is much slower, which is why
  ripple-heavy designs take longer.
- **Erasing:** an Erase track spirals the ball over the whole table, smoothing everything
  for the next drawing.

**What this skill adds.** It translates art into that motion. Light and dark become rippled
and calm sand, line drawings become one continuous path that never draws stray connecting
lines, and every run time is measured with a stopwatch on a real table, not guessed.

## What it does

You describe or drop in an image. Claude:

1. Picks the right drawing method for it: line tracing, a rippled spiral, shaped rings,
   rows, solid fills, geometric patterns, or clean single-stroke lettering (straight or
   curved around a picture, like a badge).
2. Builds a `.thr` track and checks it against the table's rules.
3. Shows a preview of how the finished sand will look.
4. Tells you the **real** run time at your table's speed.
5. Gives you a clickable link to upload the track.

It was built and calibrated on a real 36" Sisyphus Metal Coffee Table, with photos of the
results and stopwatch timings, not guesses.

## What this skill does and doesn't do

- ✅ Reads the image, SVG, or text you give it and writes track files, previews, and a report.
- ✅ Plain, readable Python: four short scripts in `scripts/`.
- ❌ Makes **no network calls**: no telemetry, no uploads, nothing sent anywhere.
- ❌ Doesn't touch your table. You upload the finished file yourself.
- ❌ No encoded or obfuscated code, and no binaries.

Check it yourself: `grep -rnE "requests|urllib|socket|http.client|base64|eval\(|exec\(" scripts/`
returns nothing.

## Install

**Claude (claude.ai or the desktop app):** download this repo as a ZIP and add it under
Settings → Capabilities → Skills. The scripts need Python packages, which Claude installs
the first time the skill runs:

```
pip install numpy scipy opencv-python-headless pillow scikit-image matplotlib svgelements
```

**Claude Code:** clone the repo into `~/.claude/skills/Sisyphus-Sand-Track-Studio`.

**Standalone (no Claude):** `python scripts/make_track.py --help`

## Use

Ask Claude things like:

- "Turn this drawing into a Sisyphus track" (attach the image)
- "Make a track of the word *SOLSTICE*"
- "A badge: a filled moon in the middle, *STARLIGHT CINEMA* across the top, *MOVIE NIGHT!* along the bottom"
- "Something hypnotic with seven petals, under 30 minutes"
- "Make it fine instead of bold" / "Rotate it 90°"

Every result ends with:

```
Estimated time on ~27% speed, Erase = 55:37: 0:46:32 (±6%)
Track: rim → centre · 3,653 points · 60 KB · run an Erase first
Upload: http://sisyphus.local → Settings → Advanced → Upload → wait for the thumbnail → Save → in the track's settings tick Force Orientation
```

## Settings

Copy `settings.example.json` to `settings.json`, or just tell Claude these values.

| Setting | Meaning | Default |
|---|---|---|
| `address` | Your table's web address. An IP address is the most reliable. | `http://sisyphus.local` |
| `erase_time` | Stopwatch time of the factory **Erase** track at your usual speed. This is how the skill knows your speed. | `55:37` |
| `speed_label` | Optional label for the estimate line, e.g. `"~27%"`. | empty |
| `sand_radius_mm` | Visible sand radius. The 36" coffee tables have 27.25" of sand, which is 346 mm. | `346` |
| `texture` | `ask`, `bold` or `fine` | `ask` |
| `fill` | Filled shapes: `ask`, `wavy` or `straight` | `ask` |
| `view_rotation_deg` | Turns every track clockwise so pictures face where you sit. Measure it with `scripts/orientation_test.py`; it only takes effect when **Force Orientation** is ticked for the track on the table. | `0` |

**Getting pictures the right way up:** on the table, each track has a **Force
Orientation** setting, off by default. With it off the table draws a track at whatever
angle the ball happens to be, so words and pictures come out turned by a different amount
every time. Tick it for every track with a clear top. Then run
`python scripts/orientation_test.py` once, play the result with Force Orientation on, and
set `view_rotation_deg` from where its arrow points (the script prints the table).

**Calibrating your speed:** play the factory Erase and time it with a stopwatch, from
when the ball starts moving to when it stops. Enter that time. That's the whole
calibration.

## How it works (short version)

- `.thr` files list pairs of angle and radius. The table moves both linearly between
  points, so every segment is a tiny spiral. The scripts keep only the points needed to
  stay within 0.5 mm of the intended path.
- **Sand language:** ink becomes rippled sand and background becomes calm grooves.
  Contrast comes from texture, because a freshly erased table is already covered in
  fine grooves.
- **Hard rules:** every track starts and ends exactly at the center or the rim. No new
  connector lines are drawn across calm sand; dead ends are retraced instead. The ball
  never goes past the rim, and files stay under 25,000 points.
- **Text:** letters are drawn with a single-stroke plotter font, at least 35 mm tall,
  standing on a visible guide line so the ball writes every word in one pass without
  stray lines. See `SKILL.md`, section 4 (Text).
- **Measured, not guessed:** a test strip photographed with a ruler showed that one pass
  of the ball leaves a trough about 12 mm wide and that Erase grooves are 4.7 mm apart.
  The preview and every size rule are built on those numbers.
- **Run time:** spinning and in-and-out motion are separate speeds. The app's own
  countdown can overstate ripple-heavy tracks by about 2.4×, so trust the skill's estimate.

## What's new

**v1.2 (Dec 2026): letters that survive the ball.** A real run showed T reading as "I":
the ball trails its magnet, so short side strokes were never drawn. Letter arms are now
longer and the preview models the lag, so it shows what the sand will show.

**v1.1 (Dec 2026): legible text, filled shapes, badges, calibrated to real sand.** Text
uses a single-stroke plotter font sized for the ball, curved text rings frame a centre
picture, silhouettes can be filled (wavy or straight rows), and the preview now matches
photos of a real table. Full notes in [`CHANGELOG.md`](CHANGELOG.md).

## Help improve the timing model

The in-and-out speed is measured on one table at one speed. If you time a track and its
Erase, open an issue with:
- the table model,
- the Erase time,
- the track name,
- your stopwatch time,

and the model will get better for everyone.

## Repo layout

```
SKILL.md                    instructions Claude follows
scripts/sandtrack.py        geometry, simplifier, checks, preview, run-time model, export
scripts/methods.py          trace / spiral / rings / rows / SVG / patterns
scripts/lettering.py        single-stroke text, curved text rings, solid fills, badges
scripts/make_track.py       one-command CLI
examples/build_examples.py  rebuilds the generic examples (also the regression test)
settings.example.json
CHANGELOG.md                what changed, version by version
```

## Credits & license

Created by **Joe Rap** ([@joe-rap](https://github.com/joe-rap)), built with Claude.
MIT License (see `LICENSE`). Uses the theta-rho conventions of
[Sandify](https://github.com/jeffeb3/sandify). Not affiliated with Sisyphus Industries.

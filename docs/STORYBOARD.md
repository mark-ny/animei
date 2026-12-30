# Artist storyboard and shot review

Use the storyboard tool to review **actual composited timeline frames** before
committing to a full render. It pairs a readable contact sheet with a JSON
planning sidecar. It is deliberately a local review tool, not an image model,
automatic director or desktop editor.

## Review a sequence

From the repo root (with Pillow installed), make the original demonstration
sequence, add an incoming six-frame dissolve, and create the sheet:

```sh
python examples/timeline_demo.py renders/trail-signal
python -m anime_engine.timeline dissolve renders/trail-signal/project.json --shot lantern-detail --frames 6 --out renders/trail-signal/dissolve.json
python -m anime_engine.storyboard renders/trail-signal/dissolve.json --out renders/trail-review
```

Open `renders/trail-review/sheet.png` in your local image viewer. Each card
shows the selected shot ID, exact timeline frame/timecode, and source frame.
Gold cards show a real dissolve composite with both source-frame numbers and
exact fractional mixing weights. Teal cards show a clean representative shot
frame without dissolve contamination.

The overview mode uses one middle frame in each shot's **pure** range, plus
one representative frame for every selected incoming dissolve. To review the
start, middle and payoff of every shot, use beats mode:

```sh
python -m anime_engine.storyboard renders/trail-signal/dissolve.json --mode beats --out renders/trail-beats
```

For shot-specific review, pass `--shot` once or more. Selection keeps timeline
order and retains an incoming dissolve's preceding shot as context, even when
that outgoing shot is not itself selected. Short shots can have fewer than
three distinct pure frames; combined beat labels avoid duplicate cards.

```sh
python -m anime_engine.storyboard renders/trail-signal/dissolve.json --mode beats --shot lantern-detail --out renders/detail-review
```

For long or large-res projects, use `--page-size` (1–24, default 12) and
`--page` (1-based). For example, these two separate folders review the first
and second pages with four cards each:

```sh
python -m anime_engine.storyboard renders/trail-signal/dissolve.json --mode beats --page-size 4 --page 1 --out renders/review-01
python -m anime_engine.storyboard renders/trail-signal/dissolve.json --mode beats --page-size 4 --page 2 --out renders/review-02
```

Choose 1–4 columns and a thumbnail viewport up to 360×280 using `--columns`,
`--tile-width` and `--tile-height`. Portrait and wide artwork is fitted without
crop or distortion, with a dark matte for transparency. Timecode labels use
minutes:seconds:frame at the project's integer FPS (not SMPTE drop-frame).

## Editable planning sidecar

Each output folder contains `sheet.png` and `plan.json`. The sidecar records
all selected shot IDs, source/timeline/pure half-open frame ranges, incoming
transition type, outgoing overlap, selected page, sample contributors and
weights `[numerator, denominator]`, card and image rectangles in sheet pixels,
and normalized project manifest SHA-256 (identifies the timeline edit, not
an asset backup). The `review_notes` and `proposed_edit` fields are deliberately
empty for artists to fill in with feedback, camera/pose correction, or a trim
plan. They are human planning notes; changing them does not mutate the project.
The per-card data covers only the chosen page. Use ordinary `timeline trim`,
`reorder`, `dissolve` and scene authoring tools to apply approved changes to a
new manifest. Use `project_history` or `project_bundle` for revision recovery.

## Safety and limitations

- The tool uses the same validated `Project.frame()` renderer, with exact
  source-frame/transition contributors from `Project.frame_sources()`. It
  validates source scenes using existing engine bounds, then renders only the
  cards on the chosen page. It does not decode every timeline frame.
- Each page's actual frame work is capped at 128 million source pixels,
  counting both sources of a dissolve, and the resulting sheet at six million
  output pixels. A very large project may require reducing `--page-size`.
  Existing per-project limits and two-scene dissolve bounds still apply.
- The output PNG and JSON are staged in a private folder and published together
  into a **new directory only** using Linux atomic no-replace rename. Existing
  review outputs and all source files remain untouched; no network or arbitrary
  file scanning. On platforms without the atomic directory operation, export
  fails closed. Source paths and image previews may be private; handle the
  review sheet as source material.
- A representative contact sheet supports visual composition, timing notes,
  and edit planning. It cannot certify smooth acting, lip sync, temporal
  continuity, audio, or complete visual quality. Review the full motion and
  decoded final export separately before publishing.

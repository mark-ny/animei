# Editable cel exposure sheets

An animator draws individual PNG cels in their usual drawing application and
chooses exactly how many integer project frames to hold each drawing. An
exposure sheet turns those held drawings into a validated Animei scene. This
is a **manual frame-by-frame authoring workflow**, not automatic animation,
interpolation, lip sync or image generation. Multiple independent artwork
tracks are useful for eye blinks, brows, expression, hair or hand drawings.

## Define registered drawings and holds

Export each drawing with the same full canvas dimensions, preserving its
transparent background and registration. Paint/OpenRaster layers exported by
Animei can be used directly. Do not trim transparent borders independently.
Here is a small example document:

```json
{
  "version": 1,
  "canvas": {"width": 512, "height": 512, "fps": 24, "frames": 12},
  "tracks": [
    {"id": "background", "exposures": [{"drawing": "art/background.png", "hold": 12}]},
    {"id": "eyes", "note": "A deliberate blink", "exposures": [
      {"drawing": "art/open.png", "hold": 4, "note": "attentive"},
      {"drawing": "art/half.png", "hold": 2},
      {"drawing": "art/closed.png", "hold": 2},
      {"drawing": "art/open.png", "hold": 4}
    ]}
  ]
}
```

Tracks stack from bottom to top. Every track must cover the complete canvas
frame count: 4+2+2+4=12 in the example. No gaps or implicit stretching; use a
fully transparent same-canvas drawing when a track is meant to be empty.
A static layer is just one hold across the full duration. Notes are editable
text, not commands. `validate` gives every 1-based exposure index and its
0-based half-open timeline range; no floating-point edit durations are needed.

```sh
python -m anime_engine.exposure_sheet validate renders/cels/sheet.json
python -m anime_engine.exposure_sheet compile renders/cels/sheet.json --out renders/cels/motion.json
python -m anime_engine.exposure_sheet preview renders/cels/sheet.json --frame 6 --out renders/blink.png
```

The compile operation produces a normal Animei Scene JSON with explicit held
cel key times `frame / fps`, validated by the ordinary scene loader. You can
render the result with `python -m anime_engine render ... --out movie.mp4`, put
it into a multi-shot project, or use the normal artistic tools afterwards. This
tool does not rebuild skeletal controls or overwrite a previously edited rig;
its output is a registered flat drawing stack.

## Edit exposures without rewriting the original

An artist may want a longer look, shorter blink, or a reused reaction drawing.
Save each change as a **new exposure sheet** beside the original, so relative
asset paths remain valid.

- `retime` adjusts one hold and the immediately following hold inversely,
  preserving total duration and all other track timings. The final exposure
  has no following exposure to compensate and therefore cannot be selected.
- `insert` replaces a selected half-open frame range with an explicitly named
  same-canvas PNG. It splits touching exposures at the range boundaries,
  preserving the rest of the track exactly. Here insert means overwrite a
  duration within the existing track, not lengthen the shot.
- `duplicate` reuses a drawing from one numbered exposure in that track at a
  new half-open frame range. The original drawing file and source exposure
  remain untouched unless the destination range itself overlaps that exposure.
  Supply an optional new note or keep its original note.

The original, detailed neutral portrait demonstration is built from the
repository's own editable artwork. It includes separately registered eye,
curious-brow, recognition-mouth and smile drawings. The expression beats are
silent original art, not speech recognition. Generate and refine them:

```sh
python -m examples.exposure_sheet_demo renders/expression
python -m anime_engine.exposure_sheet validate renders/expression/exposure-sheet.json
python -m anime_engine.exposure_sheet retime renders/expression/exposure-sheet.json --track eyes --exposure 1 --hold 13 --out renders/expression/retime.json
python -m anime_engine.exposure_sheet duplicate renders/expression/retime.json --track eyes --exposure 3 --start 61 --end 63 --note 'Second blink while settling' --out renders/expression/edited.json
python -m anime_engine.exposure_sheet duplicate renders/expression/edited.json --track eyes --exposure 2 --start 60 --end 61 --note 'Blink anticipation' --out renders/expression/blink-in.json
python -m anime_engine.exposure_sheet duplicate renders/expression/blink-in.json --track eyes --exposure 2 --start 63 --end 64 --note 'Blink release' --out renders/expression/final.json
python -m anime_engine.exposure_sheet compile renders/expression/final.json --out renders/expression/scene.json
python -m anime_engine.exposure_sheet preview renders/expression/final.json --frame 33 --out renders/recognition.png
python -m anime_engine render renders/expression/scene.json --out renders/expression.mp4
```

`insert --track eyes --start 60 --end 61 --drawing <relative-PNG-path>`
performs the same interval replacement using an arbitrary explicitly supplied,
validated local drawing. The artist retains the input art JSON and ORA plus
separately painted PNG layers for export/revision in their drawing tool.

## Bounds and review

- 1–64 independent tracks, 1–1,000 exposures per track and 10,000 total
  exposures. Integer FPS 1–60, maximum 300 seconds or 18,000 frames. The
  normal scene limits apply: up to 3,840 pixels per dimension, 16.7 million
  pixels per image and 64 million cumulative decoded asset pixels. Reusing
  a drawing in several exposures validates and counts the unique image once.
- Drawings are explicit ordinary single-frame PNGs, at most 32 MiB each;
  local, normalized paths and matching full canvas sizes are required.
  No URLs, path traversal, symlink aliases, directory scans, or resizing.
  Each file is decoded for validation. Source revision checks refuse changed
  assets during an operation; edit the art first, then reopen the sheet.
- Documents are limited to 1 MiB and retain notes in the exposure sheet.
  Compiled scene and preview outputs are new files only, validated then
  atomically published. All source drawings and prior revisions remain intact.
  Do not modify assets concurrently with a validation/compile operation.
- Full-canvas registration keeps the intended anchor positions intact, not
  anatomy quality. Artwork and timing still require artistic review. Inspect
  the opening, every unusual boundary/hold and payoff, then render and review
  the entire movement before calling a production release ready.

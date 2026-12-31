# Project cel pass: draw in shot context, review, then apply

A project artist should work in **the project timeline**, not calculate source
trim offsets manually, copy a modified scene into a fresh folder, and prepare a
separate shot substitution by hand. The project cel pass combines the existing
single-cel [onion guide](CEL_INBETWEEN.md),
[coordinated drawing](CEL_BATCH.md) and
[shot replacement](SHOT_REPLACE.md) workflows. Choose one to four separate
registered drawing layers inside one exact short project interval. The editor
prepares local ORA authoring guides, a view of the actual surrounding composed
project frames, an exact project before/after review, and a new portable
project upon explicit approval of the resulting plan.

This is **local artist-authored drawing assembly**. It does not automatically
generate convincing anatomy, infer a semantic registration point, draw new
frames, retime speech, overwrite source artwork, or approve an artist's work.

## 1. Locate the drawing

Use the [artist map](ARTIST_MAP.md) to find the target shot and local drawing
names. The map lists both project frame numbers and actual source exposure
numbers, including trimmed scenes used in multiple shots. There is no need to
convert time into source coordinates before preparing a project cel pass.

For example, the original courier's checking-glance shot begins at project
frame 126, its native source starts at frame zero, and the authored
near-angle eye/brow pose occupies project frames 138–143. An explicit local
artist request selecting both layers looks like this:

```json
{
  "version": 1,
  "shot": "close-check",
  "start": 138,
  "end": 144,
  "layers": [
    {"layer": "eyes-art", "pins": [{"id": "original-overlap", "point": [123, 75]}]},
    {"layer": "brows-art", "pins": [{"id": "original-overlap", "point": [123, 71]}]}
  ]
}
```

The half-open project interval [138,144) maps to source [12,18). These pins
were explicitly selected for the existing registered original courier drawings,
not guessed from screen pixels. Use your own artist-selected local pins for
different artwork. Edit one to six frames entirely within one shot's
contribution interval. Both neighboring project frames and neighboring source
frames must exist. A dissolve may share the edited frame with another shot;
the explicit shot ID determines which contributor is revised. This is not an
automatic semantic match of overlapping faces.

## 2. Prepare a single handoff folder

```sh
python -m anime_engine.project_cels prepare project.json request.json --out handoff
```

- Read `handoff/START-HERE.txt` for the exact shot, project/source mapping
  and all other trims of that same source scene.
- Open `handoff/context/project-context.png` for the actual composed project
  frames around the chosen interval, including transition contributors and their
  rational weights. The corresponding complete native RGBA PNGs are also
  saved beside it.
- Open a **copy** of the layered guide in `handoff/cel/onion-skin.ora`
  for a single layer, or `handoff/cel/01/onion-skin.ora`,
  `handoff/cel/02/onion-skin.ora`, etc. for multiple layers, exactly as
  numbered in the guide. The local drawing canvas is independent of the
  project canvas. Each has separate transparent drawing, previous and next
  reference, and removable pin layers. The existing coordinated handoff also
  includes the selected scene's actual shot context.
- Keep the original handoff unchanged. Draw candidate cels on the transparent
  drawing layers in your own local art editor. Hide all guides and marks
  before export. Export candidates to a separate **existing** folder called
  `drawings` (or another chosen name) as `01.png`, `02.png`, etc.
  Preserve dimensions, local registration and transparency.

The authoring constraints are inherited from the existing cel tools:
ordinary grid-aligned registered held PNG drawings, distinct previous/following
art, 1–16 genuine solid artist-declared local pins per layer, and an input
that is pixel-distinct from every currently declared cel in that layer.
Mouth-cue banks, mesh/matte layers, resized/flattened paintings, duplicate
cels and out-of-trim edits fail closed. Use the existing held-cel editor for
retiming or reusing already present art. Choose distinct candidate content
for multiple independent layers to avoid content-addressed name collisions.

## 3. Review the proposed drawing in the actual project

```sh
python -m anime_engine.project_cels plan project.json request.json handoff drawings --out review
```

Open `review/project-review/comparison.png` for actual before/after project
frames. The complete full-resolution before/after PNGs are next to the sheet.
Every frame in the selected interval and both adjacent project frames are
evaluated, rather than only the static local drawing. Additional representative
frames from other shots using the same source are included up to the bounded
review budget. The plan records every exact project/source frame contributor,
weights and raw RGBA hash; it refuses an invisible edit or changed pixels
outside the requested interval among reviewed frames. Use the separate
`review/scene-review/before-after/comparison.png` and detailed source-region
images to inspect the altered native source shot at closer scale. The existing
source review verifies unchanged controls and camera. The shot plan verifies
unchanged shot trim, order, transition, other scene references, and all
project-audio bytes and timeline declarations.

The temporary prospective scene and project are materialized privately only
to evaluate these native comparisons. They are discarded before the review
folder is published; no usable project revision is exposed before explicit
approval. The plan does not write to the input project or source ORA/PNG files.
It never regenerates audio or shifts audio timing.

## 4. Apply the exact reviewed pass

After actual artist review, obtain the `sha256` printed by the plan command
(or read `review/project-cel-plan.json`) and explicitly accept it:

```sh
python -m anime_engine.project_cels apply project.json request.json handoff drawings review \
  --accept EXACT_PROJECT_PLAN_SHA256 --out revised-project
python -m anime_engine.shot_replace verify revised-project
python -m anime_engine render-project revised-project/project.json --out final.mp4
python -m anime_engine verify-project revised-project/project.json final.mp4
```

No scene-path calculations or secondary application of a shot plan are needed.
All project/request/drawing choices are explicitly supplied again. Apply
revalidates the exact prior handoff, scene plan, native local review artifacts,
project plan, source closure, candidate drawings and actual project pixels.
New art and revised scene JSON are isolated in the selected shot's replacement
namespace; other shots sharing the original source retain the original
references and dependencies. A new portable project folder is published
atomically on Linux, and includes the exact project approval receipt
`project-cel-plan.json` and existing `shot-replacement.json`.
`shot_replace verify` checks the resulting portable closure and timeline,
not the artist's subjective approval. The actual review folder remains
separate, so preserve it with the receipt if another reviewer needs to inspect
the edit. Do not reuse approval checksums after editing source artwork or
requests. A SHA-256 is an exact-revision identifier, not a signature or proof
that a specific person accepted it. Full rendered video and artistic continuity
still need actual viewing.

## Reproducible original native exercise

Use the published original
[seven-shot 12.5-second courier beacon finale](COURIER_BEACON_FINALE.md)
source generator to recreate a native 1080×1920/24fps project first. This
example withholds two separately authored original near-angle eye/brow
drawings from the existing close-check source in a **new project copy**.
The same source scene also supplies the later close-relief shot, and this
exercise shows the original source is preserved there. It is a source art
recovery demonstration, not a claim of aesthetic improvement by automatic
generation.

```sh
python -m examples.courier_project_cels_demo withhold story/project.json exercise
python -m anime_engine.project_cels prepare exercise/baseline/project.json exercise/request.json --out handoff
python -m anime_engine.project_cels plan exercise/baseline/project.json exercise/request.json handoff exercise/drawings --out review
# Review actual local and project renders before accepting the exact plan SHA.
python -m anime_engine.project_cels apply exercise/baseline/project.json exercise/request.json handoff exercise/drawings review --accept EXACT_PROJECT_PLAN_SHA256 --out restored
python -m examples.courier_project_cels_demo proof story/project.json exercise/baseline/project.json restored/project.json
```

The proof evaluates the complete edited interval, neighbors, all cut edges
and representative shot midpoints in original, deliberately incomplete and
restored projects. It requires restored native frame bytes to match the
original and the only evaluated differences from the incomplete source to
be project [138,144). Use `--exhaustive` for all 300 original, incomplete and
restored native frames when time and memory permit. This longer evaluation
is optional, and must not be confused with automatic full-project proof on
every project cel pass.

## Bounds and limitations

Existing scene/project validators, snapshots, source closure and local artist
tools retain their limits. No network access, symlink traversal of contained
artifacts, in-place project edits, guessing from saved scene paths, unsafe
arbitrary output destinations, paid services or generated assets are required.
The new pass is limited to one shot and one to four layers per accepted
transaction, up to six edited frames, up to ten project review frames
under a 64-million combined before/after native pixel budget, 128 MiB
per native context/review package, and 2 MiB metadata. Local guide and candidate
budgets are inherited from the registered tools. A source shared by many
shots may need separate review for unsampled uses; the existing substitution
guard preserves those shots structurally. Projects whose independent replacement
would exceed the existing source pixel/closure budgets fail closed.

Actual project pixel differences, source controls, candidate bytes and
neighbor frames are technical evidence only. No Krita or browser GUI/editor
import acceptance, automatic drawing generation, human speech validation,
studio artistic acceptance or target computer performance has been established.

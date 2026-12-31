# Project artist map: from a shot to the actual drawing

Before revising a character expression, hand exposure or prop drawing, use the
artist map to find **where that exact artwork is selected throughout an existing
project**. One local command indexes the complete project, including reused
source scenes, trimmed holds, mouth-cue-driven drawings, static and mesh
artwork, controls and matte dependencies. The optional visual focus shows the
actual rendered project frames beside the selected source drawing. This joins
the previously separate discovery steps for `asset_inspector`, `cel_edit`,
`cel_inbetween`, `cel_batch` and the registered pose workflow; it does not add
another way to overwrite art.

## 1. Survey the whole project

From the Animei environment, pick a new output directory beside an existing
authorized local project. The source project should already validate under the
normal project renderer. To index without spending time rendering images:

```sh
python -m anime_engine.artist_map project.json --index-only --out art-index
```

Open `art-index/START-HERE.txt` for a readable shot map and
`art-index/artist-map.json` for the complete data. All modes always index every
shot, irrespective of which shot or layer you choose to review. To include
actual project image cards, omit `--index-only`:

```sh
python -m anime_engine.artist_map project.json --out art-overview
```

The overview samples a pure frame near the middle of each shot. If there are
more candidates than the native review budget allows, evenly spaced picks
include early and late candidates. `focus.candidate_count`, `focus.frames` and
`focus.sampled` disclose the exact selection; no claim of watching or validating
all project frames is made. Use focused or exact-frame mode for a missing beat.

## 2. Focus on the shot and drawing that needs attention

Suppose an artist wants to strengthen a character's checking glance in the
original courier sequence. The original `close-check` shot uses the
`eyes-art` track; use values found in your own index when reviewing a different
project.

```sh
python -m anime_engine.artist_map project.json \
  --shot close-check --layer eyes-art --out checking-glance
```

Open `checking-glance/contact-sheet.png` and the individual
`frame-NNNNN.png` files. The card pairs the actual whole project frame with the
selected unposed local drawing, named asset, exact held interval, and every
shot/frame contributor with rational dissolve weight. The full PNG retains
native RGBA; the small thumbnails are composited on neutral gray for inspection.
Automatic focused sampling considers the shot endpoints, representative pure
frame, and *both* sides of each drawing-selection change in the trim, then
applies the disclosed review budget. In index-only mode, focus still provides
an actionable guide and shared-art warning, but no image files.

If the automatic selection would skip a necessary moment, choose one to twelve
explicit distinct project frame numbers (subject to the native pixel budget):

```sh
python -m anime_engine.artist_map project.json --shot close-check --layer eyes-art \
  --frame 137 --frame 138 --frame 143 --frame 144 --out exact-glance-review
```

A selected frame must be inside that shot's *contribution* interval, including
its incoming or outgoing dissolve. Project frames are not scene frames: the
sample card and JSON map the exact source frame. A dissolve can have two
simultaneous source drawings, and the focus is only the selected shot's track.
Use another focus pass to inspect the other contributor. No interval is snapped
to the nearest frame and source registration is unchanged.

## 3. Understand the shared-use warning before editing

- `shots`: ordered project shots, scene path, source trim, exact timeline range
  including overlaps, transition length/mode, and one `tracks` entry per source
  layer. Each track lists half-open `spans` of the *selected* asset and, for a
  mouth layer, the actual selected phoneme shape. A control without drawable art
  has no spans. Ordinary holds use the same evaluated frame time and right-bisect
  as the renderer, so fractional cel-key times work in the index even if the
  held-cel editor itself refuses those timings. Redundant keys selecting the same
  drawing share a continuous span. Source `bank` declarations preserve actual
  times/slots including keys at the non-rendered terminal frame.
- `scenes`: unique source path, complete duration in frames, all supplied shot
  IDs, all layers with parent, kind, matte linkage and full declared drawing
  banks; mouth cue files and offsets; the applicable *existing* edit/inspection
  route. `cel_edit` is suggested only for banks passing its current standalone
  registered PNG eligibility checks. New-cel/batch requirements (interval,
  neighboring drawings, explicit local pins, preview budget) still need checking;
  route is not an approved edit plan or guaranteed ORA compatibility.
- `assets`: normalized project-relative drawing paths, exact source byte SHA-256
  and length, decoded dimensions, local alpha bounds and all declarations. Each
  `used_in` row gives the corresponding shot/layer and zero-based `span_indices`
  into that shot track. `shared_across_shots` and `shared_across_declared_tracks`
  flag paths reused in the timeline or through different layer declarations.
  `unused_in_timeline` means declared but not selected in any current shot trim;
  it does **not** imply the file can be deleted.
- `byte_identical_distinct_paths`: physically separate project-relative paths
  with exactly the same source SHA-256. These are useful continuity clues,
  not a linked drawing edit target, not a visual similarity or semantic identity
  detector. Identical filenames in different directories are not conflated.

A span describes the draw-selection before opacity, pose, mattes, camera,
clipping or blending. It is not a visibility/occlusion measurement, and e.g. a
zero-opacity drawing can be indexed. Hidden masks are not visually exposed by
an ordinary render. A source-local edit may affect multiple different ranges
of a reused scene; the readable guide identifies its other shot trims and the
focused drawing files selected elsewhere. Always inspect the complete reverse
index and source scene before authoring a correction.

## 4. Route into the existing artist workflow

The guide includes the precise local scene and layer names. Use the existing
[held-cel edit](HELD_CEL_EDIT.md) to revise intervals with an existing drawing;
[onion-skin guide](CEL_INBETWEEN.md) to add a new drawing;
[coordinated cel pass](CEL_BATCH.md) to add multiple registered layers together;
[asset inspector](ASSET_INSPECTOR.md) for exact local-to-posed artwork and
registration; [registered pose batch](REGISTERED_POSE_BATCH.md) for eligible
full-canvas art corrections; [speech take](SPEECH_TAKE.md) and
the lip review described in the project [acting guide](ACTING.md) for cue-driven mouth animation.
Choose actual pins with the artist, not from automatic guesses. For any outline
or deformed artwork correction review the appropriate geometry/registration
workflow. Produce independent scene revisions and use the explicit
[shot replacement workflow](SHOT_REPLACE.md) to update intended project shots.
There is **no** global replace-all-drawings action, shell execution, tool call,
project mutation or publication by the map itself.

For read-only motion review, the existing [workbench](WORKBENCH.md) can accept
the map JSON and contact sheet using explicit `--artifact` options when each
fits its 8 MiB artifact cap and the contact sheet fits its four-million-pixel
cap. Keep the source revision report available; the workbench itself does not
certify optional artifact freshness. No browser/editor plugin is required to
make the artist map, and no actual GUI acceptance is claimed.

## Source integrity, resource bounds and review limitations

The command takes a private bounded project-source snapshot using the existing
contained ordinary-file reader, portable path validation and project validator.
No symlink aliases, traversal or external paths are followed. The exact source
manifest and complete referenced closure (including cue and audio dependencies)
are fingerprinted. Only the temporary snapshot is used for evaluation. All
source bytes are checked again before atomic fresh-directory publication. The
report includes the exact raw source file digests, raw native RGBA digests,
actual generated PNG/guide file hashes and a canonical report digest. This
helps detect ordinary stale inputs, not authenticate authorship or creative
quality. Run the map again after a revision; verify actual native frames before
accepting an edit. Source files, renders and reports remain local.

Limits: existing 100-shot, 100-layer-per-scene, project duration and native
validation budgets apply; additional limits of 30,000 bank declarations,
25,000 exposure spans, two million dynamic frame selections and printable
256-byte layer IDs keep indexing bounded. The canonical JSON is capped at
12 MiB. Native review is limited to 12 frames, 32 million output-canvas pixels
and 128 MiB of native PNG files; a dissolve evaluates two source frames.
Index-only skips frame renders but still validates/decompresses local artwork
and copies/hashes the exact declared project closure. Projects beyond these
bounds must be split; no target hardware speed or memory guarantee. The
contact sheet is a selected still review, not motion/audio verification, visual
approval, a timeline editor, automatic in-betweening or studio-quality art.

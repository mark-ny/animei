# Artist workspace: find the drawing, prepare the pass, review the pixels

The local **Artist Workspace** connects the read-only
[project artist map](ARTIST_MAP.md) to the existing guarded
[project cel pass](PROJECT_CELS.md). It is an offline, portable HTML tool,
not a painting app or a server. Choose an actual project shot, inspect its
registered drawing banks and source timing, choose exact project frames and
explicit artist pins, and download a source-bound request. The existing
artist/editor handoff still produces the editable local OpenRaster guides;
no source artwork is changed by the page.

The [Artist Pass](ARTIST_PASS.md) is a unified local route for preparing
this workspace request, painting, frozen exact native review and explicit
apply. The detailed independent commands below remain supported.

## 1. Build and open

From an Animei command-line environment:

```sh
python -m anime_engine.artist_workspace build project.json --out artist-workspace
```

Open the newly created **artist-workspace/index.html** in a local browser.
The project inventory covers *every* source scene and shot, including reused
sources, trimmed exposure intervals, animated drawing selection, speech-cue
banks and controls. The page shows:

- The actual sampled composed project stills, with exact frame/contributor
  labels, and the full-size native PNG files alongside.
- The selected shot's source trim and shared-source warning. The local drawing
  track list separates supported standalone held PNG banks from other
  controls, matte, speech, mesh and static art.
- Editable half-open **project** frame interval and mapped source interval.
- One to four distinct chosen drawing layers, their actual
  previous / first-replaced / following local source drawing thumbnails,
  local dimensions, all selected exposure spans, and other selected
  shot/layer uses of those drawings.
- Explicit artist-chosen pin input and a continuously validated, read-only
  preview of the request JSON. A valid request can be downloaded. It is bound
  to the original complete project source closure digest.

The default native sample selection is inherited from the artist map and
selects pure representative shots within its native frame/pixel budget.
For a difficult beat or dissolve, generate a fresh workspace with explicit
project frames; other shot samples can be absent in this mode:

```sh
python -m anime_engine.artist_workspace build project.json \
  --frame 137 --frame 138 --frame 141 --frame 144 --out glance-workspace
```

These stills are **actual rendered frame samples**, not live previews of
the currently entered interval. The page identifies each actual frame and
every rational transition contributor. It does not render intermediate
frames inside the browser. Use full native PNGs for closer examination.
The in-page thumbnails are derived from validated art, preserve local
aspect ratio, and may be downscaled. The page does not infer pins from the
thumbnail. Use the original full-size local source PNG for an exact local
coordinate. Up to 192 eligible local drawing thumbnails and a shared
12 MiB embedded image budget prevent large banks from making an unbounded
page; the count of included and omitted thumbnails is shown. The full
eligible bank timing and local paths remain selectable when a thumbnail is
not embedded.

Use a supported layer, one to six frames in the selected shot, and type one
to sixteen pins on genuinely corresponding solid local artwork per selected
layer. Each line is a unique name followed by integer local coordinates:

```text
original-overlap: 123,75
second-anchor: 130,78
```

The page checks bounds, distinct layers, unique pin names and points,
neighboring drawing identity and the apparent review budget. The guarded
command performs authoritative source/path/content, neighboring-pixel and
3×3 alpha pin coverage checks. A syntactically valid download is **not** an
approved or necessarily eligible edit. For reused drawings already present
in the bank use the existing held-cel editor instead of new-cel authoring.
A different registered artwork/matte/mesh or mouth bank has its own workflow.

## 2. Explicit local preparation and painting

Move the downloaded `artist-request.json` beside your project, or use its
actual local path, then run:

```sh
python -m anime_engine.artist_workspace prepare project.json artist-request.json --out pass
```

Preparation calls the existing guarded authoring workflow and checks the
resulting complete source closure against the workspace source identifier.
A stale project, invalid request or invalid pin fails closed with no
published pass directory. This outputs **pass/request.json** (the existing
project-cel request format) and **pass/handoff/** (the existing project-cel
handoff). Open the handoff's START-HERE.txt and project-context.png. Draw
on copies of its local layered ORAs in a local art editor, never overwrite
the archived guides. Export transparent `01.png`, `02.png`, etc. in a
separate drawings directory by hiding the guide and pin layers. The exact
numbering follows selected layer order in the request.

Alternatively, use the [native offline Artist Painter](ARTIST_PAINTER.md)
to brush, erase, sample colors, save/reopen drafts and export the exact
registered candidate PNGs directly in a modern browser without Krita.
Onion/pin overlays never enter the exported art, and the same guarded review
and approval below remain mandatory.

## 3. Preview and review before approval

```sh
python -m anime_engine.project_cels plan project.json pass/request.json pass/handoff drawings --out review
python -m anime_engine.artist_workspace review review --out visual-review
```

Open **visual-review/index.html**. Compare every archived before/candidate
project frame side by side or inspect the candidate alone. Frame-by-frame
buttons, exact source contributors, and changed/exact labels disclose the
review coverage. Full native before/after PNGs sit beside the page for
closer inspection. The archive's canonical plan digest, artifact inventory,
PNG byte hashes and actual decoded native RGBA hashes are checked before
publication; the viewer is not a substitute for trusted re-rendering or
visual acceptance. The selected plan SHA is visible/copyable, but there is
no approve/apply button and no execution or communication from the page.
If the artwork is wrong, change the candidate and generate a fresh plan and
viewer rather than modifying the archive or reusing a prior digest.

Only after the artist reviews the exact approved result:

```sh
python -m anime_engine.project_cels apply project.json pass/request.json pass/handoff drawings review \
  --accept EXACT_PLAN_SHA256 --out revised-project
python -m anime_engine.shot_replace verify revised-project
```

This independent command performs the established source/candidate/guide
checks, re-evaluation of the native preview and exact explicit plan
approval. It isolates the intended shot without mutating original art or
other trims of the same source; audio remains unchanged. Full playback,
artistic continuity, video encoding and a human acceptance pass still
matter.

## Reproducible original project exercise

Rebuild the original 300-frame courier beacon story as in
[the original story guide](COURIER_BEACON_FINALE.md). This demonstration
uses only published original artwork and the existing source reassembly
tool to deliberately withhold two separately registered eye/brow cels
from project frames [138,144). It exercises the guarded studio workflow,
not a newly created artistic improvement.

```sh
python -m examples.courier_project_cels_demo withhold story/project.json exercise
python -m anime_engine.artist_workspace build exercise/baseline/project.json \
  --frame 137 --frame 138 --frame 141 --frame 144 --out artist-workspace
```

In the generated page choose shot `close-check` and project interval
[138,144). Select `eyes-art` pin `original-overlap: 123,75` and
`brows-art` pin `original-overlap: 123,71` (the exact layer order in the
example is eyes then brows). Download the request and use the prepared
existing original candidate cels in `exercise/drawings`:

```sh
python -m anime_engine.artist_workspace prepare exercise/baseline/project.json artist-request.json --out pass
python -m anime_engine.project_cels plan exercise/baseline/project.json pass/request.json pass/handoff exercise/drawings --out review
python -m anime_engine.artist_workspace review review --out visual-review
# Inspect the actual reviewed project comparison and accept only the exact plan:
python -m anime_engine.project_cels apply exercise/baseline/project.json pass/request.json pass/handoff exercise/drawings review \
  --accept EXACT_PLAN_SHA256 --out restored
python -m examples.courier_project_cels_demo proof story/project.json exercise/baseline/project.json restored/project.json
```

The existing proof compares original, deliberately incomplete and restored
native source/frame content at shot midpoint/cut/interval anchors, including
other trims of the reused reaction scene. The optional exhaustive flag
checks all 300 frames. The workspace does not assert exhaustive project pixel
validation merely by generating sampled frames.

## Bounds, security and limitations

The same existing project, image, source closure, native pixel and archive
limits apply. Workspace HTML is capped at 20 MiB and the embedded PNG preview
budget is 12 MiB. Project review export requires 1–10 distinct actual reviewed
frames within the existing total encoded/native pixel limits. Output folders
are fresh, atomically published without replacement on Linux. Project source,
request and reviewed native bytes are not uploaded. The embedded image previews
and metadata are local sensitive files, so don't publish an artist workspace
containing private character work or projects accidentally. No absolute source
paths are included in its page. Generated data is inert escaped JSON, text is
assigned via DOM text, and the fixed JS/CSS are CSP-hash-pinned with network,
forms and arbitrary external assets disallowed. The only download action is a
locally generated source-bound request JSON. A digest binds reviewed bytes and
is not a signature or proof of an artist's agreement.

Tests exercise actual generated HTML event handlers with a local Node DOM
harness, native pixel and timing parity, stale-source rejection, invalid
registration pins, review-frame tampering and symlink rejection. This does not
prove actual browser layout, Krita/OpenRaster editor interaction, full motion
or professional-grade art. Browser and editor acceptance on the artist's own
machine remain separate milestones.

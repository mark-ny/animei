# Native artist pass: from painting to an exact reviewed project

The **Artist Pass** combines the offline registered painter, original layered
handoff, real project-frame comparison and guarded application into a single
three-command workflow. This is a local authoring convenience, not a new
renderer or a live full-project compositing editor. A draft PNG is not an
approved project revision, and a review never applies itself.

## 1. Choose your exact shot and paint

Use [Artist Workspace](ARTIST_WORKSPACE.md) to select an existing registered
held-cel layer and explicit local registration pins, and download the
source-bound request JSON:

```sh
python -m anime_engine.artist_workspace build project.json --out workspace
# Open workspace/index.html, choose your shot, interval and pins, then download the request.
python -m anime_engine.artist_pass prepare project.json artist-request.json --out pass
# Open pass/index.html and choose the native painter or the existing ORA guide.
```

The prepared pass contains its request, guarded original handoff, native
painter pages and instructions. The source revision must match the workspace
request. Paint and save each numbered candidate in a separate `drawings/`
folder. The exact numbered filename appears in the editor. Leave the
prepared pass unchanged; artist drafts can be saved/reopened separately.
See [native painter instructions](ARTIST_PAINTER.md) for exact coordinates,
brushes, rectangular editing selection, silhouette-locked recoloring,
connected region fill, color sampling, onion guides, undo and draft handling.

The brush and eraser now use **per-stroke opacity**. At 50% opacity, retracing
or adding pointer samples inside one continuous stroke does not repeatedly
blend the opaque interior. Separate strokes still intentionally accumulate.
A temporary opaque coverage mask composites against the image from before
the stroke; only affected rectangles are restored/redrawn, and partial
erasure uses explicit straight-alpha multiplication. Native full-opacity unselected and unlocked
strokes retain the previous raster path. Anti-aliased edges and newly drawn
pixels may still vary by sample geometry and Canvas implementation. The
mask is allocated only for translucent, silhouette-locked or
selection-constrained strokes and released at stroke end or cancel. The maximum local dimensions/history remain bounded; this is not a
guarantee of browser memory or frame-rate on arbitrary devices.

## 2. Review the real composed frames

```sh
python -m anime_engine.artist_pass review project.json pass drawings --out review
# Open review/index.html, then the before / after viewer.
```

The command copies the actual numbered candidate PNGs into `review/drawings/`
without resampling or color conversion. It builds the same authoritative
native `project_cels` plan and runs the verified offline comparison viewer.
The preview retains actual native before/after PNG files, source contributor
labels and changed/exact frame labels. Every selected project frame and its
adjacent frames are compared; additional sampled shared-source shots are
included when the native review budget allows. It is not exhaustive full-film
playback. No production project is written here.

Browser downloads may be moved/deleted after review: the reviewed candidate
bytes are frozen locally within the archive. If the drawing is adjusted,
make a fresh review directory: do not edit candidate files or visualizations
inside a previously generated review. The pass, its source-bound request,
exact handoff, painter pages, the archived candidate bytes and the reviewed
native preview are checked again before publication and application.

## 3. Explicit acceptance and isolated project

After inspecting the complete reviewed interval and ensuring the character
movement looks right, copy the exact SHA-256 of the **project plan** displayed
in `review/index.html`, not the convenience review receipt digest:

```sh
python -m anime_engine.artist_pass apply project.json pass review \
  --accept EXACT_PLAN_SHA256 --out revised
python -m anime_engine.shot_replace verify revised
```

`apply` verifies the pass membership, original request and painter artifact
hashes, candidate PNG hashes, actual native comparison contents and the
reviewed plan identity. It independently regenerates the offline visual
review from the actual plan, and invokes `project_cels.apply` to independently
recompose and verify the exact accepted frames and guarded lower-level
inputs. All work takes place in a fresh temporary local directory until the
new project is fully validated. Original source files and other trims of a
shared scene are untouched. An incorrect approval SHA, changed or symlinked
candidate, altered viewer, stale source, or occupied output path fails
closed. The unchanged original external downloads are not needed at apply.

A digest is a byte identity, not a digital signature, proof of authorship,
or proof that a human artist accepted the output. Keep the generated HTML,
original artwork and review files in a trusted private local folder. No
network/file uploads are involved. Do not open independently modified or
untrusted generated HTML. Prior `artist_workspace prepare`,
`artist_painter`, `project_cels plan` and `project_cels apply` commands remain
available independently for existing users.

## Native exercise (original authoring sample)

Build the original silent 1080×1920 24fps courier reaction portrait:

```sh
python -c 'from examples.courier_reaction_portrait import build; build("reaction", with_handoff=False)'
python -m anime_engine.artist_workspace build reaction/project.json \
  --frame 36 --frame 37 --frame 38 --frame 39 --out workspace
```

Choose `reaction`, project frame interval `[37,39)`, `eyes-art`, pins
`near-lid-anchor: 101,97` and `far-lid-anchor: 295,105` in the generated
workspace, then download its request. Alternatively, reproduce the exact
source-bound request from the actual `workspace/workspace.json` receipt:

```sh
python - <<'PY'
import json
from pathlib import Path
report=json.loads(Path('workspace/workspace.json').read_text())
request={"version":1,"shot":"reaction","start":37,"end":39,"layers":[
 {"layer":"eyes-art","pins":[{"id":"near-lid-anchor","point":[101,97]},
                              {"id":"far-lid-anchor","point":[295,105]}]}]}
Path('artist-request.json').write_text(json.dumps({
 "format":"animei-artist-workspace-request-1","source":report['source'],"request":request}))
PY
python -m anime_engine.artist_pass prepare reaction/project.json artist-request.json --out pass
mkdir drawings
```

In `pass/painter/01.html`, draw a muted warm reflection and delicate upper-lid
shadow on the local eye art, preserving the pins. Save/export a transparent
`drawings/01.png` and review/apply as described above. The optional native
Node Canvas test backend provides a repeatable input recipe (not an actual
browser or human artist session). Save `brush-recipe.json`:

```json
[
 {"kind":"paint","color":"#867c81","size":4,"opacity":28,"points":[[85.0,91.5],[101.0,91.5],[119.0,91.7],[136.0,91.8],[119.0,91.7],[136.0,91.8]]},
 {"kind":"paint","color":"#867c81","size":3,"opacity":29,"points":[[283.0,98.0],[293.0,98.5],[304.0,98.5],[293.0,98.5],[304.0,98.5]]},
 {"kind":"paint","color":"#a7c4af","size":3,"opacity":46,"points":[[145.8,95.0],[144.2,97.8],[143.8,100.5]]},
 {"kind":"paint","color":"#f8d7a0","size":3,"opacity":78,"points":[[150.0,90.5],[153.4,91.0]]},
 {"kind":"paint","color":"#a7c4af","size":2,"opacity":48,"points":[[310.8,102.0],[310.2,104.4],[310.8,106.2]]},
 {"kind":"paint","color":"#f8d7a0","size":2,"opacity":78,"points":[[314.2,98.3],[315.8,98.8]]}
]
```

```sh
PYTHONPATH=tests:. python -c 'from test_artist_painter import native_handler; native_handler("pass/painter/01.html", "drawings/01.png", "recipe", "brush-recipe.json")'
python -m anime_engine.artist_pass review reaction/project.json pass drawings --out review
# Inspect review/index.html and full-size native comparison PNGs, copy exact plan SHA.
python -m anime_engine.artist_pass apply reaction/project.json pass review \
  --accept EXACT_PLAN_SHA256 --out revised
python -m anime_engine.shot_replace verify revised
```

The tests cover CLI preparation, real Canvas paint/download handlers, exact
low-alpha and fully transparent original RGB preservation, stable translucent
brush/eraser coverage, undo/cancel, explicit approval, removal of transient
browser downloads, stale source, changed preview/candidate, coherent but
rewritten viewer metadata, symlinked input, and no-overwrite output. A real
browser executable and stylus remain unverified in the test environment;
actual Node Canvas raster operations use a simulated DOM. This is a small
registered finishing pass, not a new complete drawing studio or automatic
production animation generator.

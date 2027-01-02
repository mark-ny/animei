# Native registered-cel painter: draw, save, reopen, review

The **Artist Painter** is a small offline raster authoring tool for the
existing [registered project cel workflow](PROJECT_CELS.md). It is intended
for a lightweight local workstation: use your browser to paint an actual
registered transparent cel, without installing a separate painting app or
running a web server. It does **not** replace a full studio drawing editor.
The original prepared ORA handoff remains available for Krita or a different
local artwork editor.

For a shorter unified prepare → paint → review → apply workflow, use the
[Artist Pass](ARTIST_PASS.md), which freezes reviewed candidate PNGs and
keeps the actual native verification. The independent commands below remain
available.

## Select, prepare, paint

Use [Artist Workspace](ARTIST_WORKSPACE.md) to choose a supported standalone
held-cel track, exact project-frame interval and explicit solid registration
pins. Prepare the downloaded request as usual:

```sh
python -m anime_engine.artist_workspace prepare project.json artist-request.json --out pass
python -m anime_engine.artist_painter project.json pass/request.json pass/handoff --out painter
```

Open **painter/index.html** locally in a modern browser supporting Canvas 2D,
Pointer Events, Blob downloads, and CompressionStream/DecompressionStream.
The index links to one isolated editor per selected drawing, with its exact
native local size and numbered candidate name. The command checks the prepared
handoff against a validated local project snapshot and exact source request;
the original source closure and archived handoff are checked again before
publishing the fresh local output directory. No source file is modified.

Each editor opens with the current registered drawing as its editable raster:

- **Reuse an ink palette across drawings.** In Brush & guides, capture the
  current six-digit RGB ink color, including a color chosen using Pick color.
  Click any saved swatch to set the ink, or remove the currently selected ink
  from the palette without changing the active color. Up to 12 unique RGB
  colors are held in session order. Export palette JSON to your own files
  and import it in another prepared drawing; import merges unique colors
  without changing the current ink. Files must be UTF-8 Animei palette v1
  (at most 2 KiB, up to 12 unique six-digit hex colors); malformed or
  over-capacity imports are rejected atomically. This portable local file
  avoids relying on browser-specific local storage for file URLs. No
  automatic palette save, image extraction, alpha/color-profile rewriting,
  network access or artwork history change occurs when managing swatches.
  Palette controls are locked during pointer actions and guarded PNG
  operations. Swatches affect the next deliberate brush or fill action only;
  a selected swatch does not bypass silhouette, selection, registration,
  blend or opacity rules.

- **Navigate without painting.** Fit width is the default; the 150%, 200%
  and 300% zooms are multiples of that fitted display size. Choose
  **Native 1:1** for exactly one drawing pixel per CSS pixel (device pixels
  still depend on display density and browser zoom). Zoom changes only the
  display; it never resamples or replaces the native canvas. The native
  position at the viewport center stays approximately centered when the
  available scroll range permits it; near an edge, the viewport clamps to
  the scrollable limits instead. Choose **Hand** (**H**) and drag the
  artwork to scroll the viewport; select **Brush** (**B**) or another
  tool to resume working. Scrollbars, ordinary wheel scrolling and the
  keyboard-focusable viewport remain available. The hand uses pointer
  capture, so the drag works even when the pointer leaves the visible
  canvas. Canceling a captured drag restores the starting scroll offsets
  as far as the viewport bounds allow. A pan does not paint, alter the
  selected native region, read a raster, add history, discard redo, or
  change whether a candidate can be saved. Zoom is locked during active
  pointer actions. Navigation works on actual desktop and narrow
  Chromium mouse layouts; physical touch/stylus behavior is not verified.
- **Mirror view for a fresh perspective** (**V**, or its toolbar
  button). Flip the display horizontally to check the proportions of a
  face, pose, or silhouette without actually flipping a drawing. All
  onion, registration, selection, straight-stroke and stabilizer guides
  mirror with the artwork. Pointer coordinates are converted to the
  corresponding native pixels; brush, eraser, picker, fill, and both
  geometric and material selections still edit in the correct native
  positions. A selection made before mirroring remains unchanged. On
  zoomed artwork the native point near the viewport center stays
  centered where scroll bounds allow. The Hand tool continues to pan
  visually. Mirror is locked during a captured pointer action and
  asynchronous download/reopen; switching it cannot add history, discard
  redo, change export eligibility, or modify the canvas RGBA. The draft
  and candidate download always keep the original native orientation,
  even with mirror enabled. Surrounding project context remains the
  unmirrored archived source, not a live composition. Actual desktop and
  narrow Chromium mouse workflows and guarded native output were
  verified; physical touch/stylus use is unverified.
- **Rotate the canvas to a comfortable drawing angle** with the left/right
  15° buttons or **[** / **]** while the viewport is focused. The angle
  wraps through a full turn; click the angle/reset button to return to
  0°. This is a display-only rotation for more natural inking direction,
  not a transform applied to the actual cel. The projected rectangular
  canvas footprint fits the selected zoom and remains scrollable; **Native
  1:1** still means one local image pixel per CSS pixel along its own axes.
  Mirroring and rotation combine, with all guides aligned in the same
  view. The pointer is inverse-rotated and unmirrored before native
  drawing, picker, fill and selection operations. The existing Hand tool
  pans in screen axes; zoom/rotation/mirror preserve the native center
  where scroll range permits. Existing native selections, undo/redo and
  candidate eligibility remain unchanged when rotating. Controls and
  keyboard rotation lock during a captured pointer action and while
  downloading/reopening. The exported draft and candidate always keep
  original native dimensions and orientation; reopening does not bake the
  displayed angle into the drawing. Actual desktop and narrow Chromium
  mouse layouts verified; physical touch or stylus operation is unverified.
- **Translate selected ink** to relocate or duplicate a detail precisely at
  native integer offsets. Make a rectangle or freehand lasso (not a sampled
  material mask), turn off silhouette lock, open **Transform selected ink**,
  enter X and Y offsets (positive right/down on the native drawing), select
  Move or Duplicate, then **Preview bounds**. A mint outline shows the
  proposed destination, not a composited raster preview. **Apply transform**
  moves or copies visible selected native pixels once; transparent gaps do
  not replace destination pixels. A move can overlap its own selected ink
  because the old drawing is frozen before writing. Any other occupied
  destination, visible ink outside the native canvas, or removal of solid
  registration-pin coverage is rejected before artwork/history changes.
  The destination uses exact straight RGBA including low-alpha edge colors;
  unchanged pixels retain exact source bytes. A moved source pixel becomes
  transparent black. Duplicate keeps the original. No scaling, interpolation,
  alpha blending or arbitrary affine transform is applied; the native
  dimensions and registration remain fixed. Offsets follow native axes even
  in mirrored or rotated display views. Cancel or Escape discards the
  preview without changing artwork, history or redo. Painting, reselecting,
  changing offsets/action, and enabling silhouette lock discard the pending
  preview. Successful application clears the selection, and Undo/Redo restores
  the raster exactly. Source files are never modified; usual candidate
  validation and guarded project application remain mandatory. Use a
  regular brush or eraser to resolve intentionally overlapping ink instead.
- **Flip selected ink horizontally or vertically** in the same Transform
  selected ink panel. Select an explicit native rectangle or hard freehand
  lasso, switch silhouette lock off, and choose **Flip horizontally** or
  **Flip vertically**. No X/Y offset is needed; the flip axis is the midpoint
  of the integer native selection bounding box. A mint outline and midpoint
  guide (with reflected lasso geometry when applicable) preview the
  destination only. Nothing is painted until Apply transform. Visible selected
  pixels are reflected exactly by native integer index, without interpolation,
  preserving their straight RGBA and clearing moved-from positions. Transparent
  gaps are not copied. A reflected lasso can occupy formerly unselected
  transparent pixels within the same bounding box, but a collision with
  unselected visible ink is rejected. Existing solid pin coverage cannot be
  lost. Symmetric unchanged ink is rejected without an undo entry. Cancel
  or Escape retains the previous drawing/selection/history; successful
  reflection is a single undoable action and clears the selection.
  Reflection changes the actual native artwork, unlike Mirror view, and is
  independent of the mirrored/rotated display. Material-mask flips,
  compositing through existing ink, scaling, arbitrary-angle rotation or
  image resampling are not supported. The existing draft export, candidate
  validation and guarded project application remain authoritative.
- Paint with a round brush or eraser, adjustable native-pixel width and opacity.
  Pen pressure varies width when the device actually supplies it. Pointer
  coordinates account for canvas display scaling. Mouse, touch and pen are
  handled by pointer events; canceled strokes restore their previous state.
  Translucent opacity is applied once per whole stroke, not per input
  sample; intentionally separate strokes may accumulate.
- Enable **Straight stroke** for a precise edge, highlight or clean
  mechanical contour, on either brush or eraser. Press at the starting
  point and drag to aim; a mint centerline and endpoint circle on the
  guide canvas show geometry only (not the final brush width or clipped
  color). Release to commit exactly one segment. The candidate raster
  remains untouched throughout the preview; pointer cancellation or lost
  capture discards the guide without changing history or discarding redo.
  A stationary click makes one round mark. Width, initial pen pressure,
  opacity, color, hardness, selected region, silhouette lock and glaze are
  frozen at initial contact; intermediate motion and pressure do not add
  marks or change the segment width. A protected or neutral mark remains
  a no-op under the ordinary guards. The full-width native segment uses
  the existing compositing and exact straight-RGBA export rules. The
  stabilizer is temporarily bypassed (its retained value resumes when
  straight stroke is switched off); region fill and selection geometry
  are unchanged. This is manual straight-line assistance, not a vector
  path editor, pressure taper or automatic stroke correction.
- Use **Stroke stabilizer** (0–48 native pixels, default 0) for a steadier
  outline, hair lock or cloth-fold accent. Unlike an after-the-fact blur,
  this is a spatial trailing brush: the painted center stays still while
  the raw pointer moves within the chosen radius, then advances only
  enough to keep that radius from the pointer. A small outlined ring marks
  the actual center on a display-only overlay; it never enters the
  candidate. Start at the desired point, move slowly enough to guide the
  ring, and lift once the ring reaches the intended end. Pointer release
  does **not** snap the stroke to the raw endpoint; for an exact immediate
  end or very small details set 0. A higher radius rounds corners more and
  may lag behind tight curves. The radius is fixed at pointerdown and is
  interpreted in native pixels even when the canvas is zoomed. Coalesced
  pointer samples pass through the same spatial gate. Pen pressure still
  controls width, including a deliberate pressure increase at a held
  center; pressure is not predicted or inferred from mouse input. The
  stabilizer changes the brush/eraser path only, never the marquee, lasso,
  sampled material or connected fill. Existing soft tip, opacity,
  silhouette and mask constraints still operate on the resulting mark;
  cancel restores the previous drawing and undo/redo treats the stroke as
  one action. No extra raster, timer or queued stroke history is needed.
  Actual mouse input and narrow-viewport browser export were verified;
  pen pressure was verified with synthetic pen events on a native Canvas
  adapter, not with a physical stylus or touchscreen.
- Set **Tip hardness** anywhere from 0% (fully soft falloff) to 100%
  (the original crisp Canvas brush). Intermediate hardness keeps a small
  full-strength core and smoothly feathers the remaining radius.
  Brush and eraser share the tip; region fill ignores it. Use low opacity,
  low hardness and silhouette lock for soft face shading, subtle reflected
  light or a controlled hair gradient. The hard rectangle/lasso still
  clips every write; the soft tip does not feather outside the selection.
  Lower hardness uses native pixel-center distance to each round segment,
  retaining the strongest coverage at each pixel through the entire stroke.
  Retracing the same constant-width path does not repeatedly intensify its
  soft edges, while intentionally separate strokes can build up shading.
  At very small widths, subpixel placement may result in no affected pixel;
  keep 100% hardness for fine crisp linework. Pressure still varies width
  using each segment's average pressure when a pen supplies it.
- Enable **Lock silhouette** when painting shadows, tint or rim lighting over
  existing ink. Brush color changes are clipped to the pre-stroke visible
  raster, with the existing alpha kept at every pixel (including antialiased
  edges). Turn this off to add new ink or erase. It is an alpha protection tool,
  not a semantic character-part selection: a brush crossing two visible areas
  may recolor both.
- For finishing existing artwork, choose **Tonal glaze**: **Normal color**
  (unchanged default), **Multiply · shadow**, or **Screen · reflected light**.
  The control is enabled only for the silhouette-locked brush and region
  fill (which already preserves alpha). Multiply darkens each RGB channel
  according to its existing tone, so a broad shadow pass cannot lighten
  dark linework. Screen lifts existing color according to its remaining
  channel headroom; white stays white, but black can be lifted, so clip
  bright reflected-light passes to the intended ink. These are ordinary
  channel-wise blend modes on Canvas's displayed 8-bit RGB, not
  physically-based lighting, a separate paint layer or an automated
  semantic mask. Use a low opacity, soft tip and a precise selection for
  subtle gradients. The locked brush blends from the pre-stroke raster
  using the existing single cumulative coverage mask, not from each
  pointer sample's already-darkened preview. Region fill still tests the
  original seed color and original neighbors before applying the glaze.
  Unlocking the brush or selecting eraser pauses the retained glaze choice;
  ordinary new ink and erasure keep their original behavior. White
  Multiply and black Screen are neutral: these tints do not add
  an undo entry or discard redo. Alpha, hidden RGB, selection
  boundaries and the guarded revision workflow stay protected.
- Enable **Reserve dark ink during glazing** if a wider glaze would wash
  out your linework. This optional control is enabled only on the
  silhouette-locked brush or region fill, and defaults to off. Set the
  **Dark ink cutoff** (32–160, default 80) to suit the cel. On the pre-action
  displayed RGB, take the largest of the red, green and blue channels:
  pixels at or below the cutoff receive no glaze; the next 32 values receive
  a smooth increasing fraction; brighter pixels receive full requested
  coverage. It protects dark filling color as well as linework; it is not
  object segmentation or automatic line extraction. Turn it off to
  deliberately color the lines. A brush freezes the cutoff at pointerdown;
  each separate stroke or fill evaluates its own pre-action colors.
  It does not affect normal unlocked paint or eraser. The ordinary selection
  and alpha guards still apply. A completely protected stroke does not add
  a history entry.
- Use **Sample material** (**C**) to isolate a palette region rather than
  a geometric silhouette or a single four-connected fill. Choose its
  **Material RGB tolerance** (0–64, default 12), then click a visible
  color on the active native cel. All visible pixels whose displayed
  red, green and blue each differ from the sample by no more than
  the tolerance are selected, including disconnected matching shapes
  (for example separate metallic embroidery motifs). A previous
  rectangle, freehand lasso or material mask intersects that result;
  clear the previous selection first if you intend to broaden it.
  A transparent or excluded starting point retains the existing gate.
  The gold pixel contour lives on the guide canvas, not the exported
  candidate. Once selected, the mask is spatially fixed until explicitly
  changed or cleared: painting and erasing don't change which positions
  can be edited, and changing the tolerance applies only on the next
  sample. Switch to brush or fill to apply the desired material finish;
  the connected region fill still respects its own seed/tolerance and
  adjacency even within a disconnected material mask. Silhouette lock
  remains useful to preserve alpha; unlocked painting or erasure changes
  alpha only at the already selected pixels. A whole-cel seed or reopening
  a draft clears the mask. This is explicit color isolation, not a
  semantic segmenter, vector fill, or automatic color correction.
- Optional **Material feather** (0–32, default 0) grades that color
  isolation *inside* its sampled RGB tolerance; it is not a spatial blur,
  automatic edge classification or larger selection. At 0 the prior
  hard material gate is unchanged. Let `T` be tolerance and `F` the
  requested feather clamped to `T`. For `F>0`, the maximum absolute
  displayed RGB channel difference `d` has full weight at or below
  `T-F`, smoothstep falloff inside `(T-F,T)`, and zero at or beyond
  `T`. The frozen per-pixel weight is rounded to one unsigned byte.
  The count includes only nonzero weights; partial pixels get a faint
  amber guide tint distinct from the solid outline. A new sample
  takes the minimum of its new weight and any previous selection's
  weight, so repeated sampling cannot broaden or strengthen the old
  gate. Clear first if you want to widen or strengthen it.
  Every brush, eraser and connected fill applies the frozen material
  weight once, multiplying its existing coverage and opacity. Locked
  brush and fill also multiply dark-ink reserve weight (when enabled)
  and preserve existing silhouette alpha. The unlocked brush
  attenuates a scratch copy of its coverage, never reweights its
  cumulative stroke raster. A feathered eraser attenuates alpha;
  it is intentionally not a silhouette-preserving operation. As
  before, no operation affects zero-weight pixels or transparent
  hidden RGB outside the selected gate, and the original registration
  guides never enter the PNG. Selection is temporary and does not
  survive seed/reopen. Use a soft, low-opacity Screen glaze on a
  scarf's near-color highlights to avoid abrupt tonal boundaries
  while retaining the outline and exact neighboring artwork.
- **Region fill** recolors only the four-connected visible region whose color
  and alpha are within the selected 0–64 channel tolerance of the picked
  pixel. At 0 only the exact displayed color matches; start with a low value
  near fine ink boundaries. Opacity blends the selected color into the
  existing pixels without changing their alpha. Disconnected identical colors
  and transparent background are never filled. Fill is one undoable action;
  it can cross a connected similarly colored boundary at higher tolerances.
  Canvas displayed RGBA determines matching; it is not a vector flood fill.
- Use **Select rectangle** (**M**) to drag an exact native-pixel editing
  boundary in either direction. Brush, eraser and region fill affect only
  the selected integer pixel rectangle (including a drag that starts outside
  it). Fill stops at the boundary even when matching ink extends across it.
  Silhouette lock still protects alpha inside the rectangle. The yellow
  outline is a display-only guide on the registration canvas, never part of
  the candidate. The live coordinates read `[left,right) × [top,bottom)`;
  endpoints selected by the pointer are included. Choose another tool to
  paint; clear with **Clear selection** or **Esc** outside form fields.
  A canceled selection drag restores the previous rectangle. Selection is
  transient, not a drawing action: Undo/Redo operates on artwork; seed and
  reopen replace the whole drawing and explicitly clear selection. Saved PNGs
  contain artwork only, not selection metadata. This hard rectangular lock
  is intended for controlled local finishing, not a fuzzy mask.
- For bent or irregular regions, use **Freehand lasso** (**L**). Drag a contour
  in native drawing coordinates and release to close it. Brush, eraser and
  region fill then affect only pixels whose centers are inside the closed
  outline. The lasso uses the even-odd rule (including for self-crossing
  outlines), with half-open scanline boundaries, not antialiased Canvas
  selection coverage. This is useful for a hair lock, sleeve fold or local
  iris rim where a bounding rectangle would include unrelated ink. Keep
  silhouette lock enabled for palette adjustments; the lasso itself does not
  protect alpha *inside* the selected shape. An empty, canceled or excessively
  long/complex trace preserves the last selection instead of enabling
  unrestricted painting. The yellow contour is an overlay guide, never
  exported. The displayed selected-pixel count is the actual hard mask.
  Freehand lasso and rectangular marquee replace one another; selection is
  transient and separate from Undo/Redo and exact PNG approval.
- Select an ink color or sample a color from the artwork itself. Use **B**, **E**,
  **F**, **I** for brush, eraser, region fill, picker; **Ctrl/Cmd+Z** and **Ctrl/Cmd+Shift+Z** or
  **Ctrl/Cmd+Y** for undo/redo. Buttons also provide undo/redo.
- Toggle blue and pink previous/following onion silhouettes and registration
  crosshairs independently. These live on different canvas backing stores;
  none can become part of the downloaded artwork. The prepared native project
  context remains visible.
- Fit, 150%, 200% or 300% display zoom; scroll the drawing surface to inspect
  details. Native dimensions never change with zoom. Choose the current,
  previous, following or blank drawing as an explicit, undoable seed.
- **Save draft PNG** to download unfinished work as `01-draft.png`, even
  when it is missing registration pins. Reopen a matching single-frame,
  non-interlaced 8-bit RGBA PNG through the local file picker; this is
  undoable. No automatic storage, upload or source mutation.
- **Download candidate PNG** exports only artwork as `01.png` (or the exact
  numbered name for the selected layer). It checks transparent background,
  solid ink, solid 3×3 registration neighborhoods and obvious duplicate
  previous/current/following artwork. The authoritative plan still checks the
  entire source drawing bank, exact project timeline and actual native effect.

Canvas displays internally premultiplied alpha, which may round low-alpha
RGB on normal PNG export. Animei instead decodes the exact straight-RGBA
seed, compares each displayed pixel to its seeded displayed value and restores
the exact original RGBA for every unchanged displayed pixel. The output is a
new bounded, losslessly compressed true RGBA8 PNG. Edited pixels are the
actual brush raster, not a guessed redraw; unchanged straight-RGBA edge and
transparent colors are preserved. The same mechanism applies to a reopened
RGBA8 draft. Browser rasterization of new strokes can vary by implementation.
Do not regard a downloaded candidate as an approved edit.

Work is temporary inside the open page. Save each layer's draft or candidate
before closing or selecting another track. The browser may rename a duplicate
download; explicitly name the reviewed files `01.png`, `02.png`, etc. in a
new, separate **drawings** folder as required by the handoff.

## Review the actual scene and explicitly approve

```sh
python -m anime_engine.project_cels plan project.json pass/request.json pass/handoff drawings --out review
python -m anime_engine.artist_workspace review review --out visual-review
# Inspect visual-review/index.html and actual native review PNGs.
python -m anime_engine.project_cels apply project.json pass/request.json pass/handoff drawings review \
  --accept EXACT_PLAN_SHA256 --out revised
python -m anime_engine.shot_replace verify revised
```

The live paint canvas shows **local drawing coordinates**, not a live
rendered composition. The project planner evaluates every selected frame and
neighbors and isolates the intended shot only after exact explicit approval.
No pose, camera, other source timeline or recording is changed by this
authoring path. Revision and visual acceptance remain separate from painting.

## Original native demonstration

The published original courier portrait is an independent stylized 1080×1920
24 fps silent artwork example. Build it from the supplied original recipes
without a separate ORA batch (the later project-cel preparation will create
the exact needed guide):

```sh
python -c 'from examples.courier_reaction_portrait import build; build("reaction", with_handoff=False)'
```

Create `request.json`:

```json
{"version":1,"shot":"reaction","start":37,"end":39,"layers":[{"layer":"eyes-art","pins":[{"id":"near-lid-anchor","point":[101,97]},{"id":"far-lid-anchor","point":[295,105]}]}]}
```

```sh
python -m anime_engine.project_cels prepare reaction/project.json request.json --out handoff
python -m anime_engine.artist_painter reaction/project.json request.json handoff --out painter
mkdir drawings
```

Open `painter/01.html`, fit or zoom the local 415×185 eye artwork,
and draw a restrained warm eye catchlight and cooler iris accents for the
lower-half-lid pose. Save a draft if needed, then export a valid PNG into
`drawings/01.png`. Use the guarded plan/apply sequence above with
`reaction/project.json request.json handoff drawings`.

For an exact independently reproducible **test-backend** exercise, the
optional Node `@napi-rs/canvas` module can exercise the same generated
pointer handlers, actual Canvas raster and native PNG writer without a
browser UI. This is not a runtime requirement for the HTML tool.
Save the following trusted test recipe into `brush-recipe.json`:

```json
[
 {"kind":"paint","color":"#DFAB72","size":3,"points":[[149.5,90.5],[151.5,91.0],[153.0,91.0]]},
 {"kind":"paint","color":"#FAE4B7","size":2,"points":[[150.0,90.5],[151.5,90.5]]},
 {"kind":"paint","color":"#91A99F","size":2,"points":[[166.5,97.0],[165.5,98.5],[164.5,99.0]]},
 {"kind":"paint","color":"#E0AC72","size":2,"points":[[314.0,98.5],[315.5,99.0]]},
 {"kind":"paint","color":"#FAE4B7","size":1,"points":[[314.5,98.5]]},
 {"kind":"paint","color":"#91A99F","size":1,"points":[[323.0,105.0],[322.5,106.0]]}
]
```

```sh
PYTHONPATH=tests:. python -c 'from test_artist_painter import native_handler; native_handler("painter/01.html", "drawings/01.png", "recipe", "brush-recipe.json")'
python -m anime_engine.project_cels plan reaction/project.json request.json handoff drawings --out review
```

This test used real native raster operations on the existing authored eye
artwork and changed 58 actual straight-RGBA local pixels (the two small
catchlight groups; all untouched pixels exact). Two intentionally touched
edge samples changed alpha by at most two units. The exact native
project-review interval comprises frames 36, 37, 38 and 39; only frames
37–38 visibly change. The proof is deliberately a small artist finishing
pass through the actual drawing interface, not a new major character acting
sequence, a quality score, or a human visual acceptance claim.

## Silhouette-safe palette finishing (original native exercise)

In a held character drawing, a palette or reflected-light adjustment should not
alter the underlying outline registration, even at partially transparent edge
pixels. The native painter can now adjust contiguous ink colors and brush tint
without flattening the differently registered eye, brow and mouth drawings.
This exercise uses `head-art` in the existing original courier reaction shot,
not a new generated character or a live preview of the full animation.

Build the original reaction portrait as above, then choose project frames
`[12,18)` (the near-angle head hold) in the source-bound Artist Workspace.
Use the following local request, prepared as the workspace request or directly
with the independent `project_cels prepare` command:

```json
{"version":1,"shot":"reaction","start":12,"end":18,"layers":[{"layer":"head-art","pins":[{"id":"forehead-register","point":[530,490]}, {"id":"neck-register","point":[520,950]}]}]}
```

Open the prepared painter. Use region fill at low tolerance/opacity on the
existing blue-green hair highlights, then lock the silhouette and draw a
subtle directional rim on the right top hair contour. Start with a low
opacity and small width. Keep the rest of the character and its separate
facial tracks unchanged. For the reproducible optional **native test backend**
(not a browser/stylus claim), save the following local recipe as
`recolor-recipe.json` and use `native_handler` as in the original exercise:

```json
[
 {"kind":"fill","color":"#a6ad91","opacity":40,"tolerance":4,"point":[550.5,225.5]},
 {"kind":"fill","color":"#678c92","opacity":37,"tolerance":7,"point":[360.5,365.5]},
 {"kind":"paint","color":"#b3ae80","size":5,"opacity":32,"lockAlpha":true,"points":[[650.0,212.0],[664.0,220.0],[680.0,230.0],[689.0,238.0],[701.0,250.0],[709.0,260.0],[716.0,270.0],[721.0,280.0],[726.0,290.0],[730.0,300.0],[733.0,310.0],[735.0,320.0],[737.0,330.0],[737.0,340.0],[739.0,350.0],[740.0,360.0],[741.0,370.0],[742.0,380.0]]},
 {"kind":"paint","color":"#a1b7a8","size":3,"opacity":42,"lockAlpha":true,"points":[[513.0,220.0],[548.0,223.0],[577.0,231.0],[605.0,239.0],[633.0,253.0]]}
]
```

```sh
python -m anime_engine.project_cels prepare reaction/project.json request.json --out handoff
python -m anime_engine.artist_painter reaction/project.json request.json handoff --out painter
mkdir drawings
PYTHONPATH=tests:. python -c 'from test_artist_painter import native_handler; native_handler("painter/01.html", "drawings/01.png", "recipe", "recolor-recipe.json")'
python -m anime_engine.project_cels plan reaction/project.json request.json handoff drawings --out review
# Inspect native review images, then accept only the exact reviewed plan SHA.
```

On the measured native Canvas backend, this 1080×1920 head drawing changed
9,217 local RGBA pixels, including 602 partially transparent edge pixels,
with the complete alpha channel (2,073,600 samples) identical. All 1,808,610
fully transparent pixels retained their exact original RGBA, and no changed
pixel appeared below the intended hair region (`y >= 475`). These are actual
local PNG byte comparisons, not a claim about automatic aesthetic correctness.

The authoritative project pass retains the existing review and approval
requirements; color controls do not bypass source validation, candidate PNG
checks or explicit isolated application. Use a fresh review for every revised
candidate. These are palette-finishing tools, not an automated anatomy, edge
repair or lighting renderer.

## Local finishing with a protected rectangular boundary

A held facial cel often needs a local correction without accidentally
painting across the neighboring eye, eyelid, or transparent antialiasing.
Use the same original 415×185 `eyes-art` drawing and project interval
`[37,39)` from the original native demonstration above. Mark these two
native rectangles in turn:

- Near iris: x `[138,180)`, y `[82,109)`.
- Far iris: x `[301,331)`, y `[89,113)`.

Use a low-tolerance connected color fill on the existing teal iris-edge ink
and a few tiny silhouette-locked reflected-light strokes. Clear or replace
the marquee when moving to a different region. Leave the registration pin
neighborhoods and separate face layers unchanged. For an exact optional
native test-backend exercise (not a human artist or browser claim), replace
the prior `brush-recipe.json` with:

```json
[
  {"kind":"select","points":[[138.2,82.2],[179.6,108.8]]},
  {"kind":"fill","color":"#8aa99a","opacity":60,"tolerance":15,"point":[145.5,90.5]},
  {"kind":"paint","color":"#e8b67b","size":3,"opacity":76,"lockAlpha":true,"points":[[149.5,90.5],[151.0,91.0],[153.0,91.0]]},
  {"kind":"paint","color":"#fcdfab","size":2,"opacity":92,"lockAlpha":true,"points":[[150.0,90.5],[151.5,90.5]]},
  {"kind":"paint","color":"#b0be9e","size":2,"opacity":67,"lockAlpha":true,"points":[[167.0,97.0],[165.5,98.5],[164.0,99.5]]},
  {"kind":"select","points":[[330.6,112.7],[301.3,89.1]]},
  {"kind":"fill","color":"#8aa99a","opacity":55,"tolerance":15,"point":[311.5,98.5]},
  {"kind":"paint","color":"#e8b67b","size":3,"opacity":72,"lockAlpha":true,"points":[[314.0,98.5],[315.5,99.0]]},
  {"kind":"paint","color":"#fcdfab","size":1,"opacity":92,"lockAlpha":true,"points":[[314.5,98.5]]},
  {"kind":"paint","color":"#b0be9e","size":1,"opacity":70,"lockAlpha":true,"points":[[323.0,105.0],[322.5,106.0]]}
]
```

Run the same `native_handler` and guarded review/application commands as in
the original demonstration. `select` is a test recipe action that dispatches
the actual marquee pointer handlers. It uses display coordinates translated
to integer native pixel bounds, matching the editable tool. This example
changes the two reflected-light catchlights and restrained iris-edge color;
it does not repaint the character's face or alter the expression timing.

Measured native Canvas raster: 147 changed straight-RGBA pixels, including
11 partly transparent edges; all 74,921 pixels outside the two selected
rectangles and all 72,284 fully transparent pixels remain byte-exact in
straight RGBA. All 76,775 alpha bytes remain exact. The test fixture also
checks an opaque brush, translucent brush/eraser, opaque eraser and connected
fill deliberately crossing a selection boundary, the single-pixel corner
case, cancellation, undo/redo, seed/reset, and draft reopen. A simulated
200% zoom with offset client bounds maps to the same native selection after
returning to fit. Neither this raster test nor the actual native project
review substitutes for interactive verification in a browser or stylus.

## Contour-local hair finishing with freehand lasso

The original near-angle `head-art` hold at `[12,18)` can be reused from
the silhouette-safe palette exercise. Instead of a rectangle, lasso the
existing upper hair highlight and its neighboring top-right reflected-light
band. Keep the colder left hair lock, underlying ink contours and face
untouched. Use connected fill at low tolerance on the existing hair
highlight, then a couple of small locked brush strokes in a warmer reflected
color. This exercise is a local palette correction, not new character art.

For an exact test-backend reproduction, use the same source-bound preparation
as the silhouette-safe exercise, and substitute the following recipe:

```json
[
  {"kind":"lasso","points":[[454,234],[477,208],[509,185],[548,178],[596,186],[641,201],[685,222],[720,257],[747,298],[746,333],[724,319],[698,300],[671,284],[644,267],[619,255],[595,244],[569,237],[544,232],[519,234],[491,236],[470,238],[454,234]]},
  {"kind":"fill","color":"#b4ae87","opacity":34,"tolerance":10,"point":[550.5,225.5]},
  {"kind":"fill","color":"#e0c49a","opacity":44,"tolerance":10,"point":[530.5,220.5]},
  {"kind":"paint","color":"#cbbb95","size":2,"opacity":40,"lockAlpha":true,"points":[[531.0,220.0],[550.0,220.0],[568.0,224.0],[589.0,230.0],[610.0,236.0],[632.0,247.0],[654.0,257.0],[675.0,271.0],[696.0,285.0]]},
  {"kind":"paint","color":"#b9a982","size":4,"opacity":18,"lockAlpha":true,"points":[[440.0,232.0],[475.0,222.0],[506.0,213.0],[545.0,210.0],[579.0,215.0],[616.0,225.0],[650.0,238.0],[692.0,263.0],[744.0,306.0]]}
]
```

The `lasso` recipe action dispatches the real generated pointer handlers:
a native contour is traced and automatically closed on release. At low
opacity the last locked brush deliberately crosses the lasso bounds; the
editable art remains protected outside the selected shape.

Measured native Canvas candidate: 15,548 pixel centers selected, 6,173 local
straight-RGBA pixels changed, 32 of them at partially transparent edges.
All 2,058,052 pixels outside the lasso remain byte-exact, including 21,519
visible ink pixels **inside its bounding rectangle** that a simple marquee
would not protect. All 2,073,600 alpha samples and 1,808,610 fully transparent
RGBA pixels are identical. The original/candidate crop was inspected; the
existing teal highlight is warmer without a silhouette or facial change.
The native test also verifies concave and self-crossing selection, canceled
and empty traces, point-cap rejection, scrolling/zoom coordinates, bounded
paint/fill/erase, unchanged history on a notch-only stroke, undo/redo, draft
reopen, and isolated revision. This is real raster verification using a
simulated DOM, not an interactive browser/stylus demonstration.

## Soft-tip face and hair lighting (original native exercise)

For the existing near-angle `head-art` pose, reuse the exact guarded
`[12,18)` source request and native 1080×1920 cel from the earlier
silhouette-safe palette exercise. The soft brush supports a quieter
interior lighting pass rather than replacing the character drawing:
define a lasso safely inside the face contour and paint small, subtle
cool shadow and warm highlight transitions. Keep the silhouette locked
to retain the alpha of every existing edge. Trace another lasso around
the hair highlight; paint restrained reflected light with a low-hardness
tip. The separate eye, brow, mouth and body art is unchanged.

For a reproducible optional *test-backend* exercise (not an interactive
browser claim), save the following as `brush-recipe.json`, use the
source-bound `artist_pass prepare` or independent project-cel prepare and
painter commands above, then run `native_handler(..., "recipe",
"brush-recipe.json")` as in the previous exercises. The recipe's
`hardness` setting drives the same UI control and real pointer handlers;
the absence of a value means the default 100% crisp tip.

```json
[
  {"kind":"lasso","points":[[420,481],[452,462],[489,438],[525,405],[546,383],[582,397],[624,412],[663,428],[695,455],[713,494],[719,538],[720,597],[714,660],[696,728],[674,791],[638,847],[602,887],[557,906],[527,896],[480,872],[439,826],[406,776],[383,715],[374,658],[375,609],[392,548],[406,507],[420,481]]},
  {"kind":"paint","color":"#9a5b61","size":96,"hardness":4,"opacity":23,"lockAlpha":true,"points":[[403,602],[409,635],[418,671],[434,700],[448,714]]},
  {"kind":"paint","color":"#9d5d5b","size":96,"hardness":8,"opacity":19,"lockAlpha":true,"points":[[444,741],[453,766],[469,797],[489,827],[515,851],[544,870]]},
  {"kind":"paint","color":"#b77868","size":80,"hardness":12,"opacity":20,"lockAlpha":true,"points":[[672,747],[657,777],[638,806],[618,833],[588,858],[557,876]]},
  {"kind":"paint","color":"#ffe1b0","size":96,"hardness":4,"opacity":26,"lockAlpha":true,"points":[[592,471],[620,485],[642,503],[658,530],[669,561],[676,587]]},
  {"kind":"paint","color":"#ffcda1","size":96,"hardness":9,"opacity":24,"lockAlpha":true,"points":[[665,657],[658,674],[650,690],[640,702]]},
  {"kind":"paint","color":"#f9bc98","size":70,"hardness":3,"opacity":18,"lockAlpha":true,"points":[[482,692],[494,696],[512,701]]},
  {"kind":"paint","color":"#ffe1aa","size":27,"hardness":12,"opacity":33,"lockAlpha":true,"points":[[610,651],[613,668],[615,687],[617,706],[616,721]]},
  {"kind":"lasso","points":[[348,408],[364,363],[391,317],[424,284],[467,250],[497,233],[534,223],[568,224],[608,237],[647,257],[681,282],[714,315],[726,355],[709,365],[684,338],[650,313],[614,289],[580,271],[548,262],[512,268],[476,286],[443,314],[409,352],[385,400],[366,434],[348,408]]},
  {"kind":"paint","color":"#b6bc98","size":74,"hardness":6,"opacity":26,"lockAlpha":true,"points":[[453,277],[482,252],[516,237],[551,234],[583,240],[613,252],[648,271],[679,294],[704,320]]},
  {"kind":"paint","color":"#7cb1b9","size":54,"hardness":3,"opacity":27,"lockAlpha":true,"points":[[376,399],[392,364],[413,330],[437,302],[467,279]]},
  {"kind":"clear"}
]
```

Review the candidate with the actual project-cel or artist-pass review
command and explicitly accept only the exact reviewed plan. The source
drawing and source project stay unchanged; the change is scoped to one
held cel and its selected interval. The same boundary/alpha protections
as the existing native painter apply; soft tips do not make an
automatically matched multi-pose lighting pass. Real artist acceptance
must also inspect adjacent shots and maintain lighting continuity across
other poses.

Measured on the optional native Canvas backend: the two independently
checked lasso regions cover 151,674 native pixel centers; 88,978 actual
local RGBA pixels changed, including 71,357 within the face region and
17,621 within the hair region. All 2,073,600 alpha samples are identical
(including the one partly transparent pixel whose RGB was edited), all
1,808,610 fully transparent pixels remain straight-RGBA exact, and all
1,921,926 pixels outside the two selections are unchanged. The actual
composed before/after reviewed head pose shows the softer light/shadow
transitions; separately registered expression, neck and coat artwork
remain unchanged. The experiment is a finishing pass, not a guarantee
of professional character artwork, pose acting or real-time input speed.

## Tonal glaze wardrobe finishing (original Rainlight exercise)

The original [Rainlight](RAINLIGHT.md) scene has independent sleeve and
scarf-tail cels with existing seam ink, broad color planes and an animated
warm lantern. Choose its natural held interval `[92,96)` for one isolated
finishing study, not an automatic lighting change across all poses. Paint
a soft cool Multiply pass in the sleeve underside and elbow fold, then a
restrained warm Screen pass on the raised interior surface. The second
track adds a quiet scarf fold shadow and reflected edge. Keep the existing
cuff decoration, seam drawing and silhouette. Neither mode invents new
geometry or changes the character's path or timing.

Build the original local project and select the exact shot:

```sh
python -m examples.rainlight build rainlight
python -m anime_engine.artist_workspace build rainlight/project.json --frame 91 --frame 92 --frame 95 --frame 96 --out workspace
```

Export an Artist Workspace request for shot `rainlight`, frames 92–95, with
these artist-chosen local registration pins (the workspace attaches the
exact source identity):

```json
{
  "version": 1, "shot": "rainlight", "start": 92, "end": 96,
  "layers": [
    {"layer": "sleeve", "pins": [
      {"id": "shoulder-register", "point": [103,160]},
      {"id": "fold-register", "point": [148,470]},
      {"id": "cuff-register", "point": [373,413]}
    ]},
    {"layer": "scarf-tail", "pins": [
      {"id": "central-register", "point": [205,178]},
      {"id": "tail-register", "point": [121,330]}
    ]}
  ]
}
```

Prepare the ordinary source-bound painter through Artist Pass, then
draw each selected track and review both candidates together:

```sh
python -m anime_engine.artist_pass prepare rainlight/project.json request.json --out pass
# Use pass/painter/index.html and download separately reviewed 01.png and 02.png to drawings/.
python -m anime_engine.artist_pass review rainlight/project.json pass drawings --out review
# Inspect actual native before/after frames and separately accept the exact plan.
python -m anime_engine.artist_pass apply rainlight/project.json pass review --accept EXACT_PLAN_SHA256 --out revised
python -m anime_engine.shot_replace verify revised
```

For an optional repeatable test-backend exercise, save these two trusted
recipes and dispatch the same generated pointer handlers with the optional
Node Canvas `native_handler` as in the other exercises above. The
`glaze` key selects the actual UI mode; leaving it out uses Normal.

**Sleeve recipe**

```json
[
  {"kind":"lasso","points":[[30,75],[130,75],[197,105],[211,172],[214,253],[184,346],[177,418],[206,407],[277,389],[329,378],[353,455],[305,480],[248,513],[190,549],[112,554],[37,520],[30,400],[30,280],[30,75]]},
  {"kind":"paint","glaze":"multiply","color":"#687caa","size":96,"hardness":12,"opacity":34,"lockAlpha":true,"points":[[70,190],[71,241],[69,294],[67,343],[66,391],[67,442],[80,473],[110,500],[145,513],[180,509],[221,489],[267,472],[314,453],[339,445]]},
  {"kind":"paint","glaze":"multiply","color":"#436079","size":52,"hardness":9,"opacity":29,"lockAlpha":true,"points":[[157,338],[150,385],[143,407],[148,427],[160,453],[180,459],[204,453]]},
  {"kind":"paint","glaze":"screen","color":"#ecc38d","size":96,"hardness":6,"opacity":13,"lockAlpha":true,"points":[[147,164],[151,219],[147,275],[137,327],[124,375],[123,412],[139,441],[171,447],[213,439],[252,430],[292,418],[324,406]]},
  {"kind":"clear"}
]
```

**Scarf-tail recipe**

```json
[
  {"kind":"lasso","points":[[294,24],[310,24],[294,53],[263,89],[239,141],[229,194],[216,244],[188,305],[159,357],[137,405],[120,423],[93,411],[79,375],[81,329],[107,288],[139,241],[162,192],[181,140],[203,87],[230,50],[266,30],[294,24]]},
  {"kind":"paint","glaze":"multiply","color":"#776099","size":82,"hardness":10,"opacity":27,"lockAlpha":true,"points":[[228,108],[216,141],[205,186],[195,223],[175,268],[149,307],[128,341],[113,378]]},
  {"kind":"paint","glaze":"screen","color":"#e5a67a","size":40,"hardness":4,"opacity":12,"lockAlpha":true,"points":[[290,42],[264,77],[248,115],[239,159],[230,205],[216,248],[191,291],[166,335],[139,378],[127,402]]},
  {"kind":"clear"}
]
```

The identical soft-shadow recipe, run on the original sleeve with only
the blend choice changed, makes the practical tradeoff measurable. On
1,340 jointly changed fully opaque dark-ink pixels (original maximum RGB
component below 80), Normal tint lightened at least one channel of all
1,340; Multiply lightened none. At native local coordinate `[68,181]`,
the original dark edge was `[28,46,66,255]`, Normal became
`[54,72,101,255]`, while Multiply became `[22,38,59,255]`. The original
edge stays dark rather than receiving a milky tint. A separate
Screen pass can intentionally lift light when limited to its selected
material. These observations measure an actual local rendered asset, not
professional art acceptance or automatic room-light simulation.

The composed candidate uses both Multiply and Screen. Its exact two local
rasters (664×580 sleeve and 370×504 scarf-tail) changed 85,303
straight-RGBA pixels: 61,941 sleeve, 23,362 scarf-tail, including 2,781
partially transparent edge-color pixels. All 571,600 original alpha bytes,
462,156 transparent RGB/alpha pixels, and 450,838 pixels outside the
selected contours were identical. These are measured, lasso-bounded
artist edits of the original drawings rather than a newly generated
character.


## Dark-ink reserve under broad reflected light (original Rainlight exercise)

In a fresh local build of the original Rainlight scene, the near sleeve and
side-lock receive a warm lantern reflection and a cooler hair sheen.
These are ordinary editable held-cel patches, rather than a new character or
a flattened frame. Without the reserve, the wider soft Screen strokes also
lift the dark fold/cuff and hair contours, visibly washing out the linework.
The reserve keeps these contours dark while retaining the stroke's brightness
on lighter areas. Adjust its cutoff for each material; the best cutoff for the
blue hair is not necessarily the best value for the teal cloth.

Prepare a new guarded Artist Pass for project frames [92, 96), requesting
two registered layers (sleeve pins [103,160], [148,470], [373,413]; side-lock
pins [130,50], [120,200], [93,350]). Use the separately editable native
current cels in the generated painter. On the same original source, the
following trusted test-backend recipes exercise the actual generated pointer
handlers; the optional `inkCutoff` key selects the new checkbox and cutoff.
Omit that key for the ordinary (unreserved) Screen comparison. For real
artwork, inspect the local originals and choose your own stroke before the
guarded project review.

**Sleeve recipe**

```json
[
 {"kind":"lasso","points":[[148,346],[181,352],[187,402],[212,413],[260,393],[322,374],[340,385],[422,368],[432,420],[402,461],[340,476],[277,500],[222,525],[155,544],[114,518],[129,448],[135,393],[148,346]]},
 {"kind":"paint","glaze":"screen","inkCutoff":80,"color":"#ffc58e","size":94,"hardness":9,"opacity":29,"lockAlpha":true,"points":[[400,384],[367,398],[329,410],[291,421],[251,435],[214,446],[174,448]]},
 {"kind":"clear"}
]
```

**Side-lock recipe**

```json
[
 {"kind":"paint","glaze":"screen","inkCutoff":66,"color":"#a6c5e1","size":82,"hardness":12,"opacity":26,"lockAlpha":true,"points":[[143,37],[141,68],[135,100],[132,130],[131,163],[130,195],[120,230],[111,268],[97,302],[83,344]]}
]
```

The matching unreserved Screen recipes lift 935 dark opaque sleeve pixels
and 1,005 dark opaque side-lock pixels at their respective cutoff. The
reserved version changes none of these, while all fully opaque pixels above
the cutoff + 32 match the unreserved result exactly (including 16,297 pixels
with changed color). All 454,820 source alpha samples and all transparent
RGBA remain exact; the two protected candidates change 32,506 local pixels.
This is a measured original material-finishing demonstration, not automatic
ink detection, relighting, or a studio-quality guarantee. The native review
still requires explicit approval and the ordinary project source safeguards.
The short four-frame hold deliberately demonstrates a localized editable
pass; a full shot's continuous reflected light would need coordinated
finishing across neighboring drawings rather than applying this single hold
as a finished production lighting solution.


## Material-selective finishing in actual Chromium (original Rainlight)

A broad Screen glaze can wash the contrasting colors of a costume into one
value. A sampled material mask allows intentionally wide, soft brush motion
without accidentally tinting nearby details. On the original Rainlight
sleeve and scarf-tail native cels for project frames [92, 96), isolate the
bright gold cuff lines (including several disconnected diamond motifs) and
the rose fabric independently. The sleeve's rectangle bounds the editing
region; the material click selects only similar gold colors inside it.
The scarf's sample excludes its different-colored gold piping and darkest
outline. Move to the locked Screen brush and stroke across the selected
region. The material mask remains fixed as the paint changes the colors.

Prepare a new guarded Artist Pass with the sleeve registration pins
[103,160], [148,470], [373,413] and scarf-tail pins [205,178], [121,330].
Use the generated local painter pages for the requested four-frame hold.
These trusted reproducible local browser-test recipes demonstrate the
actual controls and pointer paths; for real artwork choose your own
regions, tolerance and color after inspecting the native source. Remove
the material row for the ordinary geometry-only comparison.

**Sleeve recipe**

```json
[
 {"kind":"select","points":[[325.5,361.5],[426.5,461.5]]},
 {"kind":"material","point":[392.5,418.5],"tolerance":64},
 {"kind":"paint","glaze":"screen","color":"#ffe6b9","size":86,"hardness":35,"opacity":74,"lockAlpha":true,"points":[[352.5,394.5],[373.5,395.5],[390.5,409.5],[385.5,432.5],[360.5,435.5]]},
 {"kind":"clear"}
]
```

**Scarf-tail recipe**

```json
[
 {"kind":"select","points":[[69.5,49.5],[303.5,429.5]]},
 {"kind":"material","point":[159.5,290.5],"tolerance":45},
 {"kind":"paint","glaze":"screen","color":"#f6b393","size":92,"hardness":10,"opacity":33,"lockAlpha":true,"points":[[219.5,142.5],[204.5,178.5],[188.5,220.5],[165.5,260.5],[142.5,303.5],[124.5,349.5],[125.5,382.5]]},
 {"kind":"clear"}
]
```

Actual Chromium 158.0.8127.0 at a local desktop-sized viewport sampled
the sleeve's RGB #fcd092 with tolerance 64 and selected 372 visible native
pixels; the scarf sampled #8e5a62 with tolerance 45 and selected 29,820.
The identical broad Screen strokes without the material gate also changed
5,695 nonmatching sleeve and 1,709 nonmatching scarf pixels. The material
gated version preserved all of those non-target pixels, gave byte-identical
results to the ordinary version *inside* the selected regions, and changed
372 gold pixels and 24,592 rose pixels. All source alpha samples and hidden
transparent RGB stayed unchanged. Both actual browser downloads were saved
as drafts, reopened locally, and exported again with exact original
candidate RGBA. This proof preserves metallic glints over a dark cuff and
adds shade-aware fabric sheen while leaving the other palette intact.
It's a registered local finishing proof, not semantic color segmentation,
automatic materials, professional character art certification, or
full-shot lighting continuity: neighboring cels need a coordinated
finishing pass for an actual continuous lighting design.

## Bounds, safety, and remaining limitations

The current source guard allows one to four registered standalone held-cel
layers, at most four million combined local pixels and a short bounded
project hold. Each page is self-contained, capped at 24 MiB, with 80 MiB
aggregate page budget. Local PNGs are at most 32 MiB, matching the exact
registered dimensions; the import checks PNG structure, CRCs, color format,
rejects animation and bounds decompression to the exact scanline allocation.
Undo history is capped at 24 snapshots and a conservative 48 MiB nominal
history allowance (at least one local state). Region fill uses a bounded
5-byte-per-native-pixel visit queue and visited mask, plus two RGBA snapshots;
there is no unbounded recursion or scan outside the registered image. Selected
brush/eraser operations use the existing bounded coverage mask (including at
full opacity) and clip actual writes to integer rectangle bounds; selected
fill constrains its traversal. The rectangular selection needs no full-size mask. A freehand lasso uses
one bounded byte per native pixel (maximum four million), and its scanline
work is capped at 512 accepted trace points and four million edge checks;
redundant samples within one native pixel are ignored, and a trace exceeding
the bound is rejected, not silently simplified. While dragging, only the
display overlay is redrawn. On a lasso-constrained stroke, the existing
bounded coverage mask is cleared outside the hard selection before actual
compositing; a fill cannot traverse outside the mask. The previous mask may
be retained temporarily during a replacement trace. Selection movement
redraws only the registration overlay. Soft-tip coverage computes at most the bounded native segment
rectangle per pointer sample (maximum four million pixel centers), using
the existing temporary raster and at most one RGBA segment read in
addition to the existing guarded compositing path. The 100% hard tip
retains the original fast path; soft tips use extra CPU work for pixel
distances and do not promise interactive latency on all hardware.
This is not a guarantee on total
browser RAM, decode allocations or a different workstation; use the existing
ORA editor route if the page or a normal browser's resources are insufficient.

Project source names and metadata are inert escaped JSON, labels use DOM text,
and script/CSS hashes with a restrictive content-security policy allow only
the embedded source images and user-selected local Blob decoding. No network,
external script, form action, model or cloud service is invoked. Output
contains actual original reference art, so keep private character work
private. Nothing is uploaded or applied automatically.

Sampled material selection performs at most one bounded native rectangle
scan (four million pixels) of displayed RGB from the active artwork, and
retains one byte per native pixel like the lasso. It ignores transparent
pixels and intersects any prior mask. It snapshots neither undo history
nor source uploads. Rendering its hard pixel contour uses the already
allocated scratch canvas and one temporary RGBA bounding-box image, not
the art raster. The selection guide does not enter exported bytes. Material
selection uses RGB similarity rather than semantic membership: similar
colors on non-target objects can also be selected unless restricted by
a rectangle/lasso. A brush, eraser and fill cannot write outside the
frozen gate, and alpha protection still depends on the chosen paint mode.

Dark-ink reserve uses the same bounded loop: multiply existing mask ×
opacity by `t*t*(3-2*t)`, where `t=clamp((max(R,G,B)-cutoff)/32,0,1)` on
the original displayed pre-action channel values. No extra image or mask
allocation, and region connectivity is unchanged (a protected matching pixel
may still connect other matching pixels). The cutoff does not claim perceptual
luminance or source-aware semantic linework; very dark fill will also remain
protected and Canvas may normalize translucent RGB values. With reserve off,
the multiplier is exactly one and the previous glaze behavior remains.

Multiply and Screen reuse the existing per-pixel locked-brush and connected
fill traversal; there is no extra full-size layer or semantic model.
The blend targets for base byte (b) and tint byte (c) are
`b*c/255` and `255-(255-b)*(255-c)/255`; the final byte is rounded
after interpolation from the pre-action base by the existing stroke
mask × opacity (or fill opacity). The previous Normal expression is
unchanged. Browser-specific displayed RGB and antialiasing can still vary;
the unchanged displayed-pixel restoration remains authoritative for exact
straight-RGBA preservation.

The native painter is intentionally a small brush/eraser/recolor cel tool, not a
layered brush system, animation timeline, deformable mesh editor or full
Krita replacement. It includes simple straight-segment brush assistance,
display-only horizontal mirroring and 15° view rotation, hard rectangular and freehand lasso
boundaries, and sampled material range feathering. It has no arbitrary
geometric selection feathering, whole-cel mirror command, scaling or arbitrary rotation of selected ink,
editable vector paths or full-project live composition. Tests include actual generated
event handlers with the real Node Canvas raster backend, exact untouched
straight-RGBA checks, draft reopen, erasure, undo/redo, invalid file and
registration rejection, actual candidate PNGs, and guarded native
plan/apply to a new project copy. The portable native Canvas test backend simulates the DOM. An optional
actual local Chromium test now validates the generated file-based document
with real mouse-coordinate selection/painting at desktop and narrow
viewports, undo/redo, downloads, draft reopen, exact reopened candidate
RGBA, and guarded native project application. It uses a caller-supplied
test Chromium executable and optional Python Playwright, not browser
installation, a logged-in browser session, or a website. Run it explicitly:

```sh
ANIMEI_CHROMIUM_TEST_BINARY=/absolute/path/to/chromium \
  python -m unittest discover -s tests -p test_artist_painter.py -v
```

The browser receives no network requests outside the local file/data/blob
workflow. This is one actual Chromium build and controlled viewport
exercise, not certification of other browsers, real touchscreen/stylus
input, or human artist acceptance. The ordinary Python source/guard tests
do not require Node, the optional Canvas module, Playwright or Chromium.

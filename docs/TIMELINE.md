# Local multi-shot projects

A project connects independently editable scenes into an original shot order.
This implementation supports **hard cuts, bounded two-shot dissolves and an
optional single master recording or explicit PCM clip mix**. It is not a full NLE, automatic layout tool or voice mixer. Draw and animate each shot normally with
Animei, then trim and assemble those scenes without rewriting their artwork,
rigs, keyframes or camera. A single frame-accurate integer clock drives cuts.

## Make a project

```text
trail-signal/
  project.json
  wide/
    scene.json
    background.png
    ...
  detail/
    scene.json
    ...
```

`project.json`:

```json
{
  "version": 1,
  "canvas": {"width": 384, "height": 216, "fps": 24},
  "shots": [
    {"id": "establish", "scene": "wide/scene.json", "start": 6, "end": 30},
    {"id": "lantern-detail", "scene": "detail/scene.json", "start": 4, "end": 28},
    {"id": "return", "scene": "wide/scene.json", "start": 34, "end": 46}
  ]
}
```

`start` is the first **source frame**; `end` is exclusive. Omit `start` for
zero and `end` to use all remaining source frames. The example is 60 frames at
24 fps (2.5 seconds). The first cut occurs at project frame 24, second at 48.
Project frame 23 shows wide source frame 29, project 24 shows detail source
frame 4, project 47 detail source frame 27, and project 48 shows wide source
frame 34. There are no added transition frames or hidden gaps. Repeating a
source scene with unique shot IDs is allowed. A shot retains its own scene's
camera, keyframed layer order, pivots, artwork and other supported features.

## Validate, inspect, edit and preview

From the repository root (with Pillow installed), generate the original silent
storyboard and inspect its cuts:

```sh
python examples/timeline_demo.py renders/trail-signal
python -m anime_engine.timeline validate renders/trail-signal/project.json
python -m anime_engine.timeline preview renders/trail-signal/project.json --frame 24 --out renders/trail-signal/cut.png
```

The validation JSON gives both source and timeline ranges for every shot. Keep
in mind that the trim values below are absolute **source frames**, not timeline
positions and not seconds. To adjust the edit, write a new project version:

```sh
python -m anime_engine.timeline trim renders/trail-signal/project.json --shot lantern-detail --start 8 --end 28 --out renders/trail-signal/cut-v2.json
python -m anime_engine.timeline reorder renders/trail-signal/cut-v2.json --order establish return lantern-detail --out renders/trail-signal/cut-v3.json
python -m anime_engine.timeline save renders/trail-signal/cut-v3.json --out renders/trail-signal/final-edit.json
```

The original project and source scene files are unchanged. All edits validate
before atomic publication with no overwrite. To add or remove a shot, edit a
new copy of the small JSON manifest in your editor and run validate again.
Keep new manifests beside the original project so relative scene paths stay
valid. Reorder requires exactly one occurrence of every shot ID; no silent
duplicates or omissions. Preview refuses an existing target.

Programmatic integration:

```python
from anime_engine.timeline import Project
p = Project("renders/trail-signal/project.json")
shot, source_index = p.shot_at(24)
assert shot.id == "lantern-detail" and source_index == 4
p.frame(24).save("cut-preview.png")
```

`Project` supplies the same frame, width, height, fps, duration and audio
interface as the scene renderer, plus deterministic timeline boundaries and
shot records. It does not retain a decoded copy of every shot. It validates
one source scene at a time and keeps one active decoded scene outside a
dissolve; at most two source scenes are retained during an overlap. Compatible
render caches are invalidated when the cached scene leaves the active edit. The `render-project` integration
can stream frames without first building a directory of temporary PNGs.

## Optional dissolve between shots

Set an incoming shot's optional integer `"dissolve": 6` in the manifest to
overlap its first six source frames with the preceding shot's last six:

```json
{"id": "lantern-detail", "scene": "detail/scene.json", "start": 4, "end": 28, "dissolve": 6}
```

In the original 24 FPS example, this moves the second shot's timeline start
from 24 to 18. The blend occupies the half-open timeline range [18,24).
Project frame 18 mixes wide source frame 24 with detail source frame 4;
frame 23 mixes wide frame 29 with detail frame 9. The next frame is full
detail frame 10. The final hard cut now occurs at project frame 42, and
the whole sequence is 54 frames / 2.25 seconds. No frames are inserted or
resampled.

For an overlap of N frames, the incoming weight at overlap index k is
(k+1)/(N+1), while the outgoing weight is its complement. Both source
clocks advance every frame. By default the engine retains the original
straight-channel RGBA blend in the stored color space. An opt-in
premultiplied-alpha mode below corrects color interpolation of transparent
pixels without changing source mapping or duration. Neither is optical flow,
a linear-light color grade, a mask effect or a camera interpolation.

An absent or zero dissolve remains the original pixel-identical hard cut.
First shot dissolve must be zero. Overlap is capped at two seconds and
120 frames, and the incoming and outgoing overlaps combined must leave at
least one pure frame in each shot (no triple overlap). A pair of different
scenes must stay within the existing 64-million decoded source pixel budget
combined, not 64 million each. A same-source overlap reuses one decoded scene.
Only the outgoing scene uses the optional patch cache during a different-source
dissolve; the incoming scene rolls forward as active when the overlap ends.

Create or remove a transition without changing source scenes:

```sh
python -m anime_engine.timeline dissolve renders/trail-signal/project.json --shot lantern-detail --frames 6 --out renders/trail-signal/dissolved.json
python -m anime_engine.timeline preview renders/trail-signal/dissolved.json --frame 20 --out renders/trail-signal/blend.png
python -m anime_engine.timeline validate renders/trail-signal/dissolved.json
```

Use `--frames 0` to remove it in a new version. Trim/reorder operations keep
the transition attached to its incoming shot, and validate the resulting
new neighbors/durations. They reject a now-invalid overlap instead of
silently changing it. Checkpoints retain the transition field as part of the
shot revision. The summary's `cuts` lists hard cuts only; `dissolves` lists
the overlap ranges. `shot_at(index)` still returns the first/outgoing source
during a blend; `frame_sources(index)` returns all (shot, source frame,
exact Fraction weight) tuples. An overlap preview reports both source
frames and weights.

### Opt-in premultiplied-alpha dissolve

For transparent scenes intended for compositing, add the optional mode to
the **incoming** shot with a positive dissolve:

```json
{"id":"lantern-detail","scene":"detail/scene.json","start":4,"end":28,
 "dissolve":6,"dissolve_alpha":"premultiplied"}
```

Or edit a new manifest:

```sh
python -m anime_engine.timeline dissolve project.json --shot lantern-detail --frames 6 --alpha-mode premultiplied --out alpha-edit.json
```

With incoming rational weight n/d, let outgoing weight be m/d with
m = d-n. For straight source RGBA channels C₁,A₁ and C₂,A₂, the exact
weighted alpha numerator is Q = mA₁+nA₂. Each output straight color
channel is (mA₁C₁+nA₂C₂)/Q, output alpha is Q/d. Quantize once to the nearest
8-bit integer, half up; quantized-zero-alpha pixels are transparent black.
The math uses the exact weighted alpha, not the already-rounded output alpha.
For example, fading opaque red into transparent black at half weight
gives (255,0,0,128), not a darkened (127,0,0,127). Over an opaque background
the result agrees with weighted source premultiplied colors up to normal
output quantization. This corrects transparent-edge darkening; overlapping
visible source objects still intentionally overlap during a dissolve.

Omitting `dissolve_alpha`, or explicitly selecting `straight`, preserves
the existing byte-identical legacy blend. Opt-in may differ even for fully
opaque inputs because it uses explicit nearest-integer rounding. Change
back using `--alpha-mode straight`; `--frames 0` removes both dissolve and
mode. A mode without a positive dissolve is invalid. Trim/reorder,
checkpoints and portable bundles retain the incoming shot's selected mode.
Frame source weights and positions are unchanged. Project summaries,
review exports and PNG frame records report the opt-in mode.

Inputs and PNG output are still **straight/unassociated RGBA**. The mode
describes the calculation, not a different PNG alpha format. The integer
math is in the stored channel space, not linear-light color management;
use PNG sequences for alpha interchange (ordinary MP4 does not retain
transparency).

Project master audio remains anchored to timeline time zero, not to either
shot. Adding an overlap shortens the authored presentation and therefore
the audio pad/trim duration; it never stretches or crossfades the recording
itself. When editing a dialogue-driven project, adjust the recording or shot
timing explicitly if necessary to keep cues aligned.

## Optional project master audio

For an authorized local voice recording or a previously mixed PCM recording,
add one optional top-level field to the manifest:

```json
"audio": "sound/master.wav"
```

The path is relative to the project directory, must be normalized and contained
within it after symlink resolution, and must be an uncompressed mono/stereo
PCM WAV (8–96 kHz, 1–4 bytes per sample, at most 64 MiB). If neither
`audio` nor `audio_clips` is present, the project is silent. Empty/null audio, missing/escaping paths, disguised playlists
and truncated recordings are rejected. No downloading or automatic mixing.

Sample zero of the recording is project time zero. Shot trims and reorder
operations preserve the master reference and its project-time alignment;
they do **not** move audio with individual shots. If edits change the project
length, export pads the recording with silence or trims it to the nearest
48 kHz sample of the frame-authoritative project duration. Speech is never
stretched. All scenes themselves must still be silent; attached shot audio
is rejected even if a master recording is specified.

```sh
python examples/project_audio_demo.py renders/master-proof
python -m anime_engine.timeline validate renders/master-proof/project.json
python -m anime_engine render-project renders/master-proof/project.json --out renders/master-proof/proof.mp4
python -m anime_engine verify-project renders/master-proof/project.json renders/master-proof/proof.mp4
```

This original diagnostic uses timed noise pulses, not a soundtrack. The
renderer uses one H.264 video stream and one 48 kHz AAC audio stream; the
verifier checks both streams' zero-start and duration, fully decodes all
video frames and confirms contiguous decoded audio timestamps/sample counts.
The MP4's presentation clock controls the end of playback (AAC may decode
up to 1023 trailing pad samples). For multiple authored audio clips, use the
separate explicit mixer below rather than attaching audio to individual shots.

## Explicit project audio clip mixer

For multiple authorized local recordings, replace the optional master field
with an `audio_clips` array. The modes are mutually exclusive; no recording is
discarded silently. Use this version-1 manifest field as a starting point:

```json
"audio_clips": [
  {"id":"speech","file":"sound/speech.wav","start":2,"end":14,
   "timeline_start":1,"gain":0.5,"fade_in":2,"fade_out":3},
  {"id":"effect","file":"sound/effect.wav","start":1,"end":14,
   "timeline_start":7,"gain":0.5,"fade_in":2,"fade_out":2}
]
```

- `start` / `end`: half-open source trim **in frames at the project FPS**;
  `timeline_start`: first project frame of the clip. The timeline end is
  `timeline_start + end - start`. Source and timeline boundaries use the
  nearest 48 kHz sample, no speed stretching. At fractional sample/frame
  ratios the independently rounded spans may differ by one sample; that
  one sample is trimmed or zero-padded at the clip tail.
- Source files must be 48 kHz 16-bit uncompressed PCM WAV (one or two channels;
  each file ≤64 MiB). Convert other authorized recordings to that format
  before importing. Mono duplicates to left/right; stereo remains stereo.
  Paths are normalized local names within the project root; symlink aliases,
  disguised playlists, missing/truncated/unsupported inputs are rejected.
- `gain` defaults to 1, may range from 0 to 1, and is a linear amplitude
  multiplier (0 explicitly mutes that clip). Active clips' gains may sum to
  at most 1, even during fades; lower each overlapping clip's gain to leave
  headroom. No automatic normalization, gain pumping or limiter.
- `fade_in` and `fade_out` are optional integer durations in project frames
  (zero by default), each at most two seconds and together no longer than
  the clip. They linearly ramp sample amplitude from exact zero to full gain
  or the reverse, with no added time. A clip may fade across a visual dissolve.
- Use 1–8 clips, at most 128 MiB unique source files and 600 aggregate source
  seconds within the existing 300-second total project duration. All clips
  must fit the project after shot trims/dissolves; edits that shorten the
  timeline past a clip are rejected until its explicit placement is updated.
  Clip timing stays timeline-relative during visual edits.
- The renderer streams clip blocks into one temporary stereo PCM WAV,
  cleans it after rendering, then uses the existing strict AAC verification.
  Gaps are actual silence. Checkpoints and portable bundles include every
  referenced clip source and preserve their placement/fades.

Edit a new copy of the manifest to add or adjust clips, and validate/export
using the existing CLI:

```sh
python examples/project_audio_mix_demo.py renders/clip-mix
python -m anime_engine.timeline validate renders/clip-mix/project.json
python -m anime_engine render-project renders/clip-mix/project.json --out renders/clip-mix/proof.mp4
python -m anime_engine verify-project renders/clip-mix/project.json renders/clip-mix/proof.mp4
```

The example uses original neutral diagnostic noise, not music. Validation
and export reports give normalized source/timeline sample ranges and fade
lengths, as well as the aggregate video/audio decode checks. Programmatically
`Project.audio` is `None` (silent), a path (master), or a tuple of immutable
`AudioClip` objects (mix). `Project.audio_clips` is empty in legacy projects.
Mixing does not infer syllable timestamps, lip-sync or automatic audio
ducking, convert source files, or manage recording rights.

## Render a review range (optional reduced-resolution MP4)

For an artist checking the motion, lip timing or an edit without rendering
the entire project, choose an exact half-open **project frame** range.
This does not edit the manifest or the source scenes.

```sh
python -m anime_engine.preview render project.json --start 10 --end 31 --divisor 2 --out review.mp4 --cache-mib 32
python -m anime_engine.preview verify project.json --start 10 --end 31 --divisor 2 --out review.mp4
```

- `start` is included, `end` excluded; both refer to the final project
  timeline (after overlaps), not source-scene frame numbers. The example
  displays 21 frames from original project frames 10–30. A review may
  contain at most 300 frames and 15 seconds, whichever is tighter.
- `divisor` defaults to 2: half-width and half-height. Use 4 for a smaller
  proxy or 1 for original size. Reduced dimensions round down to an even
  integer independently for H.264; use source dimensions divisible by the
  divisor and by 2 if an exactly preserved aspect ratio is required.
  No cropping or frame-rate change. Compose each original scene at its
  original resolution/time first, then use Lanczos downsampling. Camera,
  rig, original dissolve weights, all compositing and hard cuts stay intact
  even if a range starts halfway through a dissolve. This is not a lower-
  quality scene rasterizer or a guarantee of faster rendering.
- Preview frame zero corresponds to the chosen project start. Reports give
  each contributing shot's original source/project and new review ranges,
  hard cuts in review frames, and visible/original dissolve ranges.
  The original overlap weights are not reset to the new preview start.
- Audio is sliced at the original project sample clock. The master mode
  resamples from timeline zero before slicing, preserving silence padding;
  the clip mode mixes only the selected sample interval with original
  source offsets, gains, and fade envelopes. Neither fades nor audio
  clips restart at the review's left edge. A gap in a project with audio
  is a silent AAC track; an originally silent project remains video-only.
- At a frame rate that does not divide 48 kHz, the independently rounded
  absolute source sample window can differ by at most one sample from
  the relative review duration's nearest sample count. The final tail is
  trimmed or zero-padded by that one sample; no stretching. The verifier
  checks the exact relative video PTS and complete decoded frame count,
  AAC zero start, expected audio samples and continuous decoded timestamps.
- Render creates a new local MP4 atomically after verification; existing
  files are not overwritten. Verify is structural conformance, not a
  cryptographic assertion that someone else's same-length MP4 depicts the
  chosen shot. Regenerate or directly compare frames to verify content.

The reproducible native-HD benchmark generates a 36-frame project with a
dissolve and hard cut:

```sh
python examples/project_hd_benchmark.py renders/hd-review
python -m anime_engine.preview render renders/hd-review/project.json --start 10 --end 31 --divisor 2 --out renders/hd-review/review.mp4 --cache-mib 32
```

The result is 540×960 at 12 FPS, 1.75 seconds: original project dissolve
[12,16) is review [2,6), hard cut at original 28 is review frame 18,
and the original audio window is [40,000,124,000) samples. Source artwork
and both clip recordings in the benchmark are neutral original calibration
assets, not third-party media.

## Lossless RGBA sequence interchange (video-only)

Export an exact half-open frame range as individual 8-bit RGBA PNG files
and a `sequence.json` timeline map for a compositor or external editor.
Use a fresh output directory (Linux atomic no-replace directory publication):

```sh
python -m anime_engine.png_sequence export scene.json --scope scene --start 4 --end 10 --out character-png
python -m anime_engine.png_sequence verify scene.json --scope scene --start 4 --end 10 --out character-png
python -m anime_engine.png_sequence export project.json --scope project --start 8 --end 14 --out shots-png --cache-mib 16
python -m anime_engine.png_sequence verify project.json --scope project --start 8 --end 14 --out shots-png
```

`scene` scope uses original source scene frame indices; `project` scope
uses final project frame indices, including the original trims, hard cuts,
and both contributors' unchanged dissolve weights. Each file retains
the source resolution and complete layer order, rig/camera transforms,
and actual authored RGBA channels. PNG is lossless and alpha is straight
(unassociated). There is no alpha estimation, segmentation, chroma key,
color re-render or synthetic background removal.

By default authored background color and raster layers are preserved.
For a **scene** with a separate canvas fill and otherwise transparent
layers, explicitly add `--transparent-canvas` to export/verify to omit only
the canvas fill via the engine's existing transparent-scene renderer.
Any opaque raster layer remains opaque. A project export preserves the
authored scene backgrounds; use scenes with transparent canvas color
(e.g. `"#00000000"`) and appropriately transparent artwork. A fully opaque
frame is still an RGBA PNG with alpha 255 everywhere; the report tells
you how many frames actually contain nonopaque pixels.

Project dissolve PNGs reproduce the selected renderer mode exactly.
With no mode field the legacy straight-channel interpolation is unchanged;
for transparent-edge color-correct interpolation select
`dissolve_alpha: "premultiplied"` on the incoming shot as documented above.
Both modes preserve intentional overlap of visible character images, and
both export straight RGBA. For different transition choreography or color
management, compose separate scene sequences in your external editor.

The manifest includes ordered `frame_000000.png`, `frame_000001.png`, ...
names, exact FPS, canvas size, half-open source range, relative frame time
as an integer numerator/denominator, absolute timeline frame, source
scene/shot mappings and exact rational weights. Per-frame raw RGBA SHA-256,
PNG file SHA-256, byte length and alpha min/max are recorded. Every saved
file is reopened and checked against the rendered RGBA before publication.
The independent verify command regenerates the requested source frames and
detects missing, changed, extra, mislabeled or symlinked files; it does not
trust filenames in a supplied sequence manifest. Use the exact same scope,
range and canvas flag for verification.

This is a **video-only** interchange. PNG files do not carry timeline audio;
`source_audio_present` indicates a source had audio and
`audio_exported: false` is explicit. For timed audiovisual review, use the
existing `anime_engine.preview` MP4 range export. No automatic WAV sidecar
or audio mixing operation is performed by this command.

Bounds: at most 300 frames, 256 million cumulative rendered pixels,
256 MiB total staged PNG/index bytes and a 1 MiB sequence index. Frames
are rendered/encoded/reopened sequentially, not held as a full sequence
in memory. Existing source-scene/cumulative project pixels and optional
patch-cache bounds still apply. Noncanonical paths/symlink aliases to the
source or target directory are rejected; source assets retain the engine's
local-contained path validation. Output is staged in a private sibling
directory and published by exclusive atomic rename only after complete
verification; existing output is never overwritten. Source modification
guards detect ordinary concurrent changes, not malicious edits with
forged filesystem metadata.

### Selected scene layer passes for compositing

Use repeatable `--layer ID` arguments to export only the selected drawable
layers, while retaining full source resolution, original camera, transform
parents, rig/mesh deformation, held cels, opacity, z order and alpha mattes.
This is a flattened pass of selected layers, not one file per layer; export
different selections into their own new directories.

```sh
python -m anime_engine.png_sequence export scene.json --scope scene --start 12 --end 16 --layer body --layer eyes --layer mouth --transparent-canvas --out character-png
python -m anime_engine.png_sequence verify scene.json --scope scene --start 12 --end 16 --layer body --layer eyes --layer mouth --transparent-canvas --out character-png
```

For a background pass omit `--transparent-canvas` if the authored solid
canvas should remain; for a character or foreground pass include it to
omit that fill only. Opaque artwork stays opaque. Selection must contain
existing drawable layer IDs, not transform-only pivots, duplicates or hidden
matte-only layers. The command's layer argument order does not alter the
scene order; the index records the canonical visible z/list ordering.
Transform ancestors and matte dependencies remain evaluated even when
not selected as visible layers. Layer selection is explicit scene scope
only, not a mixed project-wide ID filter.

If the scene has a hidden `matte_only` source, export that actual source
raster on transparency with a separate explicit command:

```sh
python -m anime_engine.png_sequence export scene.json --scope scene --start 12 --end 16 --matte-layer silhouette --out matte-png
python -m anime_engine.png_sequence verify scene.json --scope scene --start 12 --end 16 --matte-layer silhouette --out matte-png
```

This pass requires exactly one existing hidden matte-only drawable layer.
It automatically uses a transparent canvas and includes the original
transformed source RGB/alpha and opacity; it is not a generated black/white
luma key. External compositors should use its actual alpha. No hidden
matte becomes visible in an ordinary scene render. A matte pass and a
visible-layer selection are mutually exclusive.

Each selected pass has a `layer_selection` manifest entry, with
`mode` (`visible_layers` or `hidden_matte`) and the selected `ids`.
The independent verifier requires a matching selection and checks every
decoded frame against the source's selected render. Ordinary full scene
and project exports omit this field and remain unchanged.

Blend modes operate against the visible backdrop of that particular pass;
an isolated nonnormal layer on transparency does not include its effect
on omitted layers. Restore the original ordering and blend functions in
your compositor, or export a flattened group including the intended
backdrop. Recomposition of several independent RGBA8 passes can differ
by ordinary 8-bit alpha rounding even with correct order; exact
per-pass source parity is verified, not a promise that arbitrary pass
grouping is associative or byte-identical to the complete scene.

Original native-HD transparent proof:

```sh
python examples/rgba_sequence_demo.py renders/rgba-proof
python -m anime_engine.png_sequence export renders/rgba-proof/wide/scene.json --scope scene --start 4 --end 10 --out renders/rgba-proof/scene-png
python -m anime_engine.png_sequence export renders/rgba-proof/project.json --scope project --start 8 --end 14 --out renders/rgba-proof/project-png
```

## Deliberate bounds and limitations

- One version-1 local manifest, at most 1 MiB, 1–100 shots. IDs are unique
  ASCII names matching `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}`. Strict fields and
  duplicate key rejection avoid ambiguous projects.
- All referenced scenes must share canvas resolution and integer FPS. Total
  timeline duration is capped at 300 seconds and 18,000 frames, with the core
  per-scene limits and a 256-million-pixel cumulative unique-source validation
  budget. Output codecs may require even dimensions.
- Scene paths use normalized `/`-separated relative paths; no remote URLs,
  absolute paths, traversal, or resolved symlink escape. Scene-owned asset paths
  remain under that scene's directory, with the existing asset limits.
- Reopen a project after changing source artwork. Scene and dependency identity
  and file modification stamps are recorded during validation and checked when
  loading shots. These are change guards, not cryptographic file snapshots;
  do not edit project assets concurrently with rendering. A loaded source uses
  its already decoded artwork. No hidden frame resampling, speed remapping,
  optical interpolation, arbitrary compositing, nesting or mixed FPS.
- A source scene with audio is rejected rather than silently dropping or
  misaligning its narration. Use a pre-recorded local project master or explicit clip mix as above,
  or the separate scene workflow for verified recorded speech.
- This demonstration verifies real scene artwork, source trims and shot-aware
  cuts. It is an original neutral engineering storyboard, not a claim of
  studio-level anime quality, a desktop editing GUI or model training.

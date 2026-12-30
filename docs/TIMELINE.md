# Local multi-shot projects

A project connects independently editable scenes into an original shot order.
This implementation supports **hard cuts, bounded two-shot dissolves and an
optional single master recording**. It is not a full NLE, automatic layout tool or voice mixer. Draw and animate each shot normally with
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
clocks advance every frame. The engine blends rendered RGBA values with
straight linear weights in the stored color space. It is not optical flow,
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
PCM WAV (8–96 kHz, 1–4 bytes per sample, at most 64 MiB). Absent audio means a
silent project. Empty/null audio, missing/escaping paths, disguised playlists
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
up to 1023 trailing pad samples). No per-shot audio mixing or crossfading.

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
  misaligning its narration. Use a pre-recorded local project master as above,
  or the separate scene workflow for verified recorded speech.
- This demonstration verifies real scene artwork, source trims and shot-aware
  cuts. It is an original neutral engineering storyboard, not a claim of
  studio-level anime quality, a desktop editing GUI or model training.

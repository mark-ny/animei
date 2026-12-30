# Local multi-shot projects

A project connects independently editable scenes into an original shot order.
This first implementation is **hard-cut and silent**. It is not a full NLE,
automatic layout tool or voice mixer. Draw and animate each shot normally with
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
one source scene at a time and keeps only one active decoded scene; compatible
render caches are invalidated at switches. The `render-project` integration
can stream frames without first building a directory of temporary PNGs.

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
  optical interpolation, crossfade, nesting or mixed FPS.
- A source scene with audio is rejected rather than silently dropping or
  misaligning its narration. No source audio, project audio or music track
  support yet. Use the separate scene workflow for verified recorded speech.
- This demonstration verifies real scene artwork, source trims and shot-aware
  cuts. It is an original neutral engineering storyboard, not a claim of
  studio-level anime quality, a desktop editing GUI or model training.

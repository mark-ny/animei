# Local keyframe edit plans

Inspect and refine existing scene transform keys without writing over a
rig or its artwork. This is an explicit, agent-friendly offline editor,
not a desktop GUI or a new interpolation engine. The exported timeline
sheet shows before/after **evaluated curves**, not a freeform editor.

## Inspect, plan, then explicitly apply

An existing layer may have keys such as `x`, `y`, `scale`, `rotation`
and `opacity`. Inspect the actual declared keys (implicit base values
are listed separately; a non-grid time has a null frame index):

```sh
python -m anime_engine.keyframe_edit inspect scene.json --layer head --channel rotation
```

Write a local JSON request. Every operation refers to an existing
**explicit** integer-frame key in the unmodified source, not to the
output of an earlier operation.

```json
{
  "version": 1,
  "operations": [
    {"op": "move", "layer": "head", "channel": "rotation", "frame": 12, "to": 14},
    {"op": "copy", "layer": "head", "channel": "rotation", "frame": 20, "to": 24},
    {"op": "set", "layer": "head", "channel": "rotation", "frame": 32, "value": -5, "ease": "smooth"}
  ],
  "preview_frames": [12, 14, 24, 32]
}
```

Use actual frame indices from inspection; the example above assumes the
named source keys exist and destinations are free. Move and copy retain
the selected key's value and incoming easing. Set changes its value,
easing, or both. A source key can have one operation per plan. Moves
are evaluated simultaneously, so swapping two explicitly selected keys
works. A destination occupied by an unselected key is rejected. Moving
frame-zero keys is rejected to avoid accidentally promoting the implicit
base value into the beginning of a shot (set/copy remain available).
Unselected channels, off-grid keys, artwork, poses and scene duration
retain their stored values; multi-channel JSON rows may be split so
easing on unaffected channels is preserved.

```sh
python -m anime_engine.keyframe_edit plan scene.json request.json --out plan.json
python -m anime_engine.keyframe_edit apply scene.json plan.json --out revised-scene
```

Plan generation validates a real proposed Scene and records exact source
manifest/dependency hashes and selected channels' before/after keys.
A plan does not change the original. Apply independently resolves the
explicit request against a fresh source snapshot and requires the *whole*
plan to match; changed assets, changed scene or edited plan metadata
are refused. Regenerate a new plan after source changes. The plan hash
is an integrity fingerprint, not a signature or authorization by itself.

The new exclusive local folder contains the original scene filename
with edited keys, independent copies of the referenced source drawings
and sidecars, `keyframe-edit-plan.json`, `keyframe-timeline.png` and
`before-after/`. The latter is the existing native scene-revision viewer:
actual evaluated frame pairs, exact visible pixel differences, projected
pose differences and native detail crops. The curve sheet samples the
evaluated channel at bounded evenly distributed frame indices and
marks every explicit key; values between plotted samples can differ.

## Demonstration from the original lockbox insert

The previous original native lockbox demo maintains a precise hand/knob
constraint through the first and second cuts. Here an animator wants
the indicator, seam and glow to rise *after* the knob settles, without
changing any grip, sleeve, dial rotation, camera or cut. The example
makes a set-value request for selected existing opacity keys, delays
the payoff by six frames then catches up smoothly to the original
opacity before the outgoing cut. The edited insert is independent;
it is not automatically substituted into the original three-shot
project.

```sh
python -m examples.keyframe_lockbox_demo /path/to/lockbox/insert-scene.json renders/lighting-edit
python -m anime_engine render-project renders/lighting-edit/revision/preview-project.json --out renders/lighting-edit/preview.mp4
python -m anime_engine verify-project renders/lighting-edit/revision/preview-project.json renders/lighting-edit/preview.mp4
```

The independent preview project trims the edited insert to the same
40-frame interval used by the original. Use the paired visual review
and actual exported preview to decide whether the new timing improves
the shot. For integration into an existing project, use the normal
timeline edit workflow and re-run contact, continuity, mesh and final
decode checks.

## Limits and safety

- Only numeric **explicit transform keys** on an existing ordinary
  layer, not cels, audio, camera keys, mesh vertices or implicit bases.
  Weighted meshes and IK-controlled rotation are rejected; edit the
  relevant controls/targets. The tool cannot infer or preserve an
  artist's baked contact, grip, in-between speed or other semantic
  constraints when those controls themselves are changed.
- Inputs are local JSON and explicitly referenced local assets; no
  network or arbitrary code. Source snapshots, hash/recheck, strict
  normalized paths and exclusive output reuse the existing revision
  and bundle safety mechanisms. Concurrent source edits are refused;
  no filesystem permission/locking claims beyond those checks.
- At most 1,000 operations, eight selected tracks, 4,000 explicit
  selected keys, and 1–8 distinct native preview frames within the
  existing 64-million combined pixel review budget. Existing Scene
  and source dependency caps remain. A large plan may hit the
  existing 2 MiB checkpoint JSON limit; split the edit.
- This does not automatically retime other layers, regenerate
  constraints, check anatomy, infer optimal easing or make finished
  creative choices. Use actual rendered frame and motion review.

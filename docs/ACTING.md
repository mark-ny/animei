# Acting recipes

Animation is performance, not just moving an image. Animei acting recipes turn
reusable local poses into timed phrases, without requiring a new renderer,
external model, or a different scene format. They work with the v1 scene rig
and ordinary transform tracks, preserving untouched artwork, camera, mesh
morphs, mouth cues, audio, and timing.

## Run the example

From the repository root (Pillow and FFmpeg installed, no network needed):

```sh
python examples/acting_demo.py renders/acting
python -m anime_engine.acting renders/acting/base.json renders/acting/acting.json --out renders/acting/scene.json
python -m anime_engine validate renders/acting/scene.json
python -m anime_engine render renders/acting/scene.json --out renders/acting/proof.mp4
```

The example is an original neutral illustration of an articulated robot. It is
a controlled software test, not a brand mascot or a finished character film.
Its 5-second action has anticipation, an overshoot into a presentation gesture,
settle, a held pose, return, and small head/antenna follow-through. Feet remain
stationary. The visual proof is deliberately simple enough to judge the mechanics.

## Design a recipe

```json
{
  "version": 1,
  "poses": {
    "idle": {"arm": {"rotation": 12}, "head": {"rotation": 0}},
    "anticipate": {"arm": {"rotation": 25}},
    "point": {"arm": {"rotation": -65}, "head": {"rotation": 4}},
    "settled": {"arm": {"rotation": -61}}
  },
  "beats": [
    {"at": 0, "pose": "idle"},
    {"at": 0.6, "pose": "anticipate", "blend": 0.25},
    {"at": 1.2, "pose": "point", "blend": 0.4, "ease": "ease-out"},
    {"at": 1.5, "pose": "settled", "blend": 0.3},
    {"at": 3.5, "pose": "idle", "blend": 0.6}
  ],
  "secondary": [
    {"layer": "head", "channel": "rotation", "amplitude": 0.8,
     "period": 2.0, "phase": 0, "start": 0, "end": 4.0, "fade": 0.4}
  ]
}
```

- Poses contain **absolute local transform values** for existing layer IDs:
  x, y, scale, rotation and opacity. Omitted properties retain their most
  recent authored pose value; omitted layers are not changed.
- A beat reaches its pose at `at` seconds; `blend` is the lead-in duration.
  The previous pose is held until the blend starts. Omit blend for a hard
  pose change; set a positive blend for an interpolated action. Use ordinary
  v1 easing names. Beats must be strictly increasing and blends must not
  overlap on the same channel.
- A secondary channel adds a sine displacement over its authored base curve.
  `amplitude` is in the channel's native units (pixels, degrees, scale, or
  opacity); `period` is seconds, `phase` is degrees. Optional `start` and
  `end` bound the effect, and positive `fade` smoothly brings it in and out.
  Secondary effects on the same channel sum. Out-of-range output is an error,
  not a silent clamp. Period must span at least two frames.
- Pose application refuses to overwrite an existing authored keyframe channel;
  secondary motion explicitly layers over it instead. For IK-controlled arms
  or legs, animate the target, not a rotation the solver would overwrite.
  For skinned mesh layers, animate the bones.
- Only secondary channels become per-frame keys; primary acting poses remain
  sparse editable points. The existing 10,000-keyframe limit applies per layer.
  Split long shots that exceed it.

Python users can call `anime_engine.acting.compile_acting(scene_dict, recipe_dict)`
for a fresh scene dict, or `compile_file(scene_path, recipe_path, output_path)`
to validate against the actual assets and atomically write a separate scene JSON
next to the source. Both work offline. The original scene is unchanged; a
compiled output can be rebuilt from the base and recipe.

## Production workflow

1. Establish the neutral pose and stable silhouette. Use the supplied canonical
   artwork without changing it.
2. Define the five or six poses needed to tell the story. Add purposeful
   anticipation and follow-through, not blanket oscillation across every limb.
3. Re-time beats to the recording and move IK targets where hands or feet must
   contact a fixed object.
4. Preview the held pose, extreme poses and transitions. Render and inspect the
   full clip, checking contact, overlap, eyes, clean mouth cues and framing.
5. Use the separate authoring recipe for revisions. Keep custom art and audio
   private.

Current limits: this is a timing/pose compiler, not a learned motion model,
automatic walk generator, independent nonuniform scaling, IK foot-lock solver,
or automated character-animation quality judge. An original character still
needs separately designed artwork, expressive face/pose cels and thoughtful
staging. Layer constraints and deformation remain the existing v1 engine's
responsibility.

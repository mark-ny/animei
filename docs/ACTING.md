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
- Primary acting poses remain sparse editable points; secondary and contact
  channels are sampled to frame keys. The existing 10,000-keyframe limit applies per layer.
  Split long shots that exceed it.

Python users can call `anime_engine.acting.compile_acting(scene_dict, recipe_dict)`
for a fresh scene dict, or `compile_file(scene_path, recipe_path, output_path)`
to validate against the actual assets and atomically write a separate scene JSON
next to the source. Both work offline. The original scene is unchanged; a
compiled output can be rebuilt from the base and recipe.

## Plant a foot or hold a hand in scene space

Moving a root under an ordinary IK target moves both the limb and the target.
Contact recipes bake the local target coordinates that keep the IK endpoint
at a fixed point in the scene, even while the parent translates, rotates or
scales. Contacts run after pose phrases and secondary motion. The runtime
renderer and scene format are unchanged.

Given two existing IK chains with targets `left_ankle` and `right_ankle`,
a recipe can add:

```json
{
  "version": 1,
  "contacts": [
    {"target": "left_ankle", "start": 0, "end": 2},
    {"target": "right_ankle", "start": 0.5, "end": 3.5,
     "point": [330, 775], "fade_in": 0.25, "fade_out": 0.25}
  ]
}
```

- Every contact names the unique target of a valid two-bone IK chain. The
  target may not also be an IK bone. Multiple chains may be pinned together,
  including nested chains; ancestors are solved before descendants.
- Times are inclusive and must fall on the frame grid (seconds = frame / fps).
  Omit `point` to capture the authored target's scene position at the start
  of the pin. Explicit points are scene pixel coordinates, **not** camera or
  parent coordinates.
- Optional frame-aligned fades smoothly blend the ordinary target to/from
  the pin. Fades must leave a nonzero fully pinned interval; omit them when
  the contact is already established or when a deliberate hard release is
  intended. Overlapping intervals on the same target are rejected.
- Contact compilation checks the actual IK endpoint's world position at each
  fully pinned sample. Unreachable pins fail with the target and frame rather
  than silently allowing the foot to slide. Move the root closer, revise the
  anchor, or change the underlying rig; no limb stretching is introduced.
- The compiler samples only the contact targets' x/y tracks onto frame keys.
  Outside the pins, those values match the preceding authored curve at every
  frame. Other channels, assets and camera keys stay unchanged. Between-frame
  interpolation is linear; rebake from the source scene and recipe when
  changing fps. The existing 10,000-key bound includes unrelated keys.
- A contact fixes the endpoint **position**, not the end-effector orientation.
  To plant an entire foot sole, also author its rotation and artwork pivot
  appropriately. The compile-time check does not promise collision-free gait,
  automatic weight transfer, or visual quality.

Run the original neutral robot calibration:

```sh
python examples/contact_demo.py renders/contact
python -m anime_engine.acting renders/contact/base.json renders/contact/acting.json --out renders/contact/scene.json
python -m anime_engine validate renders/contact/scene.json
python -m anime_engine rigcheck renders/contact/scene.json
python -m anime_engine render renders/contact/scene.json --out renders/contact/proof.mp4
```

The four-second scene shifts and crouches over two planted ankles. The floor
markers and boots stay still while the knees and body move. It demonstrates
contact constraints, not a finished film or a complete walk-cycle generator.

## Guide a pen nib or other grip landmark along a path

A wrist target can have a rigidly attached prop with a precisely measured local
landmark (for example, the pen nib). Specify its offset from the zero-pivot IK
target and let the wrist follow the geometry while the grip keeps its authored
rotation and scale.

```json
{
  "version": 1,
  "contacts": [
    {"target": "grip", "start": 0.5, "end": 1.0, "offset": [25, 48],
     "path": [
       {"t": 0.5, "point": [169, 329]},
       {"t": 0.75, "point": [216, 248], "ease": "smooth"},
       {"t": 1.0, "point": [263, 329], "ease": "smooth"}
     ]}
  ]
}
```

- `offset` is measured in **target-local pixels** from the wrist origin to
  the landmark; default `[0,0]` preserves endpoint pinning. It is transformed
  by the target's authored rotation/scale and the parent hierarchy, not by
  the forearm rotation. Parent the grip/prop art to the target with matching
  geometry. Use the existing IK solution and ensure the wrist remains in
  reach on free-motion frames too; otherwise a target-parented grip could
  detach from the solved arm.
- `path` contains 2–2048 scene-space points at strictly increasing absolute
  frame-grid times, starting exactly at the contact start and ending exactly
  at the contact end. Linear interpolation is the default; each segment may
  use the destination point's `smooth`, `ease-in` or `ease-out` easing.
  Hold/jump segments are rejected; even a valid path may need slower timing.
- `point` and `path` are mutually exclusive. Without either, the authored
  landmark's position is captured at contact start. Fades still blend from
  the preceding authored target trajectory to/from the contact path.
- At full contact weight, the compiler checks both the solved wrist and the
  projected landmark; a mathematically unreachable wrist fails even if its
  prop tip appears reachable. The compiled local x/y channels are the only
  tracks rewritten.
- Authored rotation remains independent. Attach the hand palm, pen and
  foreground fingers in that order for intentional occlusion; align the
  grip's pivots and nib landmark with the actual artwork. For a no-fade
  trace, match free-motion poses to the first and last path points to avoid
  jumps on acquisition/release.

Run a two-second original tabletop calibration. It reaches the page, traces
two strokes to make an A, and lifts between strokes and at the end:

```sh
python examples/pen_contact_demo.py renders/pen
python -m anime_engine.acting renders/pen/base.json renders/pen/acting.json --out renders/pen/scene.json
python -m anime_engine validate renders/pen/scene.json
python -m anime_engine rigcheck renders/pen/scene.json
python -m anime_engine render renders/pen/scene.json --out renders/pen/proof.mp4
```

The example has manually authored progressive ink cels; contacts do not
draw strokes or generate realistic hand poses automatically. Lift is staged
as a 2D repositioning with no ink; the engine does not solve pressure, grip
collision, finger articulation, or real depth. Treat the example as an
engineering proof, not production character art.

## Time a blink or wink with registered eye cels

Give each eye its own static open-eye layer with an aligned pivot under the
face/head rig. Draw a matching half-lid and closed-lid PNG on exactly the same
transparent canvas. A blink recipe schedules actual artwork rather than scaling
an eyeball or applying an opaque oval:

```json
{
  "version": 1,
  "blinks": [
    {"layer": "eye_l", "half": "sprites/eye_half.png",
     "closed": "sprites/eye_closed.png",
     "events": [{"frame": 11}, {"frame": 31, "close_frames": 1,
                              "hold_frames": 3, "open_frames": 2}]},
    {"layer": "eye_r", "half": "sprites/eye_half.png",
     "closed": "sprites/eye_closed.png", "events": [{"frame": 11}]}
  ]
}
```

- `frame` is the first half-lid frame (zero-based, at least 1).
  `close_frames` counts the half-lid frames on the way down (default 1),
  `hold_frames` counts the fully closed frames (default 1), and
  `open_frames` counts the half-lid frames on reopening (default 2).
  Each count must be 1–60. The eye reopens at frame + close + hold + open.
  Timing is authored rather than random; place blinks on thoughtful accent
  points in the performance. These are held drawing substitutions, not an
  interpolating eyelid mesh.
- Both eye groups can share a frame for a blink or use staggered, independent
  timings for a wink or asymmetric reaction. At least one open frame must
  separate events on a given eye, and the eye must finish open within the
  shot. Each group supports up to 249 events (997 held cels including open).
- Compilation transforms only the targeted layer's `asset` into ordinary
  `cels`. Parent, pivot, depth, motions, other artwork and mouth cues
  remain untouched. A pre-existing cel or mesh schedule on that eye is an
  error, not silently overwritten. The separate source scene stays editable.
- The file compiler checks that all actual registered cel images have the
  same size and are legitimate project-local files. The caller must align the
  painted eye position within those images. Re-author event frames when the
  shot frame rate changes.

Create and inspect an original four-second illustrated face calibration:

```sh
python examples/blink_demo.py renders/blink
python -m anime_engine.acting renders/blink/base.json renders/blink/acting.json --out renders/blink/scene.json
python -m anime_engine validate renders/blink/scene.json
python -m anime_engine render renders/blink/scene.json --out renders/blink/proof.mp4
```

The left/right eyes perform a simultaneous blink, a left-eye wink with a
three-frame closure, and a staggered two-eye blink during subtle head and
eyebrow motion. It is an original, silent engineering calibration, not a
finished studio animation or an automatic expression/lip-sync generator.

## Bake speech cues into editable mouth cels

A scene with a normal A–H and X `mouths` layer and a project-local Rhubarb
`cues` document can be converted into a **new ordinary held-cel scene**.
Keep the original scene and cue file as the source of truth. Work on the
baked scene when an artist wants to change a single closed-lip pose, hold
a drawing longer, or revise exact frame timing without rerunning recognition:

```sh
python -m anime_engine.lip_bake project/posed.json --layer mouth --out project/baked.json
python -m anime_engine validate project/baked.json
python -m anime_engine render project/baked.json --out project/proof.mp4
```

- Each frame chooses the actual cue interval with largest temporal overlap;
  gaps and outside-cue frames use X (rest). Decimal ties prefer an explicit
  cue over implicit rest, then earlier cue order. The existing `cue_offset`
  shifts all intervals in shot time (positive delays the cues). The output
  contains only held draw substitutions at frame start times, never a newly
  generated mouth image.
- Short A (closed-lip) intervals can lose to a longer adjacent sound on a
  low-frame-rate grid. For a lost A touching at least 25% of a frame, the
  compiler tries the best-overlap frame if this won't remove another A or
  erase the only representation of any other explicit cue. This bounded
  rescue does not promise every subframe cue can be shown. Pass
  `--no-closure-rescue` for pure maximum-overlap assignment.
- JSON diagnostics include source/in-shot/outside/clipped cue counts,
  represented and unrepresented counts, up to 100 missed-cue and rescue
  examples (zero-based cue index and frame), missed A-closure count, held-cel
  count and shape-frame totals. A missed cue means no frame was assigned to
  that particular interval, even if neighboring art looks identical. Inspect
  missed closures and adjust the authored cue or increase shot fps if needed;
  the report is a timing diagnostic, not speech-recognition confidence.
- All nine registered images and project-local assets are validated before
  output. Only the selected mouth layer's cue representation changes; its
  pivot, parent, depth, opacity, transform tracks, other layers and audio
  stay unchanged. The source is not overwritten. If the compressed track
  exceeds 1000 cels, split the shot instead of silently dropping drawing
  changes. Rebake after changing fps, cue offsets or source audio.

For the original diagnostic demonstration (requires FFmpeg with local
libflite support, no model download or network):

```sh
PYTHONPATH=. python examples/lip_bake_demo.py renders/lip-bake
python -m anime_engine.lip_bake renders/lip-bake/posed.json --layer mouth --out renders/lip-bake/baked.json
python -m anime_engine render renders/lip-bake/baked.json --out renders/lip-bake/proof.mp4
```

This uses locally synthesized original words with exact known sample lengths,
hand-authored approximate mouth-pose intervals and independent blink/head
motion. It is a four-second engineering calibration; it is **not** a Rhubarb
recognition test, a claim of phonetic accuracy, or production narration.

## Production workflow

1. Establish the neutral pose and stable silhouette. Use the supplied canonical
   artwork without changing it.
2. Define the five or six poses needed to tell the story. Add purposeful
   anticipation and follow-through, not blanket oscillation across every limb.
3. Re-time beats to the recording; use IK targets and contact intervals where
   hands or feet must contact a fixed object.
4. Preview the held pose, extreme poses and transitions. Render and inspect the
   full clip, checking contact, overlap, eyes, clean mouth cues and framing.
5. Use the separate authoring recipe for revisions. Keep custom art and audio
   private.

Current limits: this is a timing/pose compiler, not a learned motion model,
automatic walk generator, independent nonuniform scaling, foot-orientation
constraint, or automated character-animation quality judge. An original character still
needs separately designed artwork, expressive face/pose cels and thoughtful
staging. Layer constraints and deformation remain the existing v1 engine's
responsibility.

## Prop-relative finger contacts and joint limits

For a pinch or grip, two independently articulated fingers can hold different
points on a translating and rotating prop. Unlike a world-space `point` or
`path` pin, `follow` evaluates a point in the reference layer's local
coordinates at each frame. This eliminates hand-authored world paths for every
finger when the prop's motion changes. For example:

```json
{"target":"index_target","start":0.25,"end":1.75,
 "fade_in":0.25,"fade_out":0.25,
 "follow":{"layer":"prop","point":[0,-13]},
 "joint_limits":{"lower":[0,145]}}
```

- `point`, `path` and `follow` are mutually exclusive. The optional
  target-local `offset` still works with any of the three. The reference's
  local coordinates use the existing scene affine convention (including its
  pivot and all parent transforms). A reference must not be an IK bone or
  target, or descend from one; this rejects circular/order-dependent locks.
- Optional `joint_limits` has `upper` and/or `lower` inclusive angle pairs
  in degrees, interpreted as the existing analytic IK solver's local angles.
  A violated limit at any positively weighted contact frame fails compilation
  rather than clamping the finger and introducing a misleading grip. A
  positive bend has a positive lower-angle range; a negative bend has a
  negative one. Limits do not constrain unconstrained motion outside the
  active contact, and are not a general collision or anatomical solver.
- Design independent palm and prop tracks, two jointed fingers (two IK
  chains), correct sprite pivots, and rear/prop/front draw order. Author
  matching gripping positions and fades; a contact target beyond physical
  reach is still rejected. After editing a prop, rebake the recipe.
- This preserves editable standard scene tracks and requires no runtime
  extension, physics engine or external model.

Original two-second illustrated engineering calibration:

```sh
python examples/pinch_grip_demo.py renders/pinch-grip
python -m anime_engine.acting renders/pinch-grip/base.json renders/pinch-grip/acting.json --out renders/pinch-grip/scene.json
python -m anime_engine validate renders/pinch-grip/scene.json
python -m anime_engine render renders/pinch-grip/scene.json --out renders/pinch-grip/proof.mp4
```

Two fingers approach, hold a moving cartridge on opposite surfaces, and
release. The stylized fixture demonstrates actual contact and joint timing,
not finished artwork, photorealism, an automatic five-finger rig, or object
physics. For production, independently review silhouette, contours, surface
interpenetration, nail orientation and occlusion.

## Author an alternating stance/swing phrase

For repeated steps, use a bilateral `gait` recipe instead of hand-keying
every world-space target sample. The author supplies both starting ankle
points, then each swing's takeoff/touchdown frames, landing coordinates and
lift height. The compiler generates two ordinary full-shot contact paths
and checks actual limb reach using the existing IK bake:

```json
{
  "version": 1,
  "gait": {
    "feet": {
      "left": {"target":"pin_l","point":[130,775]},
      "right": {"target":"pin_r","point":[250,775]}
    },
    "steps": [
      {"foot":"right","start":0.25,"end":1,"point":[310,775],"lift":32},
      {"foot":"left","start":1.25,"end":2,"point":[190,775],"lift":26}
    ]
  }
}
```

- Each foot target must identify a separate valid two-bone IK chain. Points
  and lift are pixels in scene space. The listed initial points remain
  fixed until takeoff. After touchdown, that exact landing point remains
  fixed until the next swing (or the shot ends).
- Steps are in chronological order, on frame-aligned seconds, span at
  least two frame intervals and never overlap. This guarantees at least one
  foot is planted at every sampled instant. Leave a gap for double support;
  adjacent swings may share a touchdown/takeoff instant.
- Swing translation uses smoothstep; height uses a quartic arch with zero
  endpoint slope, zero lift at takeoff/touchdown, and the exact specified
  lift at midpoint. For unequal landing heights, the arch is measured
  from the interpolated endpoint height. This is not terrain detection.
- The normal contact solver then validates both stance and swing reach at
  every frame, preserving bone lengths and rejecting infeasible body
  movement. A gait cannot coexist with a separate contact interval on either
  of its own foot targets. Other independent contacts still work.
- The authored root/pelvis, torso, arms, head, camera, face and audio remain
  governed by ordinary tracks and poses. Plan weight transfer and
  counter-swing explicitly. The gait compiler bakes x/y only; keep boot
  artwork's rotation/pivot appropriate to the scene so the whole sole does
  not rotate on a planted ankle. There is no automatic balance, physics,
  foot-roll, self-collision, locomotion learning, or artist-grade anatomy.
- At most 128 swings and 2,048 sampled rows per foot (including the end
  instant) are allowed. Split long shots and recompile whenever timing,
  body movement, or frame rate changes. The input scenes remain unchanged.

Original 4.5-second front-facing lateral side-step diagnostic:

```sh
python examples/gait_phrase_demo.py renders/gait-phrase
python -m anime_engine.acting renders/gait-phrase/base.json renders/gait-phrase/acting.json --out renders/gait-phrase/scene.json
python -m anime_engine validate renders/gait-phrase/scene.json
python -m anime_engine rigcheck renders/gait-phrase/scene.json
python -m anime_engine render renders/gait-phrase/scene.json --out renders/gait-phrase/proof.mp4
```

The reusable original robot rig performs four alternating lateral steps,
with authored pelvis shifts, small rises, arm counter-swing and a quiet
settle. This is an engineering calibration, not a finished anime performance
or an automatic walking generator.

## Coordinate expressive face drawings with physical performance cues

A single frame-anchored cue can schedule an existing named pose together
with independent face drawing anticipations and follow-through. This
avoids re-keying brows and mouth when the associated gesture moves in
time. Keep the cel artwork separately editable. For example, a greeting
pose reaches its destination at frame 26, while its eyebrow lift starts
six frames earlier and the smile follows six frames later:

```json
{
  "version": 1,
  "poses": {"greet": {"head": {"rotation": -4}, "wave": {"rotation": 5}}},
  "performance": {
    "states": {
      "Brows neutral": {"alert": "brows-alert.png"},
      "Mouth rested": {"smile": "mouth-smile.png"}
    },
    "cues": [
      {"frame": 26, "pose": "greet", "blend_frames": 14,
       "cels": {
         "Brows neutral": {"state": "alert", "offset_frames": -6},
         "Mouth rested": {"state": "smile", "offset_frames": 6}
       }}
    ]
  }
}
```

- Register existing static, separately drawn expression layers with named
  local artwork files. Their original asset is visible by default. Register
  the original path as a named rest state if subsequent cues restore it.
  An expression holds until its next scheduled drawing. Repeated identical
  substitutions are compressed; no crossfade or generated face is implied.
- Cue frames are strictly increasing integers within the shot (zero-based).
  A named pose is optional, and `blend_frames` gives its lead-in duration.
  Each cue may independently set several cel states, each with an integer
  offset up to ±120 frames. Times are resolved as frame + offset. Out-of-shot
  cues, two events on the same layer/frame, and unknown state names fail.
  Retiming a cue relative to the shot automatically retimes all its attached
  expression events, preserving their offsets. This doesn't retime existing
  independent blink, contact or audio tracks.
- The compiler merges pose cues with ordinary `beats`, still applying all
  existing overlap and channel checks. It emits ordinary pose keys and held
  cels, and can coexist with separate blink layers, contact/gait and actual
  speech cues. It refuses conflicting cel schedules on the same layer, and
  refuses overwriting a speech-driven mouth, existing cel layer, or mesh.
- File compilation verifies every emitted expression drawing matches its
  original asset dimensions (including a replacement at frame 0). Artwork
  alignment, believable deformation, anatomy and emotional communication
  remain art direction tasks.
- Limits: 100 layers, 32 states per layer, 999 cue events, normal 2,000
  combined pose-beat and 1,000 cel-track limits. No remote services,
  speech recognition or synthesis are used.

Run the original 4.5-second silent notice/smile/wave/settle calibration:

```sh
PYTHONPATH=. python examples/performance_cue_demo.py renders/performance
python -m anime_engine.acting renders/performance/base.json renders/performance/performance.json --out renders/performance/scene.json
python -m anime_engine validate renders/performance/scene.json
python -m anime_engine render renders/performance/scene.json --out renders/performance/proof.mp4
```

Its eyebrow lift, head tilt, delayed smile, two hand waves, two independent
blink events and final relief are authored from original neutral artwork.
It is a stylized engineering illustration with only a few held drawings,
not automatic lip-sync, speech-driven expression, or finished animation.

## Recognize an authorized local recording with Rhubarb

The optional recognizer adapter is a local process boundary, **not a new
speech-recognition model**. Install the official trusted Rhubarb release
separately, and explicitly provide its executable path. Do not pass an
untrusted script or binary; providing a path authorizes its execution on
your computer. The adapter checks the executable exists and can be run,
but does not authenticate its identity or sandbox it.

```sh
python -m anime_engine lipsync project/voice.wav \
    --rhubarb /path/to/installed/rhubarb \
    --dialog project/dialog.txt --recognizer pocketSphinx \
    --timeout 300 --out project/cues.json
```

- Use an authorized local, nonempty direct WAV, MP3, FLAC, Ogg/Opus, M4A or
  AAC file (maximum 64 MiB); explicit demuxers reject playlists and URLs,
  and FFmpeg's input protocol allowlist disables network protocols. Other
  formats require a separate trusted local conversion.
- FFmpeg selects the first audio stream and converts it to mono, signed
  16-bit PCM at 16 kHz in a private temporary directory. The adapter checks
  the decoded sample count and actual sample bytes, requires more than
  zero and at most 300 seconds, and rejects excess rather than silently
  clipping the recording. FFmpeg normalization is bounded at 120 seconds.
- Optional dialogue is nonempty UTF-8 text (maximum 64 KiB, no binary
  control characters); it is copied into the private temporary directory.
  Both `pocketSphinx` and `phonetic` are allowed local recognizer choices.
  The recognizer has a bounded 1–300 second timeout. Subprocess output is
  discarded; failures identify the stage and exit/timeout without
  dumping recordings, private paths, or dialogue.
- The returned JSON must be a regular non-symlink file no larger than
  2 MiB, with unique JSON fields, finite numeric timestamps, nonempty
  A–H/X cue intervals, and continuous, ordered coverage from recording
  start to end. The recognizer's declared duration and final cue end
  must agree with actual PCM samples to 11 ms (allowing rounded
  centisecond timestamps). Gaps, overlaps and out-of-range timing fail
  rather than being manufactured into plausible cues.
- The published standard Rhubarb-compatible JSON retains the validated
  timestamps, records actual PCM duration/sample count and recognizer
  selection, omits private sound-file metadata, and is published atomically
  to a new path only. Existing files and symlinks are rejected; a
  concurrent writer cannot be overwritten. Temporary work is cleaned up
  when the command succeeds or fails.
- Use the resulting `cues.json` in a normal scene mouth rig, then
  `python -m anime_engine.lip_bake …` to obtain editable drawing keys.
  Validation proves file structure and audio timing, not phonetic
  accuracy; inspect the actual speech/cels and revise as needed.

The regression suite invokes the real Animei CLI with a clearly named
**fake test executable**, a generated non-speech PCM diagnostic pulse and
a fixed three-cue result. It checks the exact normalized 8,000 samples,
dialogue handling, duration coverage, rejection paths, timeout, publication
and downstream editable cel pixels. This simulates the local recognizer
interface only. No actual Rhubarb speech recognition was verified for
the fixture, no downloaded model or remote service was used, and the
diagnostic must not be presented as recognized speech.

## Review and correct recognized mouth drawings

The ordinary mouth bake reports a `baseline_sha256` identifying its full
quantized frame-shape sequence. Save that baseline report, then author a
separate review JSON when an artist needs to change a particular lip shape
without modifying the raw recognizer result or losing edits on re-bake:

```sh
python -m anime_engine.lip_bake project/recognized-scene.json \
    --layer mouth --out project/baseline-scene.json > project/baseline-report.json
```

An artist review file has the following structure (replace the illustrative
hash with the exact `baseline_sha256` from the report):

```json
{
  "version": 1, "fps": 24, "frames": 96,
  "baseline_sha256": "<copy from baseline report>",
  "silence": [{"start": 0.68, "end": 0.86}],
  "corrections": [{"start_frame": 17, "end_frame": 20, "shape": "X"}]
}
```

```sh
python -m anime_engine.lip_bake project/recognized-scene.json \
    --layer mouth --review project/artist-review.json \
    --out project/corrected-scene.json > project/corrected-report.json
```

- The review must match the scene frame grid and exact baseline shape hash;
  a stale review after retiming or re-recognition that changes the
  quantized grid is rejected. Re-inspect
  the new baseline instead of silently misapplying old patches.
- Corrections are explicit, sorted, nonoverlapping **half-open frame
  intervals** with an A–H or X drawing. Every selected frame receives the
  authored drawing; all other frames preserve their baseline shape. Changes
  are baked to ordinary held cels and the source cue JSON remains unchanged.
  The pupil/eye, head, body, audio and other scene tracks also remain intact.
- Optional `silence` intervals are **artist-declared shot seconds**, not a
  detector. The report counts only frames whose whole exposure falls in
  these intervals, not edge frames that may contain speech. This gives
  useful before/after non-rest counts and up to 100 example frame indices;
  the adapter does not infer that every quiet mouth must be closed.
- The report's ordinary recognition/quantization metrics describe the
  baseline. Its separate `artist_review` records requested/change counts,
  baseline/final hashes and final frame-shape distribution, and silence
  comparisons. No correction is attributed to the recognizer. The review
  inputs are capped at 1,000 correction spans and 1,000 silence ranges;
  the existing 1,000 final cel limit still applies.
- This provides deterministic manual corrections, not phonetic confidence,
  automated emotion inference or a substitute for art direction. Listen
  to the actual authorized recording, inspect all drawings against it and
  retain the original cues as a distinct source.

Run the original local synthesized-speech demonstration with an **explicitly
supplied trusted** Rhubarb executable and FFmpeg's flite filter:

```sh
PYTHONPATH=. python examples/lip_review_demo.py renders/lip-review \
    --rhubarb /path/to/installed/rhubarb
python -m anime_engine render renders/lip-review/baseline-scene.json \
    --out renders/lip-review/baseline.mp4
python -m anime_engine render renders/lip-review/corrected-scene.json \
    --out renders/lip-review/corrected.mp4
```

The demonstration checks that all PCM sample values in the injected silent intervals
are exactly zero, runs actual local phonetic recognition, and
applies an explicit rest drawing to fully silent frames as an authored
choice. No approximate handwritten speech shapes from the original
diagnostic enter the recognized rig. It is a synthetic voice and neutral
character calibration, not evidence of professional human-voice accuracy.
The optional real-recognizer test can be run with the trusted executable
path explicitly set as `ANIMEI_RHUBARB_TEST_BINARY`; otherwise it is skipped.

## Anchor performance cues to dialogue sample boundaries

Dialogue acting should follow phrasing, not an unrelated animation loop.
An artist can register named phrase windows in the original PCM WAV's
sample coordinates and anchor existing performance cues to a phrase start,
midpoint or end. Eye anticipation, pose arrival and release then move
together when an annotated phrase window changes. This is independently
authored timing, **not automatic word alignment or emotion detection**.

Within the existing `performance` object, add a `dialogue` grid and
use `anchor` in place of a cue's absolute `frame`:

```json
{
  "dialogue": {
    "sample_rate": 48000, "samples": 294000,
    "audio_sha256": "<SHA256 of the exact registered PCM WAV>",
    "phrases": [
      {"id":"notice","start_sample":26400,"end_sample":93120}
    ]
  },
  "states": {
    "eye_l":{"left":"sprites/eye-left.png","center":"sprites/eye-center.png"}
  },
  "cues": [
    {"anchor":{"phrase":"notice","edge":"start","offset_frames":-5},
     "cels":{"eye_l":{"state":"left"}}},
    {"anchor":{"phrase":"notice","edge":"start","offset_frames":4},
     "pose":"notice","blend_frames":9},
    {"anchor":{"phrase":"notice","edge":"end","offset_frames":6},
     "cels":{"eye_l":{"state":"center"}}}
  ]
}
```

- The grid is the entire source WAV sample count and rate, including
  pauses; each phrase is an ordered, nonempty, nonoverlapping half-open
  sample interval with a unique name. Sample coordinates are measured
  from shot time zero; the recording must fit within the shot.
- The file compiler validates actual PCM WAV rate, sample count, sample
  bytes and SHA256 against the scene's registered local audio. A replaced,
  reordered or edited recording (even if its length is unchanged) fails
  until the artist updates the annotation and explicitly binds it to
  the new recording. The pure dictionary-only compiler validates the
  grid/anchors but has no filesystem evidence of the WAV.
- Start, mid and end resolve using exact rational arithmetic to nearest
  frame, with half-frame ties rounded later. Optional signed frame
  offsets (±120) provide early gaze, delayed buttoned expression, pose
  hold and release. Use the same normal pose blend and independent cel
  offsets as other performance cues. Absolute frame cues may coexist
  in one strictly increasing schedule; resolved collisions, invalid
  anchors and out-of-shot timings fail rather than quietly changing the
  performance.
- Editing an artist's phrase window retimes its attached performance
  cues, but never changes the source audio, mouth cue timings, unrelated
  tracks or existing authored pose/track protections. If the recording
  itself changes, rerun actual recognition separately and review the
  resulting lip cues. Lip timing and dialogue acting remain independent.
- Limits: up to 500 phrases and the existing 999 performance cue, 100
  layer, 1,000 cel track, and 300-second scene limits. If a phrase end
  rounds to the final shot instant, offset its cue earlier so it appears
  in a rendered frame. This is not a multi-speaker audio mixer or
  automatic gesture generator.

Local original synthetic dialogue demonstration (trusted Rhubarb binary
must be supplied explicitly, FFmpeg flite required):

```sh
PYTHONPATH=. python examples/dialogue_acting_demo.py renders/dialogue \
    --rhubarb /path/to/installed/rhubarb
python -m anime_engine render renders/dialogue/dialogue-scene.json \
    --out renders/dialogue/dialogue.mp4
```

The original short utterances “Wait. Look at the light.”, “It moves with
us.” and “Now, try again.” have separately synthesized/placed phrase
windows and pauses. Actual local Rhubarb supplies mouth cues; artist
anchors direct pupil gaze ahead of a head turn, eyebrows and whole-bust
lean, pause blinks, a reflective look and a quiet return. The artwork
is an original stylized bust calibration; it has limited flat cel
poses, no human voice-over, and no claims of phonetic accuracy or
professional actor-quality performance.

## Artist-drawn motion arcs and articulated in-betweens

An artist can specify an entire control channel as cubic Hermite spans, with
a value and shared tangent at each chosen frame. Unlike a chain of independent
ease-in/ease-out moves, an intermediate nonzero tangent preserves direction
and velocity across adjoining spans. The compiler checks continuous extrema
and speeds before sampling ordinary editable frame keys.

```json
{
  "version": 1,
  "inbetweens": [
    {"layer":"right-upper","channel":"rotation",
     "limits":[-70,15],"max_speed":150,
     "knots":[
       {"frame":0,"value":0},
       {"frame":10,"value":8},
       {"frame":20,"value":-20,"velocity":-100},
       {"frame":30,"value":-58},
       {"frame":120,"value":-58}
     ]}
  ]
}
```

- Knots are strictly increasing integer frame numbers and must cover frame
  zero through the shot end instant (one beyond the last rendered frame).
  Values use the normal transform channel unit; `velocity` is in that
  unit **per second**, zero when omitted. The first and last velocities
  must be zero so the artist's boundary poses can be held.
- Each intermediate knot has a single shared velocity for incoming and
  outgoing cubic spans; this makes the design C1-continuous. Angle values
  are explicit unwrapped degrees: the compiler never guesses a shorter
  rotation or flips a joint.
- The declared inclusive `limits` and positive absolute `max_speed`
  are checked at analytic extrema of each continuous polynomial, not
  only at rendered frames. A between-frame overshoot or excessive speed
  fails with the interval number; revise the tangents, timing or artist
  limits rather than silently clipping the trajectory.
- After validation, curves are sampled at every frame boundary into normal
  linear-interpolated scene keys. This preserves the existing renderer
  format; the baked runtime is piecewise linear between frames, not a new
  subframe Hermite evaluator. Recompile when changing frame rate.
- Multiple nonconflicting channels can be authored on the same layer.
  Refuses overwriting any existing sparse key or pose/secondary channel,
  IK-controlled rotation, or x/y target track that a contact/gait would
  later replace. Other artwork, eye/lip drawing switches, sound, and
  channels remain editable and unchanged. These are local channel limits,
  not a skeletal anatomical or collision solver. FK contacts still require
  deliberate geometric authoring and review.
- Limits: up to 128 curves, up to 1,000 knots per curve, and maximum 10,000
  total keys per layer including the unchanged existing channels. Split
  long shots, and independently check silhouette and limb contacts.

The paired original explorer rig can demonstrate these controls without
changing the underlying layered artwork:

```sh
PYTHONPATH=. python examples/explorer_acting_demo.py project/explorer-scene.json renders/explorer \
  --eyes '{"neutral":"eyes-neutral.png","right":"eyes-look-right.png","left":"eyes-look-left.png","half":"eyes-half.png","closed":"eyes-closed.png"}' \
  --hand '{"relaxed":"hand-relaxed.png","half":"hand-half.png","open":"hand-open.png"}'
python -m anime_engine render renders/explorer/explorer-acting-scene.json \
  --out renders/explorer/explorer-wave.mp4
```

The five-second original demonstration uses registered layered explorer
art, shoulder anticipation, a raised bent elbow, a repeated wrist wave,
separate relaxed/half/open hand cels, independent gaze/blink art, and a
chest-contact settle. The final wrist pose is geometrically authored at
a chest-relative point on the torso and held, rather than pretending
free-form FK channels are an IK contact solver. The example copies
referenced art into a separate shot folder and reports actual transformed
wrist drift. This is a controlled original illustration; it does not
implement 3D anatomy, cloth/finger deformation, collision detection or
automatic acting.

### Retiming articulated arcs with dialogue phrase anchors

In-between knots can also use the same `performance.dialogue` grid and
sample-bound recording metadata as eye/brow performance cues. Replace a
knot's absolute `frame` with an `anchor` to move a physical arc milestone
along with the named spoken phrase:

```json
{"layer":"right-upper","channel":"rotation",
 "limits":[-60,12],"max_speed":180,
 "knots":[
   {"frame":0,"value":0},
   {"anchor":{"phrase":"offer","edge":"start","offset_frames":-7},"value":6},
   {"anchor":{"phrase":"offer","edge":"start"},"value":-12,"velocity":-75},
   {"anchor":{"phrase":"offer","edge":"mid"},"value":-46},
   {"frame":122,"value":-46}
 ]}
```

Here the authored anticipation begins before the spoken phrase and the arm
reaches its gestural accent around the midpoint. Updating the artist's
sample window resolves these milestones and associated eye-expression
anchors together; the raw recognized mouth cues and audio are unchanged.

- Every anchor needs the same verified `performance.dialogue` metadata;
  file compilation still checks WAV sample count, rate and SHA256.
  Absolute and anchored knots can coexist, but may not specify both in a
  single knot. The first/last full-shot knots can remain absolute frames.
- Phrase edges use the existing exact nearest-frame rule and signed frame
  offsets. Resolved knots must remain in strictly increasing order; a
  collapsed, reversed or out-of-shot knot fails rather than being sorted
  or silently retimed.
- Manual values and tangent velocities stay in their original native units
  per second, even if phrase timing changes. Continuous value and speed
  limits are re-evaluated over every newly timed cubic. A shorter phrase
  may legitimately violate the limits; revise the arc or timing.
- This is an extension of authored motion controls, not automatic gesture
  prediction or automatic dialogue alignment. The layer channel conflicts
  and 10,000-key budget remain enforced. A deformable sleeve can be driven
  by the same joint controls, but skin deformation must be checked separately.

The original explorer dialogue example pairs the continuous skinned sleeve
rig with two local synthesized utterances and artist-directed gaze, hand
opening, a gestural accent and chest-contact settle:

```sh
PYTHONPATH=. python examples/explorer_dialogue_demo.py project/explorer-scene.json renders/explorer-dialogue \
  --rhubarb /path/to/installed/rhubarb
python -m anime_engine rigcheck renders/explorer-dialogue/dialogue-scene.json
python -m anime_engine render renders/explorer-dialogue/dialogue-scene.json \
  --out renders/explorer-dialogue/dialogue.mp4
```

The example uses an explicitly supplied trusted Rhubarb executable and
FFmpeg flite; it produces an original synthetic-voice calibration, not
human actor-quality narration or verified phonetic accuracy. Check the
gesture silhouette, sleeve mesh, jaw/eye drawings and contact point
throughout the decoded shot.

## Compose a motivated camera move around a scene-space point

An artist can direct a cinematic push/pan using a series of explicit
focus points and desired on-screen placements. The compiler solves the
ordinary v1 camera's x/y translation at each frame, keeping the chosen
composition exact as scale or roll changes. This avoids the familiar
drifting focus of separately interpolated position and zoom.

```json
{
  "version": 1,
  "camera_framing": {
    "keep_canvas_covered": true,
    "knots": [
      {"frame":0,"focus":[320,300],"screen":[310,353],"scale":1.22},
      {"frame":54,"focus":[500,380],"screen":[540,452],"scale":1.29},
      {"frame":120,"focus":[420,320],"screen":[440,391],"scale":1.30}
    ]
  }
}
```

- Focus and screen coordinates are respectively scene-space and
  viewport pixels, with origin at top-left. Each knot may also specify
  a roll `rotation` in degrees, and the arriving knot may select
  `ease` (default smooth; hold is rejected to avoid a discontinuous jump).
  All four values are interpolated together, then camera translation is
  solved for the focus at every sampled frame.
- The default `keep_canvas_covered` checks all four viewport corners
  against the inverse transformed source canvas, rejecting moves that
  expose source edges at any rendered frame. This is only a geometric
  coverage guarantee: transparent/moving artwork may still reveal the
  background. Explicitly set false if your stage deliberately includes
  oversized artwork or an intentional border. It is not a subframe check.
- Knots must start at zero and end at the shot end instant, increase
  strictly, and number at most 256. Scale is within [.25,4], roll within
  ±45°, and at most 9,999 frame intervals are supported. The existing
  camera renderer consumes normal sampled keys; no new runtime or
  external application is required.
- This authors a new camera trajectory only, refusing replacement of an
  existing authored camera. A manually authored focus path may target
  a visible prop or landmark; this does not track a moving subject
  automatically. All original body and lip cues, geometry and other
  layer transforms remain independent. For subtle depth, separately
  author shifts on independent far/mid layer controls; do not translate
  an interactive prop away from its hand contact.

The original explorer observatory example combines anticipation, a
deliberately registered fingertip contact with the brass compass,
reactive glow, a held touch, blink and release, and a gently motivated
medium-shot camera push:

```sh
PYTHONPATH=. python examples/explorer_discovery_demo.py project/explorer-scene.json renders/discovery
python -m anime_engine rigcheck renders/discovery/discovery-scene.json
python -m anime_engine render renders/discovery/discovery-scene.json \
  --out renders/discovery/discovery.mp4
```

The example requires the paired original observatory artwork/rig, copies
only its registered local assets, and creates a new shot composition
without changing the source. Its touch is an explicitly computed and
held FK fingertip pose; it is not collision detection, automatic
lighting, a physical lens model or automatic cinematography.

## Review match-on-action across independently staged hard cuts

A frame-exact project can use distinct camera setups and independently
registered artwork for a close insert. The artist can declare the same
meaningful geometric landmarks on both sides of a cut (such as the
fingertip, wrist and compass center), then verify their continuity in
shared reference coordinates before exporting. The checker is a separate
read-only command; it neither changes the timeline nor guesses a
registration from pixels.

```json
{
  "version": 1,
  "cuts": [
    {"outgoing":"setup","incoming":"insert","markers":[
      {"id":"fingertip",
       "out":{"layer":"right-hand","point":[438,493]},
       "in":{"layer":"hand-close-control","point":[361.5,462],
             "registration":{"scale":3.5,"translate":[-1420,-927.5]}},
       "position_tolerance":0.01,"velocity_tolerance":0.01}
    ]}
  ]
}
```

```sh
python -m anime_engine.continuity project/project.json \
    --review project/continuity-review.json > project/continuity-report.json
```

- A review names uniquely adjacent existing hard cuts, with up to 32
  named markers per cut (up to 99 cuts). Each point is a **layer-local**
  coordinate transformed by the actual scene world matrix, excluding
  the camera. Choose registered artist landmarks rather than assuming
  a whole layer's origin corresponds to the visible part.
- The outgoing reference is sampled at the **exclusive source trim end**,
  one frame after its last rendered image; the incoming marker is sampled
  at its first rendered frame. This checks the expected continuation,
  rather than requiring a moving actor to freeze across a cut.
- Optional registration describes the artist-defined mapping from shared
  reference coordinates into the current scene: positive scale,
  translation and optional rotation. The checker inverts that similarity
  so independently registered close-up drawings can be compared in
  reference pixels. Identity is the default; the transforms are explicit
  artist data, not inferred image matching.
- Position error is Euclidean reference pixels. Velocity error is
  reference pixels per frame, comparing one-frame forward displacements;
  if the outgoing exclusive trim is exactly at the source end, its
  reported velocity uses the backward displacement instead. Legitimate
  acceleration or purposeful temporal discontinuities may require
  different author tolerances or omitting that cut from the review.
- The report names the exact timeline/source cut frames, markers,
  positions, both errors and thresholds, and the number of reviewed
  versus total hard cuts. Exceeding a declared threshold produces a
  JSON failure report and exit code 2; bad specifications also exit 2.
  Dissolves are deliberately excluded (their overlapping sources require
  different interpretation).
- A validated match is **geometric** at the selected landmarks, not a
  whole-body similarity, pose/skin/lighting guarantee or quality score.
  Inspect actual decoded images for silhouette, match-on-action,
  eyelines, hand/prop occlusion, palette and post-cut timing. A cut may
  intentionally show a different composition or change art details.

The paired original explorer observatory example assembles three
independent shots: medium setup and reach, a newly authored enlarged
compass insert showing a needle turn and directional glow, and a
closer reaction/release. The medium shots share the exact authored
action tracks but have independently authored camera paths and half-open
trims. The insert uses explicit cross-scale registration for the held
fingertip, wrist and compass center.

```sh
PYTHONPATH=. python examples/explorer_edit_demo.py \
  project/medium/explorer-scene.json project/insert-scene.json renders/explorer-edit \
  --active-prop project/medium/prop-active.png
python -m anime_engine.continuity renders/explorer-edit/project.json \
  --review renders/explorer-edit/continuity-review.json
python -m anime_engine render-project renders/explorer-edit/project.json \
  --out renders/explorer-edit/discovery-edit.mp4
python -m anime_engine verify-project renders/explorer-edit/project.json \
  renders/explorer-edit/discovery-edit.mp4
```

This is an original stylized silent visual story with deliberately
registered artwork and artist-directed animation, not automatic
cinematography, physical compass simulation, or inferred continuity.

## Capture and hold a rigid prop mount

When a hand picks up an independently staged object, the artist can
capture the object's exact pose relative to the grip rather than merely
pinning a single point. A `grip_mounts` recipe samples the driver pose
after authored motion and IK contacts have been baked, captures the
driver-to-payload transform at acquisition, then follows the articulated
hand's translation, rotation and uniform scale. The source hierarchy
does not need a mid-shot parent switch.

```json
{
  "version": 1,
  "grip_mounts": [
    {"layer":"compass-control","driver":"right-hand",
     "start_frame":0,"end_frame":60,
     "driver_point":[852,1264.8],"payload_point":[852,1264.8],
     "tolerance":0.001}
  ]
}
```

- Driver and payload are existing layer/control IDs. The two points are
  artist-registered local coordinates on the corresponding transforms,
  not automatically detected fingertips or objects. They must meet in
  world space within the declared tolerance (0–10 px) at acquisition;
  the compiler rejects a mismatch instead of snapping the prop into place.
- The captured world affine relation is preserved throughout the inclusive
  mount interval. The compiler solves x/y/rotation/scale relative to the
  payload's own parent (including its pivot), checks the reconstructed
  transform and the actual grip point at every sampled frame, and unwraps
  rotation continuously across ±180° by choosing the nearest sampled
  orientation (do not use more than a half-turn between samples when
  subframe direction matters). Camera transforms are irrelevant.
- Before acquisition, the source payload pose is sampled unchanged. At
  release, the last mounted **world pose** holds through the rest of the
  shot, even if the original parent keeps moving. End at the shot boundary
  when the character should retain the object. Do not expect a free-falling
  physical object, automatic reparenting or a new motion trajectory after
  release.
- Ordinary authored payload opacity and descendant drawing/needle tracks
  remain intact. Independent future transform keys after acquisition,
  nested/dependent payloads, cycles, skinned mesh payloads or any payload
  that would move its own driver or an IK chain are refused. The driver
  may itself be an articulated IK descendant; its actual compiled pose
  is used, not only a requested target.
- At most 16 independent mounts, 100,000 total mounted frame samples and
  the ordinary 10,000-key limit are supported. The generated dense keys
  remain standard, editable scene tracks. Re-bake when changing the grip
  artwork, timing or rig. This is rigid registration, not finger
  collision, weight, physics or independently deforming object animation.

The original native-HD explorer compass lift example uses explicitly
registered contact points, continuous skinned sleeve deformation, a
look-to-compass anticipation, a lifted and turned object with a clear
separate needle/glow payoff, and a held final pose:

```sh
PYTHONPATH=. python examples/explorer_compass_lift_demo.py project/explorer-scene.json renders/native-lift
python -m anime_engine rigcheck renders/native-lift/lift-scene.json
python -m anime_engine render renders/native-lift/lift-scene.json \
  --out renders/native-lift/lift.mp4
```

The example expects the paired original 1080×1920 registered artwork.
In the separate shot copy only, it detaches the neutral compass control
from its original hand parent and applies the explicit rigid mount with
the same bind registration. Output is intentionally frame-authored at
12 fps for a five-second limited-animation proof. This is full-resolution
original artwork and measured rigid attachment, not a claim of a full
studio animation production pipeline.

## Bring a second articulated hand onto a moving mounted prop

Full-canvas artist controls often rotate around drawn shoulder, elbow and
wrist pivots rather than using the zero-pivot runtime IK representation.
An artist may compose the primary hand and mount the object first, then
solve a second hand against a precise point on the mounted object's
artwork. The `fk_grips` recipe bakes ordinary rotation keys and matches
both registered grip point and hand orientation.

```json
{
  "version": 1,
  "fk_grips": [
    {"upper":"left-upper","lower":"left-lower","hand":"left-hand",
     "follow":{"layer":"compass-control","point":[902,1318]},
     "hand_point":[228,1264.8],"orientation_offset":-175,"bend":-1,
     "start_frame":24,"end_frame":66,"fade_in_frames":6,"fade_out_frames":0,
     "joint_limits":{"upper":[-90,10],"lower":[-105,15],"hand":[-50,55]}}
  ]
}
```

- The authored controls must be in the hierarchy upper→lower→hand,
  with fixed bind translations equal to their artist pivots and unit
  local scales. The two segments derive lengths and neutral directions
  from those pivots (no stretching). Their common higher parent can
  still translate, rotate or uniformly scale. The source art and
  weights are unchanged.
- The independent target layer is evaluated *after* ordinary motion,
  contact and rigid prop mounts. The local `hand_point` is brought to
  the actual transformed target point. `orientation_offset` specifies
  the desired hand angle relative to the prop in degrees; choose the
  angle from registered artwork, not guessed anatomy. The solver
  compensates the wrist target for this orientation, selects the
  explicit ±1 elbow branch, and verifies actual point and angle.
- The specified local joint-angle limits are checked at every active
  sample. Unreachable grips fail, including positively weighted fade
  frames, instead of stretching or clamping the hand. A grip-target
  dependency cycle or overlap with another controlled chain or an
  existing runtime IK chain is rejected. A second-hand solve must also
  leave the earlier mounted object's primary driver and payload-parent
  chain untouched; otherwise its already baked rigid attachment would
  become stale.
- Before/after the interval, original rotation channels remain exactly
  sampled. Nonzero smooth fade frames blend the authored free-motion
  rotations into/out of the solved grip; the full contact is guaranteed
  only in the fully weighted part. Starting after frame zero or
  releasing before the shot ends requires a fade, avoiding an arbitrary
  hard switch. Existing authored nonrotation channels are preserved.
- A maximum of eight independent chains and 80,000 total grip samples
  are permitted. Ordinary keyframe and scene limits still apply. Use
  the normal `rigcheck` and visual review to find a folded sleeve,
  misdrawn grasp or collision; the analytical two-joint solve is not
  automatic anatomy, object physics or a finger-rig generator.

Original native explorer bilateral demonstration:

```sh
PYTHONPATH=. python examples/explorer_bilateral_demo.py project/bilateral-scene.json renders/bilateral
python -m anime_engine rigcheck renders/bilateral/bilateral-scene.json
python -m anime_engine render renders/bilateral/bilateral-scene.json \
  --out renders/bilateral/bilateral.mp4
```

The example requires separately registered original right and left sleeve
and hand artwork. The first hand rigidly carries the compass; the second
hand reaches to a different brass-rim landmark and supports it through
the final presentation, needle/glow reaction and torso weight shift.
Source art is copied into a new shot; the original scene is not edited.
It is an intentionally limited-animation, native-HD original character
calibration rather than a claim of learned whole-body acting.

### Grounded full-body stance and swing

For artist rigs with `thigh → shin → foot` full-canvas pivots, `grounded_gait`
creates two independent scene-space sole controls and uses the bounded FK
endpoint+orientation solver. Unlike the older ankle-only IK gait, a sole
landmark stays put **and the foot does not rotate** throughout stance.
Both limbs retain their bind lengths; the compiler rejects impossible reach,
joint-angle violations, overlapping swings, and generated ID collisions.

```json
{
  "version": 1,
  "grounded_gait": {
    "feet": {
      "left": {"thigh":"left-thigh", "shin":"left-shin", "foot":"left-foot",
        "sole":[310,1666], "point":[310,1666], "bend":-1,
        "joint_limits":{"upper":[-90,90],"lower":[-100,100],"hand":[-90,90]}},
      "right": {"thigh":"right-thigh", "shin":"right-shin", "foot":"right-foot",
        "sole":[550,1666], "point":[550,1666], "bend":1,
        "joint_limits":{"upper":[-90,90],"lower":[-100,100],"hand":[-90,90]}}
    },
    "steps": [
      {"foot":"right", "start_frame":8, "end_frame":18,
       "point":[720,1666], "lift":35, "pitch":12}
    ]
  }
}
```

The step path has smooth horizontal travel, a quartic lift arc, and a
quartic pitch envelope in degrees (zero endpoint speed and zero pitch at
touchdown). Plant orientation is zero in world space; draw the neutral boot
with its sole level. Specify a scene-space landing point and lift in pixels,
and animate the pelvis/body independently to maintain physical support and
reachable legs. One foot remains in stance at all times. This does not
infer balance, weight, collision, anatomy, terrain, or physically accurate
heel/toe roll. Inspect art/mesh deformation and the actual silhouette before
final rendering. Generated controls are editable ordinary keyframes.

The original native full-body working example
`examples/explorer_grounded_lift_demo.py` expects the registered full-body
explorer fixture and, if the source stage contains a baked shadow,
`--shadow-source` accepts a clean stage PNG plus separated native
`ground-shadow.png`. It makes a 5.5-second 1080×1920 limited-animation shot
at 12 fps with a right-foot swing, crouch, lantern handle contact, lift,
rise and a left-foot recovery step. The shadow moves with the stance
rather than sliding independently. This example's choreography is explicitly
authored to this rig, not universal automatic animation.

### Linked drawing sets for pose-specific expression art

When a three-quarter head, eye, brow and mouth redraw uses a different
registration from the previous pose, switching individual files by
independent timing can create a mismatched face. Define an atomic cel set
inside a performance recipe:

```json
{
  "states": {},
  "cel_sets": {
    "face": {
      "down": {"head-art":"head-down.png","eyes-art":"eyes-down.png",
               "brows-art":"brows-down.png","mouth-art":"mouth-down.png"},
      "up": {"head-art":"head-up.png","eyes-art":"eyes-up.png",
             "brows-art":"brows-up.png","mouth-art":"mouth-up.png"}
    }
  },
  "cues": [
    {"frame":0,"sets":{"face":"down"}},
    {"frame":34,"sets":{"face":"up"}}
  ]
}
```

Each named set has 2–32 complete drawing states, each containing the same
2–24 static artwork layers. Initialize every linked set at frame zero.
All its members switch together, without offsets; separate ordinary
`states` and `cels` remain available for unrelated layers. The compiler
rejects overlapping groups, missing members, independent changes to linked
layers, and unknown states. Redraw registration and artistic consistency
are authored, not inferred. The result is an ordinary editable cel
schedule, not synthesized in-between drawing.

`examples/explorer_linked_reaction_demo.py` uses independently drawn
native 3/4 explorer down/up face banks and a two-shot hard cut on the
lantern glow and upward reaction, with artist-declared grip/prop/head
landmarks. The original bent sleeve is a single rigid drawing, so only
shoulder/torso motion is authored; no invented elbow deformation.

### Lit redraw sequence and eyeline insert

`examples/explorer_light_reveal_demo.py` builds a native 1080×1920
three-shot, seven-second original character sequence from the registered
lit explorer fixture. The actual down/mid/up drawings include matching
face-light layers, and a second linked bank atomically switches sleeve,
hand and their matching highlights. Artist-authored light-envelope tracks
increase brightness on hair/face, hand, sleeve and jacket as the lantern
rises. A distinct doorway-only insert shows the engraved symbol revealing
before returning to the closer up-pose reaction.

The shot-local banks intentionally expose only art needed by the trimmed
shots, so full-canvas assets stay within the decoded pixel budget. All
shots evaluate the same global source frame clock. The doorway-only
eyeline cut is not a match-on-action shot: verify the shared engraving
landmark and reveal opacity at both cut boundaries, while separately
checking registered hand/lantern geometry across the two actor shots.
The light is hand-painted, registered and opacity-animated, not a
physically simulated illumination or automatically drawn in-between pose.

### Grounded profile entrance and physical occlusion

`examples/explorer_portal_walk_demo.py` uses the independently inked
native full-body profile and rear-side explorer states from the artist's
`portal-model-sheet.json`. The model sheet declares all paired torso,
head and facial drawing filenames; one linked state switch at the
threshold prevents a mismatched face or backpack. A four-step grounded
sole phrase advances the pelvis 540 scene pixels. Both leg meshes bend
around the fixed joint geometry while world-space stance anchors remain
locked, with bounded angles and authored swing lift/pitch. Near and far
sleeves are independently drawn rigid arm poses and move only at their
shoulders, preserving the cuff and lantern attachment.

Two masked portal panels physically slide apart to reveal the warm
interior, and a distinct foreground jamb occludes the actor as she enters.
The final pose deliberately remains partly visible behind the jamb,
rather than faking disappearance with a fade. This is a single continuous
six-second shot and has no editorial cut to hide foot motion. Artist
choreography determines the stride and timing; it is not an automated
collision, balance or physically simulated walking model.

### Artist-directed heel strike and toe-off

The optional roll extension to `grounded_gait` keeps a different point
of the **same rigid boot** planted through departure and touchdown.
Declare heel and toe landmarks on the level bind sole, with the sole
point strictly between them. A step can then contain:

```json
{"foot":"right","start_frame":6,"end_frame":16,
 "point":[600,1666],"lift":38,"pitch":0,
 "roll":{"toe_frames":2,"heel_frames":2,"toe_degrees":16,"heel_degrees":10}}
```

Toe roll occupies the frames immediately before swing start; heel roll
occupies those after swing end. Positive authored degree magnitudes
raise the opposite end of the boot, accounting for the direction of
its bind sole. The compiler derives the virtual sole target from the
exact stationary heel/toe pivot and rotated offset, then solves the same
fixed-length artist FK chain. Swing moves between the rotated endpoints
with the existing quartic lift envelope; flat stance still pins the
original sole and zero pitch. Expanded roll/swing intervals must remain
ordered, nonoverlapping and within the shot so the opposite foot always
has support. This is frame-sampled artist animation; no collision or
weight/balance dynamics, automatic terrain, or articulated toe joint.

`examples/explorer_portal_roll_demo.py` uses the refined native profile
fixture, intermediate turn state and explicitly timed pelvis trajectory
with continuous horizontal velocities. Four strides include exact toe-off
and heel strike rather than only a flat boot swing. Compare against the
original portal example with the same author-defined rig; the change
does not imply motion-capture realism.

The native refined example exports a two-trim project because the three
complete redraw banks plus full-resolution stage exceed the single
scene asset budget. Both trims use the same source frame times and
identical camera; the overlapping boundary redraw is pixel-identical.
This is an asset-memory split of one continuous shot, not a visible
editorial cut or a restart of the gait.

### Pose-specific dialogue mouth banks and map contact

`examples/explorer_map_dialogue_demo.py` uses two registered native
original portrait drawings (attentive and front), each with its own
A–H/X mouth bank and fixed native-resolution face crops. It synthesizes
two explicitly original diagnostic sentences using local FFmpeg FLITE,
not a real-person voice or a human-quality recording. The exact PCM
phrase bounds and hash feed the dialogue anchoring compiler. The pinned
official local Rhubarb 1.14.0 executable emits one common recognized
cue timeline; each pose-specific mouth bank is independently baked to
ordinary editable cels. No mouth-family substitution across head poses.

The hard cut occurs in deliberately inserted zero-sample silence, not
during speech. Each scene is first compiled against the actual registered
PCM to enforce the dialogue hash/rate/sample count, then baked and made
silent for use in the project timeline with the one unchanged master WAV.
The pointing hand follows the map landmark via the bounded exact FK
grip, with artist-authored approach and release, and independently
timed eyes/brows/blink gestures tied to phrase edges.

The example preserves the recognizable cue document and writes a separate
artist-review document. For this exact known synthetic recording, the
recognizer omits the first 'mark' lip closure; frame 26 is an explicit
one-frame artist A closure before the D opening. The low-band transition
and known script motivate this choice; exact phoneme alignment and human
recognition accuracy are not established. Fully contained inserted
zero-PCM intervals are independently checked for rest. The master stays
unchanged by all visual editing.

### Silent decision acting: eyes lead, body follows

`examples/explorer_map_decision_demo.py` uses the refined original
portrait fixture and *artist-drawn downward gaze*, pressed/thoughtful/
resolved mouth expressions, asymmetric brows, and a more explicit
pointing hand. The change is a silent reaction study, not a dialogue or
lip-sync claim. The gaze changes first; the head tilt follows; a small
torso rotation and vertical movement follow the head. A held worried
look and blink create anticipation before the articulated hand reaches
the map. The exact fingertip is then locked to the map mark for the
recognition beat, with the other hand carrying the map throughout.
A synchronized map glow and changed brow/mouth register understanding.
The gaze lifts, the head and torso recover, and a blink conceals the
independently drawn near-frontal head transition. The open-hand gesture
resolves and settles while a bounded camera push retains both face
and map.

This is artist-authored pose timing and registered cels, not automatic
emotion inference or an anatomical/physics simulation. Mouth drawings
are silent expressions; no audio is created or implied. The previous
dialogue portrait is useful for before/after visual craft comparison
but is a distinct performance, not an identical-timing A/B test.

### Independently edited facial paint and light reaction

`examples/explorer_layered_light_demo.py` stages a five-second silent
original reaction using the layered portrait source. Four head passes
(base, shadow, highlight, line) and three separately drawn expression
passes (eyes, brows, mouth) are treated as one seven-layer atomic pose
bank. Changing head orientation switches all seven registered drawings
together; shadow/highlight opacity remains independently editable. The
source artist's line does not crossfade or drift when a light changes.

The map's small glyph first flickers, then emits a stronger pulse. Eyes
lead attention, the head and torso recoil, and the free hand opens and
rises toward the chest in a protective gesture. It does not pretend to
touch an unseen surface. A sustained frame group lets the gesture read;
the reflected light subsides, the arm lowers, and a blink conceals a
synchronized frontal redraw. The map stays attached at the exact
registered left-hand grip through the whole shot. This is a deliberate
silent performance, not simulated natural optics or automatic acting.

The recipe writes both the compiled scene and a controlled comparison
scene with identical geometry, exposures, camera and line work but
opening-state illumination held fixed. This permits actual same-frame
pixel comparison of the artist-painted light changes; it is not an
identical-action A/B comparison against the earlier dialogue or map-point
story. All source art remains local and the example refuses to overwrite
a nonempty output directory.

### Matched multi-shot mechanical action

`examples/explorer_lockbox_demo.py` uses an independently drawn native
medium portrait and a separately inked lockbox insert. The story is
silent and deliberately small: inspect the box, grip and rotate its
brass knob, see the mechanical indicator and seam illuminate, then
return to the explorer's relieved response. The case itself is closed;
the gesture and indicator suggest unlocking, not a simulated opening.

The authored right-hand grip is constrained to the exact knob contact
point and rotates together with the dial; the support hand holds the
same case. Both shots use one source frame clock. The insert magnifies
the registered box by exactly three with artist-specified translation;
the first hard cut happens during real knob motion, the second after
the detent settles. The existing continuity checker validates the
shared scene-space grip, bezel and support anchors and a rotating
off-center marker, including one-step velocity at each cut. The
existing shot-match checker independently fits three-plus non-collinear
screen-projected fixed landmarks at the shared boundary instant,
allowing different camera framing without inventing new geometry.

All timing, rotation, art exposures and camera edits remain editable;
there is no physical collision, torque or material simulation. The
example exports a three-trim project and refuses to overwrite an
existing nonempty proof folder.

### Grounded original courier retrieval

`examples/courier_capsule_retrieval_demo.py` uses the independently
drawn original adult courier source with linked body, head and face
poses, articulated trousers/sleeves and a separately drawn pinching
hand. The character notices a capsule on a stone step, shifts weight,
steps closer, bends, grasps the handle, rises and takes a small
recovery step before inspecting the object. The capsule remains
stationary until the authored grip is established; then the separate
prop path and exact FK hand pin travel together. This is not a
collision or physics simulation.

The motion uses the existing grounded gait and moving FK grip tools
with artist-registered sole, wrist and handle coordinates. The step
and crouch are authored, with linked independently drawn body/face
states rather than a single rotated image. The example checks the
actual ink coverage of the four source anchors, fixed support
contacts, visible boot silhouette penetration, foot target angle,
arm/leg joint coherence, stationary initial prop, moving grip and
linked exposures. It does not infer body weight or contact pressure.
The actual artist has to approve the poses, hand anatomy, ground
clearance and final decoded motion, not just geometry measurements.

Use the original courier's `courier-scene.json` and
`courier-model-sheet.json` in the same folder, compile to an empty
output directory, preview the opening, crouch/contact and payoff,
then render and verify the silent native-HD scene with the ordinary
CLI. No new voice or music is implied.

### Refined cross-body capsule hold

`examples/courier_tucked_retrieval_demo.py` revisits the original adult
courier with a narrower recovery stance and a more tucked elbow. The
new authored arm guide lifts the capsule clear of the step first,
then brings the forearm across the body to hold the capsule in front
of the torso. The prop moves with the actual hand rather than forcing
the arm to follow an arbitrary high/outward target. The other shoulder
does not flare as far during the crouch, and the independently re-inked
inspect gaze is directed toward the central object.

The example uses existing acting tools in three explicit stages:
solve the initial exact stationary handle contact, author the
post-contact shoulder/elbow/wrist angle guide from those resolved
angles, then calculate an independent local prop control track from
the guide's evaluated hand matrix. A final existing FK grip compile
checks the same moving pin and orientation. The guide is not an
automatic dynamics, anatomy or contact-pressure solver. It deliberately
keeps the same bend branch. Every authored sample remains editable in
the ordinary scene/recipe documents, and the report checks that the
final locked arm follows the selected guide waypoints numerically.

The artist's paired sleeve drawings use the same weighted geometry;
identity opacity parents switch the corrected elbow paint at the linked
crouch pose, without animating a skin layer's transform. The corrected
boot soles are evaluated against the actual floor using visible source
alpha pixels, not just invisible foot controls. Grounded support,
capsule grip, joint gaps, sleeve visibility, pose exposures and final
native pixels are reviewed independently. A numerical pass does not
imply realistic human weight, anatomical correctness or studio-grade
character animation.

Compare the original and refined native decoded shots at matched
source frame indices to evaluate posture and contact. The revised
trajectory is an intentional new authored performance, not a
same-pose pixel A/B test of art alone.

### Courier's spoken decision (original local synthetic diagnostic)

The follow-up to the grounded retrieval uses the new original courier portrait
fixture, two independently drawn face orientations and an editable two-shot
project with one frame-authoritative audio master. The dialogue is original:
"That is the signal. We can move." FLITE's local `slt` diagnostic voice is
synthetic, not a performer. The explicitly supplied pinned Rhubarb 1.14.0
binary (SHA-256 verified by the example) performs recognition locally. It is
not a claim of human-quality acting or phonetic accuracy.

```sh
PYTHONPATH=. python examples/courier_signal_dialogue_demo.py \
  /path/to/courier-dialogue-scene.json /path/to/new-proof \
  --rhubarb /path/to/rhubarb
python -m anime_engine render-project /path/to/new-proof/project.json \
  --out /path/to/new-proof/signal.mp4 --cache-mib 0
python -m anime_engine verify-project /path/to/new-proof/project.json \
  /path/to/new-proof/signal.mp4
```

The generated dialogue annotation records the explicitly concatenated source
phrase sample ranges, not guessed word boundaries. The middle silent beat
allows a blink-masked cut to the front pose. Each shot uses the same full
source clock, preserves pose-specific registered crop offsets, and bakes
A–H/X selections to ordinary editable cels. Only intervals with complete
frame coverage by verified inserted zero PCM may be corrected automatically
to X; a partially overlapping edge frame remains as recognized. This is
tested, and the exact baseline, corrections and source metadata are retained.
Never invent a closure merely to make the animation appear more accurate.

### Continuous turn during the courier's spoken decision

The two-shot spoken diagnostic above deliberately cuts to a new portrait.
The follow-up instead uses four independently inked head orientations within
one continuous camera shot. Its two intermediate banks are not face crossfades,
generated motion, or a rotated endpoint sprite. Each bank includes its
own registered eyes, brows and resting mouth. The original two-speaking-pose
A–H/X banks are preserved. One atomic linked face exposure changes all four
parts together. A blink and anticipation overlap the brief authored turn.

```sh
PYTHONPATH=. python examples/courier_continuous_turn_demo.py \
  /path/to/courier-dialogue-scene.json /path/to/new-proof \
  --rhubarb /path/to/rhubarb
python -m anime_engine render-project /path/to/new-proof/project.json \
  --out /path/to/new-proof/continuous-turn.mp4 --cache-mib 0
python -m anime_engine verify-project /path/to/new-proof/project.json \
  /path/to/new-proof/continuous-turn.mp4
```

Use the augmented courier-turn fixture with exact endpoint art and intermediate
banks. The source audio and actual Rhubarb cue SHA must equal the previous
diagnostic; if the local synthesizer/recognizer differs, this authored timing
recipe refuses to silently adapt. Intermediate head frames 50–55 must occur
within verified inserted zero PCM and use X, not a speaking drawing. Tests
reject mismatched banks and unverified/speaking intermediate exposure. The
camera has a continuous slow push; the single-shot project never cuts or
crossfades. This is limited cel animation with discrete hand-authored
drawings, not optical/3D head rotation or an automatic full-motion system.

### Courier signal story: retrieval, spoken decision, matched insert and route payoff

This four-shot edit combines exact previously verified original source scenes
and an independently inked capsule/hand close view and wall signal environment.
The retrieval trim is frames 8–103 (96 frames), the single-shot portrait dialogue
trim is 0–93 (94 frames), then 24 frames of capsule insert and 24 frames of
world reveal: 238 frames at 24fps (9.9167 seconds). The exact prior original
synthetic FLITE diagnostic and real pinned Rhubarb cue file are retained; the
original mouth/turn exposures are not retimed or re-generated.

```sh
PYTHONPATH=. python examples/courier_signal_story_demo.py \
  /path/to/refined-retrieval/courier-scene.json \
  /path/to/continuous-dialogue/turn-scene.json \
  /path/to/independently-inked-signal-fixture /path/to/new-proof
python -m anime_engine render-project /path/to/new-proof/project.json \
  --out /path/to/new-proof/story.mp4 --cache-mib 0
python -m anime_engine verify-project /path/to/new-proof/project.json \
  /path/to/new-proof/story.mp4
```

The local source SHA checks refuse changed retrieval/dialogue revisions and
changed source audio/cues. The project uses an explicit audio clip trimmed
0–94 at timeline frame 96, gain 1, no fade; the mixer proof compares every
source PCM sample duplicated to stereo and all leading/trailing zero samples.
The following capsule insert uses the next source trajectory frames 94–117:
its independently authored close view shares a 3× registration with the
portrait's exact four rigid landmarks. Applied transforms preserve those
landmarks and the incoming continuous grip, and shot-match reports fitted
screen-space residuals. Artist-authored separate illumination on the prop
and distant route glyph makes the reaction readable. The wall payoff is a
motivated scene cut, not a claim of 3D scene reconstruction or simulated light
transport. The retrieval-to-portrait angle change uses separate drawings,
not a verified exact same-view geometry match. As always the synthetic
recording and stylized cel motion are a technical production proof rather
than a human voice or finished theatrical animation.

### Matched wide-to-portrait courier cut

The revised first cut retains the verified 238-frame project manifest,
original speech and exact PCM mix. It uses newly authored full wide head
and face banks with the established portrait's registered vector geometry,
rather than resizing raster artwork. The wide inspect blink now resolves
before the cut (source frames 96–98); the portrait opens on its existing
downward gaze/concern drawing rather than a conflicting neutral gaze.
All portrait drawing choices after frame 4 and every mouth exposure remain
exact. A small authored late wrist roll (source frames 95–103) aligns the
visible grip-to-capsule axis, deriving the independent capsule transform from
the original wrist trajectory and exact held pin. The head tilt is similarly
settled to the next portrait. A restrained 18° opening portrait wrist
counter-roll naturally relaxes to the original transform by source frame 12,
before speech; the suspended capsule counter-rotates about the held pin,
retaining its matched body axis. Earlier transforms and all unaffected
controls remain exact; the edited source proof checks joints/held grip,
unchanged matrix tracks and the original audio mix hash.

```sh
PYTHONPATH=. python examples/courier_matched_story_demo.py \
  /path/to/verified-signal-story/project.json \
  /path/to/matched-wide-art /path/to/new-proof
python -m anime_engine render-project /path/to/new-proof/project.json \
  --out /path/to/new-proof/story.mp4 --cache-mib 0
python -m anime_engine verify-project /path/to/new-proof/project.json \
  /path/to/new-proof/story.mp4
```

The artist's named visible head landmarks come from the original portrait
path registration and must have actual solid source ink in both source
drawings. The shot-match fit validates that head registration only; it
does not imply exact whole-body or hand geometry across differently drawn
perspectives. In particular the wrist-to-grip direction and hand silhouette
remain different in the two drawings even after the opening counter-roll. A mechanically exact grip within each
shot and a matched prop axis do not establish continuous 3D hand motion
across the cut. No new speech, recognition, music or simulated motion
generation is involved.

### Clean-room reproduction of the complete original v0.36 courier story

From a fresh Animei source checkout, this one local command reconstructs the
complete original four-shot story without any earlier generated proof folders,
downloaded media, recordings, or project paths:

```sh
PYTHONPATH=. python -m examples.courier_story_rebuild /path/to/fresh-output \
  --rhubarb /path/to/trusted/rhubarb-1.14.0
```

It performs the published generators in fixed order: original wide courier
art, sleeve/boot/grasp refinement, guarded retrieval acting, independently
inked turn portrait, actual original synthetic FLITE dialogue and pinned
Rhubarb recognition, continuous-turn acting, capsule insert and route-light
art, story assembly, registered wide head re-ink, and matched cut refinement.
The generator dependencies are local. Rhubarb may be explicitly supplied or
found on PATH, but must match SHA-256
`d9aefa0627f843cd306333cc761368c4750ceddfa43236f0e607fa074249390c`.
No download or installation is attempted. FFmpeg and ffprobe must be on PATH
and FFmpeg must include the FLITE source filter. Python, Pillow and NumPy are
required. The tested reference combination is Linux x86-64, Python 3.12.16,
Pillow 13.0.0, NumPy 2.3.5, zlib 1.4 and FFmpeg/ffprobe 7.1.6-0+deb13u1,
with the pinned official Rhubarb 1.14.0. Local tool versions are recorded.

The stage runs generators in isolated local subprocesses and a temporary
directory beside the requested destination. It retains the existing hard
source and audio hashes; it does not disable them to make a different
toolchain pass. The final 101-file generated source closure has canonical
relative-path/SHA256 inventory hash
`155a91e96c342eb93a01353e39f4d135638ebc7ea5da7a9d58f066c9f2a0fbfc`.
The four scene JSON hashes, exact 238-frame project manifest, original
synthetic WAV, actual Rhubarb cues and final 476,000-sample stereo mix must
match the reference. If local synthesis, floating-point evaluation or
image encoding differs, the rebuild fails closed before publishing; matching
software versions do not alone guarantee cross-platform byte identity.

The default also renders the 1080×1920 H.264/AAC 238-frame story, performs
normal strict MP4 verification, then independently raw-decodes every frame,
checks native source sample pixels and decoded stereo audio alignment.
Encoder bitstreams are not guaranteed byte-identical across FFmpeg builds.
Use `--source-only` to generate and verify the exact editable source closure
without rendering. In either mode the output directory is published
atomically with no replacement only on success, containing `project.json`,
local dependencies, `rebuild-report.json` (and `story.mp4` in render mode).
No prior artifact or media is required. A failure leaves the target absent;
an existing destination is refused unchanged. The original dialogue is
synthetic diagnostic speech, not a professional recorded voice, and this
rebuild is a reproducibility demonstration rather than studio-quality art.

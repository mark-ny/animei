# Offline artist keyframe request editor

Generate a small standalone HTML page from a validated existing local
scene. Open it in an ordinary browser on your own computer, without
a server or internet connection:

```sh
python -m anime_engine.keyframe_editor scene.json --track head rotation --track hand x --out editor.html
```

Select actual layer/channel names. If `--track` is omitted, all eligible
explicit channels are included, provided they fit the eight-track and
4,000-key limits. A larger scene requires explicit track selection.
The page embeds only the selected numeric key data, scene dimensions,
frame count, FPS and source-file SHA-256, not actual artwork, recordings
or filesystem paths. The generator validates the source and dependencies,
uses an independent snapshot, rechecks original source bytes, and
publishes a new HTML file exclusively. It never starts a server or
opens a browser automatically.

## Make a request

1. Choose the control/channel and inspect the sampled before/queued-after
   curve. Frame markers refer to the original explicit keys; off-grid
   or ambiguous keys are displayed but not selectable.
2. Tick individual keys, select a range of source frames, or clear the
   selection. The list displays the first 300 keys in the current range
   for readability; range selection covers all eligible keys in that range.
3. Select an action and queue it. **Set** changes value and/or incoming
   easing; no-op selections are skipped. **Move** and **Copy** take a
   relative integer frame offset, preserving the original value and
   easing. **Sample source values** evaluates the *original* curve at
   source frame + offset, queues explicit set-value operations, and can
   return smoothly to the original value over the final selected N
   frames. A negative sample offset delays the values, not the keys.
4. Inspect the queue; remove incorrect operations or clear it.
   A destination collision disables download until the complete queue
   becomes valid. Intentional simultaneous swaps are supported. A key
   cannot have more than one operation in the queue. Numeric ranges,
   easing names, explicit-frame selection, operation count and review
   frame bounds are checked against the embedded snapshot.
5. Enter 1–8 distinct review frame indices (the native review pixel
   budget may impose a smaller limit), then download the JSON request.
   Alternatively, select and copy the JSON text.

No action writes or applies a scene. Browser validation is for editing
convenience; it is **not** the authoritative scene validator. Compare the
source SHA-256 shown at the top of the page with the intended local
original. If the scene has changed, regenerate the editor. The existing
Python plan/apply commands bind the current source and dependencies,
validate the complete proposed scene and create a fresh revision:

```sh
python -m anime_engine.keyframe_edit plan scene.json keyframe-edit-request.json --out plan.json
python -m anime_engine.keyframe_edit apply scene.json plan.json --out revised-scene
```

Review the resulting actual native before/after frames and curve sheet.
Render a short project preview before replacing a shot. The editor does
not infer rig contacts, reroute other channels, preserve artistic
constraints automatically, or modify the original project.

## Demonstration: original lockbox insert

For the 120-frame native lockbox close-up built by
`examples.explorer_lockbox_demo.py`:

```sh
python -m anime_engine.keyframe_editor lockbox/insert-scene.json \
  --track lock-seam opacity --track lock-indicator opacity \
  --track lock-glow opacity --out lockbox-light-editor.html
```

In the page, choose each light track in turn, select source frames
56–75 inclusive, choose **Sample source values**, set offset −6 and
return frames 6, and queue. Use native review frames
`54,62,68,78`. Download the resulting request. This produces 57
explicit changes equivalent to the earlier keyframe lockbox retime
example: the lighting payoff occurs later, then exactly catches up
before the outgoing cut. The hand, dial motion, fitted camera and
original art are untouched.

The optional repository test harness uses Node 18+ to simulate actual
trusted page event handlers with a small mock DOM. It tests queue
operations, validation and explicit download using the exact trusted
script hash; this is not a real browser or visual-layout test. A
standalone offline browser is needed to visually inspect the editor
interface itself. The native frame comparison and MP4 export are
verified by the ordinary animation engine independently of the editor.

## Safety and limits

- The HTML contains only static repository CSS/JS with a strict
  content-security policy (hash-bound script/style, no network or
  forms). Selected source labels are inert escaped JSON and rendered
  as text. No arbitrary code, external dependencies, hidden scene
  mutation, automatic plan/application, or persistent local storage.
- The download is a strict version-1 keyframe request JSON. It is
  generated only after a deliberate button press; a browser may
  still require download permission. No API keys are required.
- 1–8 explicitly selected tracks, at most 4,000 source keys and 1,000
  queued operations, 1 MiB maximum HTML. Tracks with weighted mesh or
  IK-overridden rotations are rejected according to the existing
  keyframe editor. Browser curve plot is sampled, not a renderer.
- This is an offline lightweight **request editor**, not a
  drag-and-drop keyframe manipulator or a full live animation studio.

# Signalglass: continuous articulated sleeve, hand and eyepiece action

An original four-second, single-shot silent portrait of the courier at a
blue-hour watchtower. The courier studies a distant warm signal, raises a
brass signalglass to a registered eye, turns the forefinger slightly to the
focus grip, lowers the instrument, and registers a quiet recognition. The
entire gesture is visible in one 1080×1920 shot at 24 fps. It is an editable,
stylized limited-animation study, not a generated film or a claim of
professional studio anatomy.

The earlier profile artwork supplies the established swept hair, ear stud,
warm complexion, gold scarf and overall identity. This study re-inks the
torso to **remove the previous baked hanging near sleeve**: the sole near
arm is now an independently drawn moving sleeve, with the far sleeve
remaining in the torso drawing. The new prop is a hand-inked brass optical
instrument, with telescoping barrel, rubber eyepiece, knurled ring, etched
collars, lens and soft reflected highlight. The hand has separate palm and
foreground finger layers and a second independently drawn focus-position
forefinger; it is not a flattened prop-and-hand image. The background is
the published original watchtower architecture graded to blue hour with
a distant tower silhouette and warm signal grounded on the ridge.

| Frames | Acting beat |
| --- | --- |
| 0–11 | Hold the instrument low, downcast eye, short anticipation dip and blink. |
| 12–31 | Lift along a curved wrist path with bent elbow and changing cloth contour. |
| 32–49 | Eyepiece stays exactly on the registered eye; narrow gaze and finger focus adjustment. |
| 50–75 | Lower along a related but distinct controlled path. |
| 76–95 | Recognition: separately drawn turn and lift head contours, blink and settle. |

## Arm exposure construction

The shoulder landmark is fixed in the medium composition. The eyepiece
path and rotation are authored as explicit integer-frame keys, then the
wrist is derived by applying the inverse registered eyepiece offset; an analytic two-link
construction solves the selected elbow on the continuous bend side. The
upper and forearm center-line lengths are 345 and 450 native pixels.
There is no mesh stretch or moving cutout of the first sleeve artwork.

Each of the 36 held sleeve drawings is rerasterized in a fixed native local
window from the solved three landmarks. The silhouette includes a curved
outer elbow, a re-evaluated internal bend, tapered width, directional cloth
planes, crease lines, long seam and folded cuff. This is artist-directed
procedural re-inking rather than physical cloth or hand-drawn arbitrary
anatomy. Holds deliberately sample at two frames during faster action
(12 drawn poses per second), with one-frame exposures during the final
lateral approach and first withdrawal; slower preparation and recovery use longer
holds. The underlying project remains 24 fps, with continuous subtle
camera movement. The local source drawings stay within the engine's
64-million decoded-pixel budget.

The wrist registration is the origin of the explicit hand/object control.
The optical and palm layers use the same transform; the grip and eye
pins lie inside visible source ink. The wrist's ordinary hold track uses
the exact exposure schedule, so the sleeve and hand cannot drift between
cel changes. The instrument first rises outside the face, then moves laterally into
the eye after reaching sight height. The static eye landmark and eyepiece coincide through all
18 held sight frames (the verified contact interval is frames 32–49,
inclusive). The eye is an artist-created alignment mark, not a physical
3D ocular measurement.

## Reproduce

All destinations must be fresh.

```sh
python -m examples.courier_signalglass build NEW_SIGNALGLASS
python -m anime_engine render-project NEW_SIGNALGLASS/project.json --out SIGNALGLASS.mp4 --cache-mib 0
python -m anime_engine verify-project NEW_SIGNALGLASS/project.json SIGNALGLASS.mp4
python -m examples.courier_signalglass sheet SIGNALGLASS.mp4 SIGNALGLASS_BEATS.png
python -m examples.courier_signalglass sheet SIGNALGLASS.mp4 SIGNALGLASS_ALL.png --all
```

Build emits ordinary editable `scene.json` and `project.json`, per-exposure
RGBA art, independent prop, palm, expression and head PNGs, and a native
contact/geometry report. Changing optical keys or pose drawings requires
regeneration and a fresh visual and contact review. Cels can also be
repainted using the normal artist tools. No downloaded picture, completed
video, private voice or model is needed.

## Actual verification

- Solve the two arm lengths and wrist pin at every one of the 96 integer
  frames. Check the fixed shoulder and cuff source pixels and verify
  that both focus fingers retain the visible registered grip.
- Test every held eye contact and the actual head/eyepiece source alpha.
  Check conservative transformed optical-asset bounds against the camera
  on all frames; a cropped tip fails the build. At each held prop exposure,
  render the actual head and prop alpha passes. Outside the lateral entry/
  exit interval no opaque overlap is permitted; during eye-side overlap
  its projected alpha box must remain within the narrow eye corridor.
- At twelve representative frames, render the actual native layer alpha
  passes separately and compare palm/cuff and glass/finger at the
  projected pin. Four sampled sight frames also check the head and
  eyepiece overlap. Opaque pin checks do not establish collision-free
  fingers or 3D surface contact.
- Decode all encoded frames at native RGB24 and produce independently
  sampled actual encoded-frame sheets; the all-frame sheet displays each
  frame so silhouette continuity and hold timing can be inspected.
- The scene is silent. No recorded speech, music, external visual assets,
  physical cloth simulation or complete anatomical hand rig is claimed.

The art remains a stylized close profile with limited expression banks
and deliberately stepped sleeve poses. A later studio-quality pass needs
an animator's more fluid head/shoulder motion, subtle wrist articulation, richer painted anatomy,
finger rotation/depth, composition and real artist review. The continuous
visible gesture is a concrete improvement over a single rigid sleeve
rotation, not an automatic animation-quality guarantee.

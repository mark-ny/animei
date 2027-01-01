# Brace Step — planted-foot choreography and explicit contact release

This six-second acting exercise uses the **same original fictional repair
engineer and station art** already bundled by Relaylight. No new generated
artwork, external model, reference video, or user asset is necessary. The
source WebP bytes are unchanged from the independently documented original
sources in [Relaylight](RELAYLIGHT.md). This example adds new editable motion,
not another source illustration or a new image-generation feature.

A preparation shifts her weight, the leading boot lifts and plants closer
to the machine, the reaching fist moves into exact register with the grip,
then both feet brace during the lever pull. Once the detent and lamp respond,
her hand leaves the lever, the trailing foot steps into a narrower stance,
and her body rises into the held relieved expression. The camera keeps both
boots and the hand visible through the approach, load and recovery. Only
after both feet are planted does it cut to a tighter upper-body reaction.

| Displayed frames | Motion |
| --- | --- |
| 0–7 | Anticipatory stance; hand and stationary handle are separated. |
| 8–24 | Lead foot swing, articulated knees and torso advance; rear ankle remains planted. |
| 25–28 | Leading foot is planted before the grip aligns. |
| 29–64 | Exact registered grip follows lever angular travel, with both boots planted and lowering hip. |
| 65–84 | Detent recoil settles, lamp lights, and hip begins recovery. |
| 85–89 | Hand retracts; lever holds the latched angle. |
| 90–108 | Trailing foot swing and renewed weight transfer; lead ankle remains planted. |
| 109–118 | Both boots planted; pelvis rises, shoulders and head recover. |
| 119–143 | Matched camera cut to face/upper-body, with separate expression art and subtle settling. |

The executable uses the existing Relaylight part masks and three-bone
weighted meshes without modifying the source or engine. The independent
per-frame target tracks include two distinct planted/swing/plant
intervals, bounded sole rotation only while airborne, a separate grounded
shadow for each boot, sampled hip and head control, a free approach and
departure path for the wrist, and exact lever-contact registration only
during the intended hold. Rendition remains ordinary local scene/project
JSON plus editable transparent PNG part crops; lighting, lever, shadow,
face and camera layers remain independently editable. There is no music or
audio.

The audit checks each displayed frame's real solved joint-center gap and
mesh topology, every stance-frame's zero ankle translation from its
authored ground anchor and zero target rotation, at least one stance foot
every frame, actual native-composited wrist/ankle seam and stance-sole alpha
samples, actual native hand/lever coverage while gripping, and sampled
absence of hand alpha at the lever center before/after contact. This
establishes registration and selected visible raster checks; it does not
establish a physical center-of-mass model or independently simulated fingers.
The shoe is rigid, and the separate original facial cel changes only the
expression. Reuse of an existing partly crouched illustration limits
natural extension and movement beyond the source pose. Some texture
compression remains visible at strongly flexed knees or elbows. The hand
has a pre-drawn closed fist, not articulated opening fingers. A positive
mesh-area check is not evidence of perfect anatomy. Professional artist
approval and studio-level animation remain unverified.

## Reproduce

Run from the repository root with Python/Pillow, optional NumPy mesh
support and FFmpeg, using fresh output paths:

```sh
python -m examples.brace_step build NEW_BRACE_STEP
python -m anime_engine validate NEW_BRACE_STEP/scene.json
python -m anime_engine rigcheck NEW_BRACE_STEP/scene.json
python -m anime_engine render-project NEW_BRACE_STEP/project.json --out BRACE_STEP.mp4 --cache-mib 0
python -m anime_engine verify-project NEW_BRACE_STEP/project.json BRACE_STEP.mp4
python -m unittest discover -s tests -p test_brace_step.py -v
```

The new `brace-step-report.json` contains the measured native registration,
mesh, support and sample pixel checks. The original source provenance is
in `docs/RELAYLIGHT.md`; no new asset file is added by this exercise.

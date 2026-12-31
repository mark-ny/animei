# Refined courier placement and retreat

This revises the original five-second silent placement exercise with
artist-authored physical timing and pose choices, not a new crop or
new character. All PNG source bytes, camera tracks, frame clock,
capsule seating point, seat frame 48 and release frame 57 remain
unchanged. The original source and previous action are preserved.

## Reproduce from local published source

Use fresh directories and the original native source generators:

```sh
python -m examples.courier_pickup_demo /tmp/balance-pickup
python -m examples.courier_refinement_demo /tmp/balance-pickup/courier-scene.json /tmp/balance-refined
python -m examples.courier_identity_reink /tmp/balance-refined/courier-refined-scene.json /tmp/balance-identity
python -m examples.courier_place_release_demo /tmp/balance-identity/courier-refined-scene.json /tmp/balance-before
python -m examples.courier_balanced_place_demo /tmp/balance-identity/courier-refined-scene.json /tmp/balance-after
python -m anime_engine rigcheck /tmp/balance-after/place-scene.json --step 1
python -m anime_engine render-project /tmp/balance-after/project.json --out /tmp/balance-after/balanced-place.mp4 --cache-mib 0
python -m anime_engine verify-project /tmp/balance-after/project.json /tmp/balance-after/balanced-place.mp4
```

Original registered scene coordinates and fixed limb pivots are
required; no independent hand crop or new contact offsets are
invented. The original scene and PNG assets are copied to a private
staging folder, validated, then atomically published to a fresh
local directory. The numeric recipe, compiled scene and report
remain inspectable and editable.

## Acting changes

- Instead of a deep squat, bring the pelvis forward to x585/y1140
  at the seated capsule; lean from the torso and keep the gaze
  tracking the object. The place-report.json includes both signed
  knee rotations and outward world-space elbow offsets per frame.
- The actual wrist/prop endpoint and orientation are independently
  FK-locked through frame 56. Keep the free elbow close to the
  body; maintain a small physical pause while the capsule is
  stationary, then open the hand and clear the handle.
- Hold the downward face bank through withdrawal; move the blink
  from seating to frame 64 so the placement remains visibly
  deliberate. Both blink and body/head exposures remain linked.
- Retreat with three shorter alternating steps, left 72–85,
  right 88–101, left 104–116; explicit root shifts and shadow
  motion support the staggered stance. At least one sole remains
  planted; no crossing or floating is intended.

The previous actual frame 48 had relative knee angles about
70.25°/73.78°, now 33.52°/38.10°. In the same frame the right
outward elbow offset decreases from 115.66 to 19.23 native px
and left from 166.45 to 97.65 px. Across frames 72–116 the
maximum sole separation falls from 380 to 290 px; average
separation drops from 305.22 to 222.11 px. These explicit
world-space geometry metrics describe the editing choice, not
a perceptual score or anatomical ground truth.

207 planted checks, 57 grip samples and 73 seated samples are
verified by the source report. Both visible source sole pins
and grip/handle contain real ink, and floor penetration remains
within the original 0.5 px boot tolerance. Original capsule
ink extends 1.5 px below the nominal ledge; the action adds
no greater penetration. Mesh checks cover all 120 rendered
frames. The shot is silent; no music, generated speech,
protected asset or service is involved.

This remains an authored stylized 2D limited-animation rig.
Shorter stance and more extended legs improve silhouette and
readability, but side-facing depth, fine hand articulation,
clothing dynamics and secondary movement are simplified.
The retreat resembles a stylized sideways step rather than a
fully animated perspective walk. Geometric validation does not
guarantee physical realism or studio-professional animation.

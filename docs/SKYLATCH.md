# Skylatch — an original airborne full-body acting study

A fictional courier prepares to cross a broken viaduct over a deep river.
She lowers her center of gravity, swings the arms and pushes from the
stone edge; the leading knee rises while the trailing leg extends, her
waist follows an airborne parabolic arc, and the scarf streams after the
body. The leading boot lands, the knees absorb the weight, the other foot
settles and takes one recovery step. She raises her gaze at the far side.
The camera travels continuously toward her new position and gently closes
in after the recovery.

This is deliberately different from the prior Rainlight identity and
largely static medium portraits. It uses original short swept hair, a
side-three-quarter adult profile, layered orange travel jacket, tapered
trousers, distinct boot heel/sole/toe shapes, and independently re-inked
open or curled hand silhouettes. The illustrated gorge includes painted
atmospheric ridges, filtered cloud/halo/fog washes, remote ruins, a broken
stone platform with independent foreground plants, and water flecks.
The color and silhouette favor warm character art against receding
blue-green scenery.

| Frame range | Acting beat |
| --- | --- |
| 0–17 | Weight loads into both planted soles in a deep crouch. |
| 18–23 | Arms begin to counter-swing and the torso drives upward. |
| 24–57 | Airborne travel; body follows a parabolic arc while the lead knee and trailing leg separate. |
| 58–65 | Front sole plants; knees bend to absorb the landing. |
| 66–82 | Both boots are grounded, torso slowly recovers. |
| 83–97 | Far boot leaves the platform and steps to the new stance, near boot stays planted. |
| 98–119 | Both soles down; gaze lifts and expression settles, camera gently pushes in. |

The native output is 1080×1920 at 24 fps, five seconds. Artwork is rasterized
from original authored paths at native pixels with default 2× supersampling,
not resized from a tiny sprite. Registered crop origins and independently
timed drawing exposures preserve the exact actual source pixels. The near
sleeve's distal overlap uses its real source alpha so it can cross the
torso. The scene includes 14 editable ordinary layers. Head expression
drawings, body part cels, camera and background remain separately editable.
No third-party art, model service, audio, private character or music is
required. Image generation was not available for this production, so the
scene is entirely local authored art.

## Reproduce

With Pillow and FFmpeg installed, run from the repository root. Use fresh
output paths:

```sh
python -m examples.skylatch build NEW_SKYLATCH
python -m anime_engine validate NEW_SKYLATCH/scene.json
python -m anime_engine render-project NEW_SKYLATCH/project.json --out SKYLATCH.mp4 --cache-mib 0
python -m anime_engine verify-project NEW_SKYLATCH/project.json SKYLATCH.mp4
python -m unittest discover -s tests -p test_skylatch.py -v
```

The build reports every integer-frame limb length, hand/wrist/torso
attachment, entire binary hand component connectivity, heel-to-toe
planted sole alpha coverage (52 longitudinal samples per planted frame),
support bounds, and selected native compositor alpha and frame hashes.
The tests independently check all relevant link distances, support,
airborne excursion, hand artwork pins, and expression artwork. Every
encoded frame must be decoded and visually reviewed separately from the
geometric checks.

This is still a limited-animation authored 2D path-cel study, not a
fully hand-drawn production feature. Cloth, fingers, body volume and
perspective are 2D artist-controlled approximations, not physically
solved deformable anatomy. The in-air torso arc is analytic but no
physical contact dynamics are simulated; camera drift, leg motion and
landing are intentionally authored. Drawings are held for 2–3 frames,
with deliberate anticipation/contact timings. Exact rig registration
doesn't certify art quality, absence of all anatomical collisions, or
human viewer approval.

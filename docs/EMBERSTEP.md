# Emberstep — original full-body lantern retrieval, shift and reaction

Emberstep is a silent, independently authored 6.5-second illustration and
acting study in Animei. It continues the fictional Rainlight lantern
attendant's identity by calling its exact original face, fringe, hair and
expression path recipes, not by recropping an earlier video. A dawn garden
with staggered architecture, village lights, irregular ridge planes,
receding paving, foreground vegetation and warm lamplight surrounds a
tailored coat and adult-proportioned full-body figure.

The action prioritizes a **grounded weight change and a visible result**,
not additional renderer features or an automatic studio-quality claim.
The character sees the lamp on the low plinth, bends through both knees
and tilts forward, closes the fingers over the brass handle, lifts and
recovers, transfers weight into the planted nearer leg, swings the
farther foot forward and settles into the new stance. The lantern
brightens, and a closer cut holds the warm reflected facial expression
and the actual still-held lamp. The separate cut is an authored camera
hold transition in the same editable scene, not a render-time video splice.

| Frame interval | Registered action |
| --- | --- |
| 0–17 | Quiet observation and leaning anticipation, both soles down. |
| 18–41 | Pelvis descends, both knees bend, the far arm counterbalances and the near hand reaches. |
| 42–48 | Closed hand grips the handle and the bottom leaves its stone support. |
| 49–84 | The keeper rises; the handle follows the same grip pin, and glass becomes luminous. |
| 85–90 | Weight shifts over the nearer foot before the recovery step. |
| 91–116 | Farther shoe lifts and has an authored pitch arc, then plants at its new location. |
| 117–121 | Both feet grounded, stance settles. |
| 122–155 | Closer framing, same artwork and continuous grip, reflected warmth and smile. |

The source rasterizes original vector contours directly at native pixels
on a 540×960 coordinate grid. Each of the seven authored body-part drawing layers (torso,
two legs, two sleeves, two hands) has scored held exposures. A separate
registered distal-forearm cutout uses the actual near-sleeve ink above the
torso while its proximal sleeve is under the coat, avoiding a pasted-on
shoulder cap and preserving the cuff. The native
source windows are independently clipped to bounding boxes, with matching
integer origin keys, transparent margins, and explicit pose coordinates.
The character has a 6–7 head body ratio; the shoes and sleeve cuff are
not floating joints. There are independently authored open and curled
hand silhouettes, fixed two-link thigh/shin and upper/lower arm lengths,
anatomically motivated rounded knee and sleeve curves, changing folds,
head tilt, asymmetric eye cels, separate light and jewelry artwork, and
a genuine warm-light transition. The farther shoe's pitch is authored,
not physics-simulated; the nearer shoe's sole remains planted across
the complete scene.

The achievement is an editable full-body narrative rather than a
studio-grade automatically drawn anime. The figure remains stylized,
drawings are on twos/threes rather than on every frame, and the limb
paths use a simple 2D two-link solution, no 3D anatomical/cloth simulation.
The close cut deliberately uses the same pose/project; details in the
earlier wide-scale jacket cels become softer as the camera magnifies them.
Registry pin checks do not guarantee full collision-free character
motion or artistic acceptance.

## Reproduce the native proof

From the repository root, using fresh output paths, Pillow and FFmpeg:

```sh
python -m examples.emberstep build NEW_EMBERSTEP
python -m anime_engine validate NEW_EMBERSTEP/scene.json
python -m anime_engine render-project NEW_EMBERSTEP/project.json --out EMBERSTEP.mp4 --cache-mib 0
python -m anime_engine verify-project NEW_EMBERSTEP/project.json EMBERSTEP.mp4
python -m examples.emberstep sheet EMBERSTEP.mp4 EMBERSTEP_BEATS.png
python -m examples.emberstep sheet EMBERSTEP.mp4 EMBERSTEP_ALL.png --all
python -m unittest discover -s tests -p test_emberstep.py -v
```

The portable ordinary scene and project JSON, per-layer transparent cels,
and registration audit `emberstep-report.json` are created in a new folder
with no overwrite. The audit checks four bone chains across all 156
integer positions, actual registered source opacity at sleeve overlaps,
shoulder/torso, wrist, knee and ankle pins, source sole ink while planted,
sampled projected sole pixels through the wide range, actual stone
support and independent projected lantern/hand alpha throughout the hold.
It also captures real composited native beat hashes, and the sheet command
fully decodes and hashes every encoded RGB frame.

No audio, private brand character, external models, third-party
artwork or music are used. Human artist and actual target-device
acceptance remain unverified.

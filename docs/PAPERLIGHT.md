# Paperlight — a bilateral prop performance and motivated close insert

Paperlight is an original, silent six-second acting study in the Rainlight
keeper's established fictional character identity. A warm window overlooks
a misty lake in the early morning. The keeper raises and opens a partly folded
letter held in both hands, reveals a pressed plum sprig, and responds with
quiet recognition and relief. The narrative is carried by her changing
posture, actual paper deformation, visible bilateral grip and facial
reaction, not text or video-level overlays.

The three camera beats use one ordinary editable scene and exact matched
frame states at each cut:

| Frames | Action |
|---|---|
| 0–25 | A quiet lowered gaze and slight breath; folded letter held in both hands. |
| 26–43 | Shoulders lean and lift the letter in anticipation. |
| 44–75 | A matched-action close hands insert; the projected fold widens toward its flat state. |
| 76–90 | Open letter reveals the illustrated pressed flower, pinches remain fixed to the moving edges. |
| 91–143 | Return to a closer medium reaction. Torso and head recover separately, eye cels shift to relief and a smile, secondary hair and earring movement settle. |

All artwork is original source vector/gradient drawing inside the local
repository: the Rainlight coat and face recipes maintain identity, with
independently authored lake/window still, foreground tea cup, thick
curved sleeves, detailed bilateral finger/palm/thumbnail cels, and folded
paper/sprig. The shoulders, head, wrists, paper edges and forearms are
registered to a single authored pose per exposure. Each arm uses two
fixed-length links. Independent opaque thumb pads overlay the paper,
while the other fingers lie behind it. Each sleeve is continuous authored ink, with a rounded shoulder crown,
curved bend, independent tapered fabric light and elbow folds, rather than
separate joint sprites. This makes the hand-to-paper story independently inspectable in
the native layered scene. Body motion, eye cels, earring and lock motion
use independent controls. The medium framing intentionally emphasizes
hand action and eyes rather than full-body locomotion.

This is stylized limited 2D animation, not automatic professional
anatomy, cloth simulation or studio-grade generative artwork. The letter
fold is an authored two-dimensional projected depth cue, not a 3D
simulation. The full-body lower legs are outside this frame. Native
artwork is sampled into held poses based on action speed; expressive
motion and projection use actual frame states, not a physical hand
mesh. No external art, audio, models or private brand character is used.

## Reproduce

From the repository root, with Pillow and FFmpeg and fresh output paths:

```sh
python -m examples.paperlight build NEW_PAPERLIGHT
python -m anime_engine validate NEW_PAPERLIGHT/scene.json
python -m anime_engine render-project NEW_PAPERLIGHT/project.json --out PAPERLIGHT.mp4 --cache-mib 0
python -m anime_engine verify-project NEW_PAPERLIGHT/project.json PAPERLIGHT.mp4
python -m examples.paperlight sheet PAPERLIGHT.mp4 PAPERLIGHT_BEATS.png
python -m examples.paperlight sheet PAPERLIGHT.mp4 PAPERLIGHT_ALL.png --all
python -m unittest discover -s tests -p test_paperlight.py -v
```

The report includes all integer-frame arm link lengths and source
attachment alpha at both wrist, grip and paper points; selected actual
native compositor alpha for both pinch and wrist points, with camera crop checks; and native frame hashes.
The sheet command fully decodes and hashes every RGB output frame,
with a full-frame grid to inspect continuity and the matched-action cuts.
This verifies authored registration and reproducible output; it cannot
certify artistic quality or anatomical collision freedom. Real artist,
browser/stylus and target-device acceptance remain unverified.

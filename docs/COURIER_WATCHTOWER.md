# Watchtower: a contact-driven, three-shot silent acting study

This standalone original scene is 4 seconds, 96 frames, 1080×1920 at 24 fps.
It demonstrates a readable miniature story assembled from editable art rather
than a single posed sprite. It needs only the published Python source and the
normal local renderer; it does not read a previous render, private asset,
reference video or recording, and does not request a remote model.

| Project frames | Shot and deliberate action |
| --- | --- |
| 0–23 | Tight portrait: the original courier concentrates, blinks, and leans toward a decision. The cool window and distant mountain ridges establish the watchtower. |
| 24–59 | Oblique insert: an individually inked hand approaches the brass pushbutton, makes contact, depresses it, then pulls away. A pilot lamp and engraved path illuminate after pressure, while the hand reflection is clipped to its actual cel. |
| 60–95 | Return portrait: warm architectural reflection and registered rim light lead into a separately drawn lifted contour, wider eye, blink and settled recognition. |

The watchtower location, brass and enamel instrument, cuff and hand are
original path-drawn layers. The courier preserves the previously authored
side-profile identity and its neck registration; there is additional
independent concentrated facial ink. The three index-finger shapes are
separately authored at a common pad/wrist registration, not a single image
stretched between endpoints. Source images are separately editable. The
approach and release use authored paths, while the two independent button and
hand transforms intentionally share the same native contact pin on the 16
frames 9–24 of the insert. The button's 14-pixel motion is a stylized press
into the slanted panel, not a force simulation or generic hand tracker.
A real shared control registration does not by itself prove anatomical quality.

## Generate, inspect and export

From the local source checkout, with a **new** output folder and files:

```sh
python -m examples.courier_watchtower build NEW_WATCHTOWER
python -m anime_engine render-project NEW_WATCHTOWER/project.json --out WATCHTOWER.mp4 --cache-mib 0
python -m anime_engine verify-project NEW_WATCHTOWER/project.json WATCHTOWER.mp4
python -m examples.courier_watchtower sheet WATCHTOWER.mp4 WATCHTOWER_FRAMES.png
```

`NEW_WATCHTOWER/project.json` references two registered portrait scenes and a
separate local instrument scene. The native PNGs and JSONs are generated
locally. `watchtower-report.json` captures actual native sampled frame hashes,
face support, neck registration, changed hand contour pixel counts, and every
contact-frame pin check. `sheet` decodes all 96 frames, samples 19 actual
RGB24 frames and writes a new visual-review sheet plus hashes. It does not
claim subjective quality from file validity. Use the regular scene preview
and guarded artist tools to inspect exact selected cels at the contact and
reaction, or to change a drawing locally without overwriting the source.

The example is deliberately silent and limited, stylized 2D animation. The
precise press and timed light read as an action, but the face has held drawn
shapes, the scenery and clothing are illustrative rather than photoreal, no
human-speech lip sync is demonstrated here, and the result is not a substitute
for a finished professional anime studio or a human artist's judgment.

# Windcatch: ballistic action, responsive body weight and visible hand contact

The original courier catches a loose dispatch tube in a windy overlook at
sunset. This is an unbroken 4-second silent action study, 96 frames at
1080×1920 / 24 fps. It uses the published neutral registered character
and original native local code-authored art, not external assets or
generated footage. Distinct new artwork includes the layered mountain
overlook, wind streaks, satin-metal dispatch ring and tube, an independently
inked curling-hand in-between, and a restrained relief expression.

| Project time | Acting beat |
| --- | --- |
| Frames 0–9 | Eyes and head anticipate the loose object; the right foot begins a balancing step. |
| 10–19 | The hand reaches and opens; the dispatch enters from screen right. The foot plants before contact. |
| 20–23 | Open fingers approach, then the newly drawn curling cel closes toward the incoming ring. |
| Frame 24 | The free object's real grip pin meets the right hand and the closed pinch cel. |
| 25–44 | The pelvis lowers and transfers weight, both feet anchored; the arm yields with the incoming dispatch, then rebounds. |
| 45–65 | The courier steadies the object and inspects its condition; a new relaxed expression replaces the tense pose. |
| 66–95 | A smaller recovery step, held prop, blink and settled posture. |

The dispatch control is explicitly independent of the body until catch.
At integer frame f its incoming pin follows

    x = catch_x - 17 * (f - 24)
    y = catch_y + 13 * (f - 24) + 0.35 * (f - 24)^2

and its rotation evolves toward the catch angle. Units are native pixels
and frames; this is an authored illustrative ballistic trajectory, not
real-world calibrated simulation. The endpoint comes from the actual
compiled hand world matrix. Position and angle coincide exactly at catch.
The post-catch tube track rides the authored hand motion; the body
absorbs the impact, not an invisible prop constraint translating the
character. The local drawing has a solid central handle bar inside its
open ring. This is a rigid, registered handoff with a deliberate angular
offset; the velocity may change at contact.

## Reproduce from known published original source

All output paths must be new.

```sh
python -m examples.courier_windcatch build NEW_WINDCATCH
python -m anime_engine rigcheck NEW_WINDCATCH/scene.json --step 1
python -m anime_engine render-project NEW_WINDCATCH/project.json --out WINDCATCH.mp4 --cache-mib 0
python -m anime_engine verify-project NEW_WINDCATCH/project.json WINDCATCH.mp4
python -m examples.courier_windcatch sheet WINDCATCH.mp4 WINDCATCH_FRAMES.png
```

The build recreates the original neutral wide registered courier artwork
through the published pickup, refinement and identity-reink generators
in separate processes. Artists with that neutral source can instead
select `from-rig ORIGINAL_IDENTITY/courier-refined-scene.json NEW_WINDCATCH`.
The resulting `base.json` includes editable props, stage and camera tracks;
`acting.json` retains explicit pose, two staggered planted gait steps,
authored body and expression curves; `scene.json` is the resolved native
rig. The independent handoff trajectory can be regenerated after
changing the recipe with the original generator. If manually changing
the baked hand track afterward, recheck the dispatch's grip registration.
No private asset or finished media is required by the source repository.

## Verification

- At every frame boundary including the endpoint, evaluate all
  weighted-mesh triangle orientations, all declared planted sole pins,
  boot ink clearance relative to the floor, and connected artist joints.
  Test the whole shot including the actual recovery stance.
- Independently evaluate all 25 free-flight position samples, check
  constant horizontal travel and constant downward acceleration.
  Evaluate all 73 held grip positions and angles, including the terminal
  boundary. Inspect the actual source grip pixels: both the hand and
  tube must contain solid visible ink.
- Confirm actual native alpha rendering of the hand and prop on
  representative approach/contact/hold frames. There is no hand/prop
  opaque overlap through the early reach at frame 19; approach starts
  visually overlapping before exact pin lock at frame 24 as the fingers
  close. From catch onward both rendered layers cover the registered
  pin in the projected camera image. This detects a false grip on a
  transparent handle or misregistered pose, not full physical collision
  or finger penetration.
- The build report records sample hashes of native composed RGBA frames,
  peak lift, boot floor clearance, all contact checks and source ink
  alphas. The sheet command independently decodes exactly 96 native
  RGB24 frames and samples actual encoded frames, not storyboard images.
- The four separate wide hand exposures are editable; the two-frame
  curling drawing is not a raster crossfade or generated interpolation.

This remains stylized puppet-based limited 2D acting with a simple
illustrative flight and impact, rather than hand-drawn full animation,
new anatomical skinning or physically simulated cloth. The proof shows
a narrative reach/catch/recoil/recovery without a cut hiding the grip,
not a guarantee of professional studio quality. It is silent; no
music or narration was sought or produced.

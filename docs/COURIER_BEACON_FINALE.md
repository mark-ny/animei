# Observatory beacon: a motivated ending to the courier story

The previous original signal cutaway gives the capsule a visible response,
but ends on the courier's close-up smile. This alternate edit completes
the physical action and gives the light a visible purpose in the
established environment. The capsule's diamond and its plinth stay lit.
The original observatory's incised vertical stone diamonds relay from
low to high before the existing keystone star glows. The wide return
provides the spatial answer to the capsule and reaction inserts, rather
than ending with an unrelated visual effect.

The seven-shot, silent native project retains the previous six shots
and their entire timeline unchanged. One additional 54-frame wide shot
makes a 300-frame story (12.5 seconds at 24 fps, 1080 × 1920).

| Project frames | Original or new beat |
|---|---|
| 0–125 | Existing placement, seat/release and planted retreat |
| 126–161 | Existing checking glance |
| 162–185 | Existing capsule signal close insert |
| 186–245 | Existing relieved close reaction |
| 246–299 | New planted wide reveal, lifted glance and illuminated arch |

The ending's initial face uses the previous terminal smile's actual
registered eye, eyebrow and mouth cels mapped to the original wide
head. A new artist-authored upper-gaze eye drawing and lifted brow
follow the rising signal while retaining the same mouth. Head tilt is
keyed and eased, with the stance, foot pins, original prop transform,
skin bind matrices and remaining artwork unchanged. The slight shared
camera widen preserves space.

The six pairs of glowing upright inlays use the exact authored stone
diamond positions of the architecture already present in the stage.
Separated warm masks follow the original stone and exclude green leaf
occlusion and the transparent aperture. The lit keystone is a separate
registered inset, and the small capsule glyph follows the original
parent control. The effect is editable 2D colored light, not a
simulation of physical propagation or automatic direction of a gaze.
The sequence is restrained limited animation, not studio-grade
character acting, generative animation or a professional-quality
certification.

## Build and review locally

```sh
python -m examples.courier_beacon_finale build NEW_STORY
python -m anime_engine render-project NEW_STORY/project.json --out NEW_STORY.mp4 --cache-mib 0
python -m anime_engine verify-project NEW_STORY/project.json NEW_STORY.mp4
python -m examples.courier_beacon_finale sheet NEW_STORY.mp4 NEW_STORY_FRAMES.png
```

Alternatively assemble from the explicit previous locally generated v0.45 signal
story, with the complete six-shot source closure:

```sh
python -m examples.courier_beacon_finale assemble PREVIOUS_STORY/project.json NEW_STORY
```

This makes an independent new project directory and never overwrites
the previous sources. The build checks sample native frame identity
across all earlier shots, original rest-matrix identity, and the
terminal character/prop transforms throughout the finale. The sheet
command independently decodes the complete MP4 and captures twelve
selected actual native frame images at the final cut and the light
beats. Inspect these and the real rendered motion when assessing the
artistic result. No sound is included in this example.

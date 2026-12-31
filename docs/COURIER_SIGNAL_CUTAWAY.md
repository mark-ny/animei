# Motivated reaction cutaway and reflected light

The original v0.44 placement sequence has a resolved hand release and
continuous body retreat, but the close reaction leaves the cause of
the courier's relief offscreen. This alternate source-only edit gives
the audience a visible narrative beat: the courier looks down-right,
the seated capsule responds with a restrained golden light, and the
return to the face completes the original blink, softened mouth and
smile.

The 24-frame cutaway inherits the actual detailed original capsule,
registered plinth, background and seated-light matte. Its original
terminal capsule pin is held with no translation or rotation: the
hand, sleeve and torso are intentionally absent. Light is authored as
a separate registered mask clipped to the existing diamond glyph and
the stage matte is separately keyed. A small camera push keeps the
object readable. On the return shot a separately editable amber
reflection follows each existing held head drawing. The source head,
facial cels, head and body transformations and camera remain
unchanged; the mask is clipped to lower-right skin and painted under
the eyes, brows and mouth. This is hand-authored graphic light, not
an automatic physics simulation or relighting system.

| Project frames | Shot |
|---|---|
| 0–43 | Original wide setup |
| 44–71 | Original native seat/release insert |
| 72–125 | Original retreat and planted settle |
| 126–161 | Original checking glance |
| 162–185 | Authored seated capsule light response |
| 186–245 | Original close relief with subtle reflected warmth |

The 10.25-second silent project is native 1080×1920 at 24 fps.
The original 96 close-reaction frames are retained in their exact
original order, with 24 new frames interposed between local frames 35
and 36. The cutaway reveals what the character sees rather than
interrupting the existing hand action or substituting an unexplained
transition effect. The earlier four shot ranges and actual art
remain exact. The printed source report verifies eleven actual
unchanged native renders, all 24 seated-prop transforms and the
numerical original rig/camera/opacity controls of all 96 close frames.
It also verifies actual visible signal and reflection pixels.
The complete native encoded MP4 and independently decoded selected
frames require visual judgment: this remains limited stylized 2D
animation, not a finished studio-grade film.

## Build/review entirely locally

```sh
python -m examples.courier_signal_cutaway build NEW_STORY
python -m anime_engine render-project NEW_STORY/project.json --out NEW_STORY.mp4 --cache-mib 0
python -m anime_engine verify-project NEW_STORY/project.json NEW_STORY.mp4
python -m examples.courier_signal_cutaway sheet NEW_STORY.mp4 NEW_STORY_FRAMES.png
```

Alternatively, explicitly name the previous locally generated v0.44
story's project and a fresh output directory:

```sh
python -m examples.courier_signal_cutaway assemble OLD_STORY/project.json NEW_STORY
```

No original files are overwritten. The new story consists entirely of
source-derived, editable ordinary JSON scenes and PNG cels; the
assembled project and rendered video remain local artifacts.

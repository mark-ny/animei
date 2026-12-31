# From fragile hand contact to a coherent reaction

The original close release and separate close reaction can now be played
in one continuous, silent 9.25-second film. The capsule stays seated.
The courier finishes the retreat, looks down-right toward the capsule,
then experiences a restrained relief. These are exact original editable
2D cel layers and rig controls; no additional generative service,
new voice, music or external assets.

Reviewing the preceding native frames revealed two continuity issues:
the original five-second wide cut ended **one rendered frame before
the authored terminal stance**, and its upright drawing already wore
a smile before the independently authored checking close began with
pressed lips. The revised scene keeps the wide body, prop controls,
camera, depth and earlier facial cels through frame 95. At frame 96,
when the upright head drawing first appears, the actual close
front-check eyes/brows/mouth are composited at their published native
registered positions and mapped to the wide 0.315× identity transform.
All mapped facial alpha remains inside the original wide head. Only
the face cel changes; the original upright drawing is retained as an
unreferenced source file for review.

The terminal body pose at frame 120 becomes a real held six-frame
settle interval (frames 120–125), not a duplicated mid-step frame.
All non-head transform and opacity tracks remain at their authored
terminal values. The head alone starts a subtle directed tilt toward
the seated capsule and ends on an exact matched outgoing/incoming
rotation at the cut. The crop change is motivated by the glance,
while the original native close reaction then unfolds without
inventing a second prop or reversing the action.

| Project frames | Scene |
|---|---|
| 0–43 | Original wide setup |
| 44–71 | Re-inked close seat and v0.43 authored release timing |
| 72–95 | Original wide retreat and anticipation |
| 96–119 | Matched checking face while the retreat concludes |
| 120–125 | Actual terminal settle and slight head tilt |
| 126–221 | Close reaction, down-right offscreen capsule, then relief |

## Rebuild entirely from published source

```sh
python -m examples.courier_placement_reaction_story build NEW_STORY
python -m anime_engine render-project NEW_STORY/project.json --out NEW_STORY.mp4 --cache-mib 0
python -m anime_engine verify-project NEW_STORY/project.json NEW_STORY.mp4
python -m examples.courier_placement_reaction_story sheet NEW_STORY.mp4 NEW_STORY_FRAMES.png
```

The build command regenerates the original pickup, identity,
placement/action, stage, native insert, release art and native reaction
recipes in separate local processes. Temporary intermediates are removed.
There is no reliance on pre-existing private artwork or clips.
Alternatively, pass explicit previously generated **v0.42** placement
release and **v0.43** reaction project files to `assemble`; the script
applies the three exact v0.43 held-cel intervals using the existing
guarded plan and apply workflow, then copies scene dependency snapshots
to fresh subdirectories and writes the final project. Originals are not
overwritten. The scene package plus JSON proof is editable; the separate
reaction recipe can still recreate its original ORA artist handoffs.

The full video is silently rendered at 1080×1920/24fps. The project has
222 frames and exact cuts at 44, 72 and 126. The generated source report
compares numerical transform and opacity tracks before the terminal
pose, verifies the fixed prop and limb transforms through the added
settle, projects the capsule outside the close composition, checks
exact matched head angle at the new cut, and tests five real unchanged
wide render samples for pixel equality. The sheet independently fully
decodes the resulting video and records selected actual native RGB24
frame hashes. The supplied authored face crop/pin evidence and visual
sequence verify a specific coherent edit, not an automated anatomical,
eyeline-precision or studio-quality claim. The full clip and its cut
sequence still require artist judgment.

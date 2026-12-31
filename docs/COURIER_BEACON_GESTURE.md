# Original courier: a motivated recoil and reach toward the beacon

The original seven-shot beacon story showed the signal lighting the arch, but
the courier's whole body stayed fixed in its terminal stance. This alternate
same-length final shot replaces that hold with an explicitly authored
reaction. The body recoils in anticipation, shifts weight with both feet
grounded, and reaches toward the ascending inlays before relaxing into the
original terminal stance.

The camera, light relay, capsule seating, all six earlier shots, and total
300-frame/12.5-second native vertical story remain unchanged. The first six
and last four finale frames preserve the original rendered pose; the middle
44 frames introduce the reaction. This is manual limited 2D animation:
it is not automatic physical balance, anatomy, or studio-quality character
performance.

| Finale-local frame | Authored beat |
| --- | --- |
| 0–5 | Original held opening, face and seated capsule unchanged |
| 6–13 | Delayed torso/hip compression and opposite arm counterbalance |
| 14–20 | Hand begins to open as shoulder leads the forearm into its arc |
| 21–32 | Reach toward the ascending right-side inlays; eyes already lift |
| 33–39 | Small follow-through as engraved crest illuminates |
| 40–49 | Staggered withdrawal, part-open hand, body settles |
| 50–53 | Exact original relaxed end pose; light continues unchanged |

The 54-frame gesture uses the original registered articulated mesh and
original two shoe sole anchors. Fixed-pivot FK constraints bake the leg
rotations for the authored root motion; no foot slide or new bind matrices.
The right hand uses the existing rest and open cels plus a separately drawn,
registered half-open hand (native wrist, asymmetric curled digits,
independent ink and highlights) instead of borrowing the capsule pinch
pose. All assets and source files from the prior story are copied byte for
byte; the new finale lives beside the original in an independent directory.
The earlier shots still reference their exact original sources.

## Local proof

Build from the original source recipes, or assemble from the existing v0.46
beacon story if it is already available locally:

```sh
python -m examples.courier_beacon_gesture build NEW_STORY
# Or:
python -m examples.courier_beacon_gesture assemble ORIGINAL_STORY/project.json NEW_STORY
python -m anime_engine render-project NEW_STORY/project.json --out NEW_STORY.mp4 --cache-mib 0
python -m anime_engine verify-project NEW_STORY/project.json NEW_STORY.mp4
```

A second project references exactly the revised 54-frame shot for faster
iterative review without altering the full story. Render and inspect the
actual native MP4, not an animation of its contact-sheet images:

```sh
python -m anime_engine render-project NEW_STORY/gesture-project.json --out GESTURE.mp4 --cache-mib 0
python -m anime_engine verify-project NEW_STORY/gesture-project.json GESTURE.mp4
python -m examples.courier_beacon_gesture sheet GESTURE.mp4 GESTURE_FRAMES.png
```

The assembly verifies source byte closure, unchanged cuts/clock, identical
sampled native RGBA across the original six shots and opening/settled final
poses, actual visible RGB differences in the gesture, preserved rig bind
matrices, unchanged camera and environment/relay/prop transforms, and
frame-by-frame foot/contact and limb continuity. The sheet independently
decodes the complete native 54-frame video and records hashes of eleven
actual decoded sample frames. Evaluate silhouette and motion quality
yourself: exact contact and encoded video do not certify artistry.

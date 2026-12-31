# Original courier: set down, release, retreat

The five-second, 24 fps native 1080×1920 original action is a silent,
single-shot, limited-animation follow-on to the courier retrieval. The
courier considers a held capsule, changes gaze and shifts weight, bends
and deliberately seats it on the stone ledge, opens the gripping hand,
withdraws, then steps backward left followed by right. A restrained
camera push/pull keeps the floor, hand and prop visible. No prior
video is reversed or reused; the artist wrote new timing and paths
against established, independently drawn original artwork.

Reproduce from local source, with Python, Pillow, NumPy and FFmpeg:

```sh
python -m examples.courier_pickup_demo /tmp/courier-pickup
python -m examples.courier_refinement_demo /tmp/courier-pickup/courier-scene.json /tmp/courier-refined
python -m examples.courier_identity_reink /tmp/courier-refined/courier-refined-scene.json /tmp/courier-identity
python -m examples.courier_place_release_demo /tmp/courier-identity/courier-refined-scene.json /tmp/courier-place
python -m anime_engine rigcheck /tmp/courier-place/place-scene.json --step 1
python -m anime_engine render-project /tmp/courier-place/project.json --out /tmp/courier-place/place-release.mp4 --cache-mib 0
python -m anime_engine verify-project /tmp/courier-place/project.json /tmp/courier-place/place-release.mp4
```

Use fresh target directories. The source fixture is not mutated. The
action stages copies of the necessary local assets and validates the
result before atomic fresh publication. The scene, original authored
numeric recipe, linked pose bank exposures, and contact report remain
editable. The original native capsule/hand are full registered artwork;
no guessed cropped-space offset or raster resampling is introduced.

Frames 0–47 have the prop driven from the authored hand guide and
independently constrained by exact FK grip. Frame 48 seats the prop
at the authored ledge registration; the grip remains locked through
frame 56. At frame 57 the artist switches to the open hand cel and
withdraws; the capsule world matrix remains static. Foot targets
remain planted except left frames 74–88 and right frames 97–111.
Right/left soles contain actual visible alpha, and swing inks are
checked for floor depth. The original capsule bind ink extends 1.5
native px below the nominal ledge; the action allows no greater
penetration than that existing authored tolerance. This is an
artwork-based 2D contact check, not simulated physical collision.

Pilot preview showed near-crossing feet when the right foot stepped
first. The final left-first retreat preserves separation and clearer
silhouette. Existing head/torso/facial linked cels and two matching
sleeve paint variants maintain character identity. Current limitations:
stylized cutout animation, sparse pose redraws, flat stage, restrained
acting and a somewhat wide bent-knee stance in the lowering action.
Neither exact geometric constraints nor validated rendering establish
professional anime quality or physical realism. No speech, music,
external media or paid resources are used.

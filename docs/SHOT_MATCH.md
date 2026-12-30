# Artist review of a match cut and authored close-up insert

A cut from a medium character composition to an independently authored close
insert changes framing. The same physical prop, hand contact and wrist may
have different screen coordinates while still being coherently registered.
`anime_engine.shot_match` is an **artist visual overlay** for reviewing that
change: it evaluates the actual scene camera and rigid layer/control world
transforms at two selected frames, fits a positive-determinant similarity
between their projected landmarks, and displays the selected real frames.
It complements a project continuity checker (position/velocity at cut events),
not replaces it. It does not edit a project, infer contact, predict movement,
or require the same camera or body artwork at both frames.

## Corresponding points in each shot

Choose three or more distinct, non-collinear corresponding rigid landmarks,
for example a compass center, touching fingertip and wrist pivot. Each point
is expressed in the relevant registered artwork's local canvas coordinate
system, **not guessed output screen pixels**. The tool projects the point
through its Scene world transform and actual camera. Specify the actual frame
you want to review in each source (frame indices are zero-based):

```json
{
  "version": 1,
  "outgoing": {"scene": "medium/setup-scene.json", "frame": 53},
  "incoming": {"scene": "insert/insert-scene.json", "frame": 0},
  "max_error_px": 2,
  "anchors": [
    {"id": "tip", "outgoing": {"layer": "right-hand", "point": [438, 493]},
     "incoming": {"layer": "hand-close-control", "point": [361.5, 462]}},
    {"id": "wrist", "outgoing": {"layer": "right-hand", "point": [435, 450]},
     "incoming": {"layer": "hand-close-control", "point": [216.4718588431, 503.5612592758]}},
    {"id": "compass-center", "outgoing": {"layer": "prop", "point": [520, 365]},
     "incoming": {"layer": "needle-control", "point": [400, 350]}}
  ]
}
```

Scene paths resolve relative to the review specification folder; only ordinary
local scenes are accepted. `inspect` calculates the screen scale change,
rotation/translation and per-point projected residual without a render. The
fit describes screen-space composition, not geometric equality in canonical
world space. `review` renders exactly the named source frame in each shot:

```sh
python -m anime_engine.shot_match inspect renders/discovery/setup-match.json
python -m anime_engine.shot_match review renders/discovery/setup-match.json --out renders/discovery/review-cut
```

Open `review-cut/match.png`: the two actual shot frames contain numbered mint
projected points; gold pinpoints overlay the fitted outgoing locations on the
incoming picture. `match.json` includes both source frames, local and projected
coordinates, fitted positions, scale/rotation/translation and max/RMS error.
A low error means the explicitly marked geometry is consistently composed;
it does not certify occlusion, anatomy, contact alpha, lighting or timing.
Review frame sequences and use the normal project continuity tool for event
boundary/velocity checks before publication.

## Reproduce the independently authored compass insert

The included original observatory explorer source supplies a medium close
scene and a separately authored enlarged insert. Rather than pitch a generic
zoom, the insert redraws a brass bezel, glass face, etched compass cardinal
markings, stand and work-mat foreground at close scale. A separate needle
control, glow and eastward directional highlight allow the animator to show a
specific payoff. The prior original continuous sleeve is re-rasterized at a
higher source texture resolution in the exact FK contact pose. The half-hand
is re-inked at close resolution using its original curve geometry with finer
knuckle/nail/shading details. A disconnected upper-arm sliver at the crop edge
is explicitly removed only after verifying a transparent separation row. The
retained foreground forearm and wrist stay connected. The new artwork's
actual fingertip alpha remains visible at the matching touch location.

```sh
python -m examples.compass_insert_demo renders/discovery-character
python -m anime_engine preview renders/discovery-character/insert-scene.json --out renders/compass-contact.png
```

The output contains `medium/explorer-scene.json` (prior original stage),
`medium/prop-active.png` (same registered alpha, eastward gold needle variant
for the return shot), and `insert-scene.json` plus the close-up PNG layers.
`contact-registration.json` documents the explicit canonical mapping:
scale `3.5`, translation `[-1420,-927.5]`, compass center `[400,350]`,
contact `[361.5,462]`, wrist `[216.471858843149,503.561259275778]`.
`needle-control` rotates the original north-facing pointer (e.g. +85 degrees
for eastward activation), `compass-glow` changes opacity, `direction-ray`
reveals the east indicator on the face, and the `hand-close-control` pivot
holds the mapped wrist. Medium and insert artwork sizes/frame rates match;
an animator may cut after the reach, reveal the directional change in insert,
then return to medium reaction with the active prop and bright glow. The
example generates a neutral contact fixture, not a pre-scripted final edit.

## Bounds and limitations

- Bounded JSON (1 MiB); 3–16 unique, non-collinear rigid corresponding points.
  Every projected landmark must remain on screen. Similarity fit scale range
  0.25–4 and max allowed residual 0–32 pixels (default 1.5). A mismatch fails
  closed; change correspondence or framing rather than loosening tolerance
  without visual review. Mesh-deformed artwork is intentionally not treated
  as affine; choose an associated rigid joint/prop control instead.
- Review uses normal validated Scene paths, one frame per shot and existing
  source/scene limits. Neither scene is modified, arbitrary external paths
  are rejected, and the optional PNG/JSON review is staged and atomically
  published in a new directory only (Linux no-replace rename). A match report
  is not a collision/visibility test or automatic camera planner. No network
  or external artwork fetch.
- All example artwork is locally drawn fictional character/prop material. The
  close-up is stylized illustration with deliberate framing and richer ink,
  not physically simulated glass, photorealism or full studio animation. The
  source is editable and reproducible; final action timing and continuity
  still require artist-directed animation and actual decoded review.

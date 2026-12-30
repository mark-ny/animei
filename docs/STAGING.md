# Stage a character with local depth layers, props and camera framing

An animated character does not need to remain on its original empty backdrop.
The **staging** helper adds an artist-directed environment, foreground, tangible
props and independent depth controls to an already validated Scene. It
preserves the original character artwork, controls, tracks, duration, FPS,
canvas and meshes. It does not model perspective in 3D, infer scene geometry,
generate illustrations or automatically create cinematic motion. The artist
supplies the actual composed layer artwork, draw order and camera intent.

## Define stage layers and depth groups

Draw environment and props as separate full-reference-canvas PNGs. A useful
stage has a distant background, midground architecture, reachable prop,
foreground occluder and, if motivated, a separately controllable light or glow.
Depth groups are ordinary null scene controls; group translation and scale
can be animated independently from the character. Give stage art explicit z
positions, which can be negative (behind the actor) or positive (foreground).
Layers within a group move together. Keep a prop and its glow/desk platform in
one depth group so contact remains spatially coherent.

```json
{
  "version": 1,
  "remove": ["background"],
  "groups": [{"id": "depth-far"}, {"id": "depth-prop"}, {"id": "depth-foreground"}],
  "layers": [
    {"id": "room", "asset": "room.png", "group": "depth-far", "z": -20},
    {"id": "prop-glow", "asset": "glow.png", "group": "depth-prop", "z": 7.6,
     "transform": {"opacity": 0.5}},
    {"id": "artifact", "asset": "artifact.png", "group": "depth-prop", "z": 7.8},
    {"id": "desk-lip", "asset": "desk.png", "group": "depth-foreground", "z": 20}
  ],
  "camera": {"transform": {"scale": 1.22, "x": -10, "y": 75}}
}
```

`remove` is optional and explicitly names independent artwork (e.g. old
background); it cannot remove controls, a mesh, or a referenced parent/matte/
bone. IDs cannot collide with existing rig nodes. Depth groups and stage
layers may have ordinary `transform` and `keyframes`. Camera is optional; if
provided it explicitly replaces the source camera transform/tracks in the
**new** staged scene, not the original rig. Keep the same canvas and use normal
camera coordinates. Animate shallow, authored relative motion in far/mid layers
for a parallax impression. Do not move a prop out of a locked actor's contact
unless you also retarget the action.

Compile alongside the source scene:

```sh
python -m anime_engine.staging renders/character/rig.json renders/character/stage.json --out renders/character/staged.json
python -m anime_engine preview renders/character/staged.json --out renders/staged-frame.png
```

The result is an ordinary validated Scene. Original character layer definitions
remain unchanged except explicitly removed artwork. Props are separate asset
layers; a contact motion or glow cue is authored separately by the animator.

## Reproduce the original twilight observatory shot

The example refines the existing original explorer's hair highlights, eyes,
cloth seam detail, hands and lighting with locally drawn PNGs. The same
weighted sleeve shape and pivots are retained. The alpha of each lit sprite is
preserved so its registration and mesh coverage do not change. A moonlit
arched window, distant mountain silhouettes, shelf and tools, perspective desk,
metallic compass relic, separate amber aura and foreground desk lip form
independent depth layers. The object remains visible to the right of the
character; medium camera framing and the foreground obscure unused lower
body. The retained source generation is in `source/` and new locally drawn
stage art is beside the source character-rig scene.

```sh
python -m examples.cinematic_explorer_demo renders/observatory
python -m anime_engine preview renders/observatory/explorer-scene.json --out renders/observatory-opening.png
```

The original prop's nominal center is `[520,365]`, supported by its stand on
the desk at around y435. The animator can stage a motivated look, reach and
light response, not a generic unrelated wave. It is still a stylized 2D
illustration: lighting is baked or a separate opacity-controlled glow layer,
not automatic physically rendered reflections. The source scene keeps the
prop in a separate depth group and z behind the sleeve/hand, while the desk
lip is foreground. Normal character artwork and articulated controls retain
their prior identities and registration.

## Limits and visual review

- Explicit bounded 1 MiB JSON; 1–16 depth groups, 1–32 stage artwork layers,
  at most 100 total scene nodes. Full-canvas ordinary local single-frame PNGs
  only (normal engine limits, 64 million cumulative stage pixel budget);
  no outside paths, symlinks, image scraping or external services. Stage
  images are decoded and validated, then the full output Scene is validated.
- Source scene, source asset versions and stage specification are checked;
  output is atomically a new JSON file beside the source rig only. No existing
  file is overwritten. Do not edit assets concurrently during compilation.
- A named depth group controls a 2D layer stack, not physically correct 3D
  depth. Artists must choose credible lighting, occlusion, composition, camera
  motion and gesture contact; actual scene motion and full decoded render need
  review. The original example demonstrates a deliberate stage and recognizable
  visual continuity, not a claim of automatic movie-studio-quality animation.

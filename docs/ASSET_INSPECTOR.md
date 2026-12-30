# Local registered asset inspector

Inspect a scene's **actual** artwork and selected frame before making a paint revision. The standalone command uses the existing scene renderer, exact registered ORA handoff, and safe local dependency snapshot. It is a static visual and machine-readable inspection package, not a desktop paint application or a creative quality decision.

```sh
python -m anime_engine.asset_inspector inspect scene.json inspector-output \
  --frame 12 --layer body-art --layer hand-art --layer sleeve-art \
  --anchors pins.json --handoff-layer body-art --handoff-layer hand-art
```

Choose 1–8 distinct drawable layer IDs and a valid zero-based frame. A selected drawable can be a static PNG/JPEG/WebP asset, a mouth-shape bank, or timed cels; the report identifies the actual active drawing/slot at the requested frame and inventories all selected drawings and their source hashes, dimensions and full alpha bounds (a cel slot index refers to its original source array). Cropped art and larger-than-canvas art are valid inspector inputs; neither is silently resized/re-registered for editable transfer. `--handoff` exports all selected layers, or repeat `--handoff-layer ID` to export an explicit subset; omit both to produce a read-only review. The ORA handoff retains the existing stricter requirement for full-canvas PNG artwork and exact per-pixel alpha.

Optional explicit pins, in the **active asset's local pixel coordinates**, not normalized coordinates or posed screen coordinates:

```json
{
  "version": 1,
  "anchors": [
    {"id": "grip", "layer": "hand-art", "point": [620, 1060]},
    {"id": "wrist", "layer": "hand-art", "point": [902, 1009]}
  ]
}
```

Coordinates must lie in the active asset. Each declared pin reports the sampled source alpha, minimum alpha of a full 3x3 source neighborhood where available, bind-scene position, rigid camera-projected screen position where applicable, and actual isolated posed pass alpha at the rounded projected pixel if inside the canvas. Weak/transparent or border pins are flagged **for artist review**, not rejected or scored; this is neither a physical contact solver nor automatic creative approval. Mesh anchors are bind-only because an arbitrary source point cannot be assumed to follow a rigid affine transform. Control pivots still show their real transformed positions. The isolated pass includes actual frame transforms, mesh, opacity and alpha-matte evaluation; one pass does not represent the full scene's overlap or blend interaction. A hidden matte-only source is exposed only on its own transparent inspection pass. The ordinary scene frame remains the authoritative full composite.

Output is a fresh local directory:

- `inspector.png`: bounded static sheet with the actual rendered frame, registered pin/pivot overlay, cropped active bind artwork and actual isolated posed pass per selected layer. Crop is for viewing only; source dimensions and full alpha boxes remain in the JSON. The source artwork is not modified.
- `inspector.json`: format `animei-asset-inspector-1`, relative scene name, exact per-dependency SHA-256s, canonical source revision digest, frame/canvas and camera, drawing identities/asset dimensions/alpha boxes, source and actual posed alpha checks, bind/posed world/screen transforms and control pivots, optional handoff paths, image SHA-256/dimensions, and record digest. This is static metadata, not executable UI. It includes fingerprints/names of declared dependencies.
- `handoff/artwork.ora` and `handoff/registration.json` only when explicitly requested. Keep the registration unchanged and open the ORA using an ORA-capable editor if desired.

Return art into a new independent revision with the existing tool:

```sh
python -m anime_engine.registered_ora revise scene.json inspector-output/handoff/registration.json edited.ora revised-scene
python -m anime_engine validate revised-scene/scene.json
python -m anime_engine.asset_inspector inspect revised-scene/scene.json revised-inspection \
  --frame 12 --layer body-art --layer hand-art --layer sleeve-art --anchors pins.json
```

The exact registered alpha-preserving workflow does not approve silhouette changes. Use the separate explicit geometry-revision workflow for those. Artist review of actual full frames remains necessary.

## Original lockbox example

Generate the independently authored native lockbox example from [LOCKBOX_INSERT.md](LOCKBOX_INSERT.md):

```sh
python -m examples.lockbox_insert_demo original-lockbox
```

Create `lockbox-pins.json`:

```json
{
  "version": 1,
  "anchors": [
    {"id": "case-support", "layer": "box-body", "point": [125, 1330]},
    {"id": "bezel-top", "layer": "dial-bezel", "point": [620, 976]},
    {"id": "bezel-right", "layer": "dial-bezel", "point": [704, 1060]},
    {"id": "rotor-center", "layer": "dial-art", "point": [620, 1060]},
    {"id": "grip-tip", "layer": "insert-hand-art", "point": [620, 1060]},
    {"id": "wrist", "layer": "insert-hand-art", "point": [902, 1009]},
    {"id": "support-grip", "layer": "support-hand-art", "point": [125, 1330]}
  ]
}
```

```sh
python -m anime_engine.asset_inspector inspect original-lockbox/lockbox-insert-scene.json lockbox-inspection \
  --frame 0 --layer box-body --layer dial-bezel --layer dial-art \
  --layer insert-hand-art --layer insert-sleeve-art --layer support-hand-art \
  --anchors lockbox-pins.json --handoff-layer box-body --handoff-layer dial-bezel --handoff-layer dial-art
```

The example inspects the oversized right sleeve without asking the ORA exporter to flatten/crop/resize it; three separate full-canvas prop paint layers are explicitly selected for editing. The authored local star engraving and metal-ink revision from the lockbox example can be done with the ORA layer edit helper (programmatic demonstration, not interactive editor usage):

```sh
python -c 'from examples.lockbox_insert_demo import _edit_ora; _edit_ora("lockbox-inspection/handoff/artwork.ora","lockbox-edited.ora",False)'
python -m anime_engine.registered_ora revise original-lockbox/lockbox-insert-scene.json lockbox-inspection/handoff/registration.json lockbox-edited.ora lockbox-revision
python -m anime_engine.asset_inspector inspect lockbox-revision/lockbox-insert-scene.json lockbox-reinspection \
  --frame 0 --layer box-body --layer dial-bezel --layer dial-art \
  --layer insert-hand-art --layer insert-sleeve-art --layer support-hand-art --anchors lockbox-pins.json
```

This retains the original source dependencies and all original alpha geometry, changes the registered prop paint only, and allows a real revised frame inspection. A weak pin on an outer bezel edge may have a solid central pixel but thinner supporting neighborhood; it is correctly shown as a warning rather than interpreted as a contact failure.

## Safety and limits

The inspector resolves only the declared, validated scene dependencies through existing bounded local snapshot tools, never enumerates arbitrary directories, follows a remote URL, executes source assets or uploads data. Symlink source files/dependencies and existing targets are rejected. Art is rendered from an exact temporary local snapshot and source/anchor bytes checked again before atomic no-replace publication. The snapshot is not published in the inspector output. No scene-source edits, automatic imports, executable HTML, or desktop UI actions occur. Registered ORA output is an explicit request for selected artwork.

Limits: 8 selected drawable layers, 32 distinct drawing identities (existing ORA selection limit), 32 explicit anchors, 64 KiB anchor request, 2 MiB report, 4 million sheet pixels plus the existing scene/dependency byte and decoded-pixel limits. The inspector generates an actual frame and at most one isolated pass per selected layer at a time. Atomic exclusive directory publication currently uses Linux's no-replace rename, like the existing registered ORA tool. Static PNG/JSON can be passed to the local workbench; they do not execute scripts or launch online services.

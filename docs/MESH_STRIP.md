# Author a continuous deformable sleeve or limb strip

An articulated character built from rigid upper/forearm PNGs can show hard
overlap seams at the elbow, even when the joint pivots are aligned. A continuous
inked sleeve or narrow limb drawing can instead use Animei's existing weighted
mesh renderer. The **mesh strip authoring helper** converts artist-chosen
cross-sections into a triangulated, weighted ribbon, validates its real bind
raster and sampled bend poses, and attaches it to one ordinary scene asset.
It does not install external tools, train a model or guess anatomy.

Use it on the CPU with the engine's optional NumPy mesh-rendering dependency.
The source asset needs a full-canvas registered transparent PNG and a neutral
rig with ordinary null controls already placed at the desired joints. Draw the
continuous artwork manually (no overlapping elbow sprite seam), leave enough
artwork around pivots, and keep neighboring shoulder/elbow/wrist controls in
registered identity bind coordinates. The existing rig and registration tools
can prepare those inputs.

## Specify cross-sections

Create a JSON strip definition alongside your working scene, explicitly naming
the single asset layer to deform. Each cross-section spans the artwork from
left to right in neutral texture pixel-edge coordinates; keep section direction
consistent along the limb. The `weights` are distributed across all generated
vertices in that section. Include extra sections across bends and blend neighboring
bone contributions over a sufficiently wide region rather than switching them
abruptly at the joint.

```json
{
  "version": 1,
  "layer": "sleeve-art",
  "columns": 5,
  "sections": [
    {"left": [18, 3], "right": [46, 3], "weights": {"upper": 1}},
    {"left": [18, 16], "right": [46, 16], "weights": {"upper": 1}},
    {"left": [18, 32], "right": [46, 32], "weights": {"upper": 0.5, "lower": 0.5}},
    {"left": [18, 48], "right": [46, 48], "weights": {"lower": 1}},
    {"left": [18, 60], "right": [46, 60], "weights": {"lower": 1}}
  ],
  "anchors": [
    {"id": "elbow", "section": 2, "column": 2, "control": "lower", "point": [32, 32]}
  ],
  "test_poses": [
    {"upper": -30, "lower": -45},
    {"upper": 20, "lower": 45}
  ]
}
```

`section` and `column` are zero-based, measured from the first section and
leftmost generated vertex. A declared anchor must land on the exact generated
neutral mesh vertex and its control pivot. Its predicted position is compared
against the control pivot at every sampled rotation pose. Artist-specified
`test_poses` set null-control local rotations in degrees; they do not modify the
rig's source keyframes. Weight maps contain 1–4 existing null control IDs and
must sum to one. Each section gets 2–9 columns and alternate triangulation is
used in the connecting quads. Degenerate or reversed-winding source triangles
are rejected.

## Build, inspect and animate the original explorer

Cycle13's original explorer keeps exactly the preceding character's shared
head/face, body, hand drawings and shoulder/elbow/wrist controls. The example
redraws a single continuous teal sleeve with a subtle elbow crease, uninterrupted
highlight and cuff. A gentle rest centerline, eleven cross-sections and five
columns give 55 vertices and 80 triangles. The weights gradually transition
from torso to upper-arm at the shoulder and from upper-arm to lower-arm across
the elbow. The distal cuff follows the forearm while the wrist/hand remains an
independent pose control.

```sh
python -m examples.deformable_explorer_demo renders/deformable-explorer
python -m anime_engine preview renders/deformable-explorer/explorer-scene.json --out renders/explorer-rest.png
python -m anime_engine rigcheck renders/deformable-explorer/explorer-scene.json
```

The example retains the original generated rigid source (`rigid-source.json`)
and the unmeshed continuous sleeve scene (`sleeve-neutral.json`). It creates
`mesh-strip.json`, then calls the real strip compiler to export a new weighted
`explorer-scene.json` with `mesh-report.json`. To revise the weights, widths or
pose tests, copy the specification to a new file and run:

```sh
python -m anime_engine.mesh_strip renders/deformable-explorer/sleeve-neutral.json renders/deformable-explorer/mesh-strip.json --out renders/deformable-explorer/weighted-v2.json
```

The compiler validates the actual mesh using the ordinary Scene and mesh
rasterizer. The bind alpha of the actual raster over the full canvas must
match the source alpha within two 8-bit levels (numerical interpolation
rounding). It rejects incomplete visible artwork coverage, inverted/degenerate
sampled triangles and declared joint gap over 0.001 px. The JSON report gives
vertex and triangle count, tested pose count, minimum deformed/source triangle
area ratio, bind alpha difference, anchor checks and maximum anchor gap.
Animator test poses should include intended extreme and intermediate bends.
A small positive triangle area ratio near zero warns of strong compression,
even where the topology has not inverted.

Animate the ordinary parent-child controls on a new copy of the weighted
scene. Keep the mesh layer's transform unanimated (its bones drive it).
Run dense `rigcheck` across the actual final keyframed scene and render/verify
its entire motion. The original explorer's mouth A–H/X cels remain ordinary
authored shape drawings, not speech cues; use actual authorized recording and
real recognition for dialogue animation. The strip affects only the selected
sleeve artwork, not unrelated face/hand layers or audio.

## Limits and honest guarantees

- 2–64 cross-sections with 2–9 columns, up to 16 explicit anchors and 128
  sampled test rotation maps. Existing engine bounds on mesh arrays,
  artwork, assets and scenes remain in force. The compiled scene and strip
  JSON are bounded to 1 MiB. The input full-canvas sprite must have identity
  bind registration. The helper uses the same ordinary Scene local-asset
  validator, does no arbitrary scanning or network access, and preserves its
  source images and scene. It validates then atomically creates a **new** JSON
  beside the scene; no output overwrite. Do not concurrently modify inputs.
- Weight blending is piecewise-linear skinning. It reduces rigid seam and
  can create a plausible smooth sleeve bend, but can squash an extreme bend,
  reveal silhouette/texture stretching, or cause overlap with other parts.
  The source/sample triangle checks cannot guarantee all unsampled poses or
  detect arbitrary nonadjacent mesh self-intersection. Review the actual
  silhouette and cloth folds, rework the width/weight profile and redraw
  correction artwork where needed. This is a useful rigging primitive, not
  cloth physics, automatic anatomy or proof of professional studio quality.

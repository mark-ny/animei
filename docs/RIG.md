# Articulation and expression (v0.2)

Existing v1 scene documents still work; new optional keys extend the same schema.
No model or GPU required. For deformable meshes, install `pip install -e ".[mesh]"`.
Ordinary sprite/paint/voice operations do not import NumPy.

## Joints and target

A planar chain has an upper pivot, child lower pivot, and a target pivot sharing the upper's parent. Both bones and target use pivot [0,0]. The bone scale must remain 1 and lower joint must have constant transform x=upper_length,y=0. Their rotations are solved from the actual target position, and the reachable interval is clamped without stretching. A child at lower_length,0 follows the wrist. Bend -1 or +1 selects elbow direction.

```json
{
  "ik": [
    {"upper": "upper", "lower": "lower", "target": "reach", "upper_length": 85, "lower_length": 81, "bend": 1}
  ]
}
```

Attach sprites to joint pivots through parent IDs; this is useful for arms, fingers, legs and prop placement. Animate the target along an arc instead of dragging straight through the shoulder, which can cause inverted mesh triangles during a flex.

## Mesh and expression

A mesh layer must contain one asset. Vertices are source texture pixel-edge coordinates. Triangles reference three vertex indices; triangles must be nondegenerate. Weights are optional; without weights the mesh follows its own world transform. With weights, each vertex has 1–4 named joint contributions adding to one; base transforms define the bind pose, so pose keyframes and IK do not change the rest geometry. The mesh layer follows the bones and should not have transform keyframes of its own. Parent root motion remains inherited by the bones.

Illustration of a small mesh (use a finer grid around actual bends):

```json
{
  "id": "sleeve",
  "asset": "sleeve.png",
  "transform": {"x": 30, "y": 20},
  "mesh": {
    "vertices": [[0,0],[100,0],[0,30],[100,30]],
    "triangles": [[0,1,3],[0,3,2]],
    "weights": [{"upper":1},{"lower":1},{"upper":1},{"lower":1}]
  }
}
```

The renderer transforms each weighted vertex from its bind pose into the posed joint space. Rasterization maps pixels back to the original illustration with premultiplied bilinear sampling, clipping to the output region and avoiding double-paint along triangle edges. Inverted or degenerate triangles cause failure, not silently distorted art. Self-intersections between non-adjacent triangles are not automatically detected; visually inspect complex poses.

Morphs are per-vertex displacement arrays and independent timed strengths from 0 to 1. They work on unskinned face layers or combine with skinning. Example: a smile or eyebrow expression with controlled corner motion. Actual lip sync still supports the v0.1 nine mouth sprites, which are a separate layer; use morphs on cheeks/eyes/eyebrows as complementary animation. A morph isn't speech recognition or automatic character generation.

```json
"morphs": {"smile": [[-2,-1],[2,-1],[-2,1],[2,1]]},
"morph_keys": {"smile": [{"t":0,"value":0},{"t":1,"value":1,"ease":"smooth"}]}
```

## Proof and inspection

- `macro-anime pose scene.json --frame 10` prints world affine matrices and opacities.
- `macro-anime rigcheck scene.json` walks all frames and mesh triangles, reports foldover failures with exact frame/layer and target gap. Large checks can use --step, then inspect dense key intervals. This does not replace a full render or detect all overlap issues.
- `macro-anime render scene.json --out proof.mp4` runs geometry-aware rendering and full decode verification.
- The supplied five-second calibration character proves reaching, curved sleeve deformation, blink and smile morph. It is a deliberately simple original rig diagnostic, not completed high-end character animation.

For an existing OpenRaster artwork, `macro-anime ora-import character.ora --out imported` emits aligned transparent PNGs and layers.json. Supports normal alpha-over layers and fully opaque groups, respects hidden layers and offsets, rejects unsupported blending/group composition and archives exceeding safe budgets. Export layers with clear names, and separate eyes, eyebrows, jaw, hands, upper/lower arms and clothing. Do not recreate missing parts from private/protected art without authorization.

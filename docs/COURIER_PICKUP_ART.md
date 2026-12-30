# Original courier pick-up artwork and pose bank

A short grounded action requires registration and genuinely changed artist drawings, not a single frontal portrait translated across the frame. This original native example supplies a new adult courier identity: short swept dark hair, warm ochre scarf, weathered teal coat, leather messenger satchel, cargo trousers and practical boots, framed by a restrained dusk stone arch/street and a brass travel capsule on a stone step.

    python -m examples.courier_pickup_demo new-courier-source
    python -m anime_engine validate new-courier-source/courier-scene.json

The example rasterizes its authored contours and ink directly onto a native **1080 x 1920, 24 fps** canvas. No image from a third party, external model, private character artwork or scaled existing PNG is used. The head proportions are deliberately smaller than the earlier neutral explorer, via native vector-coordinate registration around the unchanged neck pin. Individual hair locks, visible ear, asymmetric eye directions, tapered jaw, restrained cel-shadow planes and separate scarf/satchel cloth details contribute an original adult courier silhouette. The upper shoulder-cap ink is repainted in body-matching cloth color to reduce a distracting black circular joint seam without changing its alpha support or existing mesh coverage.

This is an original stylized 2D cel illustration and technical animation source, not a claim of high-end studio anime or automated anatomy generation. Actual useful character staging, professionally hand-authored art and creative review remain necessary.

## Explicit native controls and contacts

The tested full-body hierarchy reuses the earlier original full-body rig geometry, with **new native artwork**:

- pelvis and torso [420,1120]; head/neck [420,680];
- near/right shoulder [560,754], elbow [638,920], wrist [650,1090];
- far/left shoulder [280,754], elbow [202,920], wrist [190,1090];
- left hip [336,1146], knee [328,1370], ankle [322,1604]; right hip [504,1146], knee [510,1370], ankle [530,1604];
- grounded flat sole pins left [310,1666] and right [550,1666];
- hand pinch [664,1155] bind; capsule handle grip [800,1260]; capsule control pivot [800,1316]; step surface y1350.

Both sleeve and trouser silhouettes use validated continuous weighted strip meshes, not layered elbow/knee rectangles. Joint coverage/bind alpha and sampled rotations are verified at generation. The left sleeve's mirrored mesh weights use independently inked far-side paths with a different palette. Final sampled motion still needs a dense actual rig check; the source's neutral/sample checks are not proof that arbitrary joint combinations cannot fold.

## Native pose and hand registry

The courier-model-sheet.json contains actual asset paths and verified alpha registration pins. Four full-canvas pose keys (upright, anticipate, bend, inspect) have independently authored torso, head and face parts. Switch those three registered drawing states together using the existing linked-cel workflow; the head and face geometry vary together rather than arbitrarily mixing face coordinates. Bend and inspect also include independent closed-eye facial cels. All states retain the shared body/neck/shoulder registration. The scarf and coat/satchel silhouette and folds change with the pose, while the weighted sleeves deform through actual joint transforms.

Hand drawings hand-rest, hand-open, and hand-pinch share the wrist and the pinch drawing carries the exact opaque grip point. Left-hand-rest has separate original far-side paths. Capsule-art is attached to its own root control and initially rests at the step; the actor can later mount this actual independent prop to the hand with the existing grip-mount/contact compiler. No automatic pickup animation is authored into the source fixture. The ground shadow is separately controllable, and the actor should align it with grounded support.

The generator emits courier-scene.json, separate source variants, actual native still previews, courier-model-sheet.json, and mesh-report.json. The three alternate courier-*-scene.json files are bind-pose review scenes referencing the same source art/rig (not motion clips); actual movement is composed separately by acting tooling. The output directory is new and atomically published only after all draws, registration pins, mesh checks, scene validation and actual frame renders finish; an existing target is not overwritten. No external tool/model/download is required.

An artist can use the existing [asset inspector](ASSET_INSPECTOR.md) and registered ORA workflow on selected full-canvas pose drawings for editable color/line work; changing silhouettes or attachment registration needs the explicit geometry revision workflow. Inspect actual crouch/contact and release/settle frames, not just asset thumbnails.

# Registered artwork editor handoff

The tool exports actual bind-space artwork rather than the posed render. In an OpenRaster-capable editor (for example Krita), each selected scene drawing is an editable paint layer; named identities remain stable when the editor changes ZIP member filenames or crops transparent canvas margins.

```sh
python -m anime_engine.registered_ora export scene.json handoff --layer head-art --layer eyes-art
# Open handoff/artwork.ora in your ORA editor; paint interior details, save as edited.ora.
python -m anime_engine.registered_ora revise scene.json handoff/registration.json edited.ora revision
python -m anime_engine validate revision/scene.json
```

Keep `registration.json` unchanged beside your editing project. It records the original scene, all validated dependencies, SHA-256s, the exact canvas and the layer/drawing slot IDs. A stale source or modified record refuses import. Source files must be ordinary local paths with no symlinks. There is no server, auto-install or upload. Do not use private assets without permission.

The initial workflow supports alpha-preserving ink, color and texture edits. Exact original alpha per pixel is mandatory; it protects rig mesh boundaries, anchors and hand contact. Normal opacity-one, ungrouped named layers are required. You can toggle visibility and change layer ordering in the editor; these are not transferred to scene depth or animation. The original scene's base z-order supplies the ORA preview order. Repeated cel references within a selected layer share one edit; an identical source referenced by an unselected layer remains unchanged. Mouth and timed cel variants have separate names with primary variant visible; no automatic inbetweening. All assets must be full-canvas PNGs; an editor may save a cropped image with an offset when its result remains inside the canvas. No flattening, resizing, alpha changes, filters requiring layer blending, or automatic artwork registration. For silhouette changes use explicit rig/mesh and registration tools instead.

Revision writes into a **new independent directory**. Original referenced files are copied byte-identically, changed drawings get distinct filenames, only selected slots are updated, original hierarchy/timing/mesh metadata stays intact. The output scene is validated before atomically publishing the new folder (Linux). The revision report records source hashes, changed drawings, and preservation of registered alpha. Source remains untouched. New output paths must not exist. The ORA and source bytes/pixels/member counts are bounded; no archive member is extracted to filesystem by its filename. A sidecar hash detects accidental corruption, not malicious signature forgery. No arbitrary file scanning or implementation of a desktop editor.

## Native explorer example

```sh
python -m examples.bilateral_explorer_demo new-native-folder
python -m examples.registered_ora_demo new-native-folder/bilateral-scene.json new-ink-proof
```

The bilateral original character example adds a mirrored weighted left sleeve and independently articulated hand with exact native pixel-edge reflection across x=540. The source right arm, identity, costume and stage are unchanged. It provides a fully articulated second hand for the separate contact workflow. The grip and both mirrored sleeve arms are authored from prior original neutral assets rather than an external model. The demo exports face, eyes and both registered grip drawings; applies reproducible ink details to head and two hands; imports into an independent scene and renders before/after at native 1080×1920. The edit is programmatically authored, not a claim of desktop Krita UI testing. Real visual art judgment and artist review remain necessary; this is not an automatic studio-grade character generator.

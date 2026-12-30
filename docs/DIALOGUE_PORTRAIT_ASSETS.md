# Native independently authored dialogue portrait and pose-specific phoneme bank

```sh
python -m examples.dialogue_portrait_assets native-dialogue
python -m anime_engine validate native-dialogue/dialogue-portrait-scene.json
python -m anime_engine validate native-dialogue/dialogue-front-scene.json
```

This example independently draws the same fictional original explorer (navy bob, gold pins and hoop, copper complexion, teal iris, teal jacket and travel strap) in two distinct medium-close head orientations: attentive right three-quarter and sincere near-frontal. Both heads share fixed neck pivot [540,1010] and actual full-canvas alpha attachment; the jaw, face geometry, hair masses, eye/brow placement, gaze and mouth placement are different authored paths. The desk/arched window/shelf depth and hand-held two-page map are original local drawings. No prior raster is upscaled or rotated into a different pose. Art is natively rasterized at 1080×1920 with antialiasing.

## Registered pose-specific articulation

`dialogue-model-sheet.json` contains source pivots, pose states, separate A–H/X mouth banks, fixed face crop geometry, hand drawing variants and map landmarks. Each pose has neutral/look-right/look-left/half/closed/wonder eyes, neutral/raised/concerned brows, the Rhubarb A–H/X categories and distinct facial paths. The actual crop rectangles are:

| Layer | Native crop [x0,y0,x1,y1] | Required source layer position |
|---|---|---|
| eyes-art | [330,525,790,690] | x330,y525 |
| brows-art | [330,470,790,575] | x330,y470 |
| mouth-art | [430,760,730,900] | x430,y760 |

All pose variants within a group have the exact same cropped dimensions and **retain native pixels**, not resized. Layer transforms restore the original bind-space registration. This limits decoded pixel usage while preserving full native resolution and separate independent pose-specific mouth artwork. Preserve these positions and the head hierarchy; do not swap a near-frontal mouth into an attentive head. The actor may use a separate shot trim per pose and real Rhubarb cues from authorized original audio; this source itself contains no recording or fake recognition. The phoneme A–H/X drawings are distinct original artwork categories, not linguistic accuracy claims.

Right arm has a weighted continuous sleeve with shoulder [710,1110], elbow [800,1290] and wrist [825,1470]. The strip is checked through actual bind raster alpha and sampled shoulder/elbow combinations; verify actual animation again for each frame. Right hand rest/half/open/point variants share the exact wrist; solid point tip [842,1564] is explicit. The map is mounted to the left hand with grip [365,1450] and painted red target [530,1360]. Left sleeve is a separate authored pose, not an independent weighted bending mesh; keep elbow/wrist local unless redrawing it. The actual hand tip, red map target, left grip and shoulder sleeve/wrist checks are physically supported by source alpha.

The examples save actual attentive and frontal open-mouth/native pose previews and a mesh report. The focused tests verify nine distinct, identically sized mouth crop drawings per pose; all facial drawn alpha stays inside the native head and crop rectangle, independently authored head silhouette change, shared head attachment and physical hand/map contact. This is intentionally stylized dialogue artwork with expressive eyes and independent phoneme cels, not a photoreal or automatically complete hand-drawn animation system.

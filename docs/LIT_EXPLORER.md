# Registered authored turn and directional lantern illumination

```sh
python -m examples.lit_explorer_demo native-lit-explorer
python -m anime_engine validate native-lit-explorer/lit-explorer-scene.json
python -m anime_engine validate native-lit-explorer/lit-progress-scene.json
```

The example preserves the original three-quarter explorer's navy bob, gold pins and hoop, teal eyes, complexion and travel outfit. It generates native 1080×1920 registered artwork directly from editable coordinates, then draws an original intermediate head silhouette and a new adjusted hand/sleeve pose. The intermediate head is inked with its own nose, chin, hair mass, eyelids, brows and mouth paths, not a rotated/downsampled PNG or a crossfade between two existing faces. The adjusted thumb roll and sleeve contour preserve the established wrist [770,1115] and actual grip [815,1035]. Keep elbow and wrist rotation fixed for this authored bent-sleeve insert. The previous sample remains untouched.

`lit-model-sheet.json` records all three pose banks, grip and control landmarks, light assets, gesture variants and engraved doorway reveal. Use the acting system's linked pose groups to switch head, facial cels and their corresponding light drawing together. Down, mid and up have separate eyes/brows/mouth files; each includes blink and reaction variants. The paired sleeve/hand and their light assets must also be switched together. This preserves attachment registration without guessing new anatomy.

The warm palette is artist-authored: amber diffuse light, pale gold edge reflections and cool original shadows. Separate light-only raster layers `face-light`, `cloth-light`, `sleeve-light`, and `hand-light` use the existing screen compositor and runtime alpha mattes on the corresponding artwork. They contain localized falloff and thinner reflected highlights, not a flat full-screen pulse; the matte clips the illumination to animated artwork, including the selected silhouette. A separate etched compass emblem in the observatory doorway, centered [846,696], is dim until `door-reveal` rises. The actual native `lit-progress-scene.json` applies a staged rise to the lantern, warm surface illumination and delayed door reveal; frames 0,24,48,72 are saved from the engine. Low/bright rendered stills isolate the light cue without changing pose or camera. `lit-mid-scene.json` demonstrates the complete linked intermediate state.

The generic Scene pixel budget means very large full-canvas pose banks can exceed the asset limit. Use shot-specific subsets of the selected drawing banks; do not silently drop lights or facial variants. The source fixtures use existing matte/blend implementation, not another renderer. This is deliberately stylized original illustration and designed light animation, not physically based ray tracing or automatic studio-grade animation.

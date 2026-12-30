# Architecture study, independent implementation and roadmap

## Source study

We inspected the public source architecture instead of trying to copy an entire desktop editor.

| Reference at inspected revision | Architectural observation | Animei implementation |
| --- | --- | --- |
| [KDE Krita, 1bc5dbbf](https://github.com/KDE/krita/tree/1bc5dbbfbd6d1eea0a3ec1ff52db8b97ca22999f/libs/image) — kis_paint_layer.h, kis_group_layer.h, kis_raster_keyframe_channel.h, kis_scalar_keyframe_channel.h, kis_keyframe_channel.h, kis_image_animation_interface.h | Layer content, keyframe channels and time-dependent projection are separate concepts. Raster frames and numeric properties behave differently. Background jobs invalidate cached frames. | Transparent layer assets, held cels, independently interpolated numeric tracks, deterministic frame evaluation and constrained asset cache. OpenRaster export is an interoperable file format, not a Krita-source derivative. |
| [Krita animation manual](https://docs.krita.org/en/user_manual/animation.html) | Onion skins and timeline help an artist compare poses. | Local onion-skin preview for one selected layer. |
| [Rhubarb Lip Sync, 9b9573cd](https://github.com/DanielSWolf/rhubarb-lip-sync/tree/9b9573cd21b253c9ba58739bbd1aa0b50b991bff/rhubarb/src) — recognition/Recognizer.h, core/Shape.h, animation/mouthAnimation.cpp, timingOptimization.cpp | The system distinguishes speech recognition, time intervals, visual shapes and timing optimization. | Interoperate with official tool through a local process, JSON cue reader, half-open interval selection and gap rest pose. We did not copy or reimplement the recognizer. |
| [Sculta](https://github.com/wrong-nebula/sculta) | A focused headless engine exposes a machine-readable workflow instead of reproducing a full desktop GUI. | Small CLI with validate, paint, preview, onion, lipsync, render. No GUI or full editor dependency. |

The observed Krita headers are GPL-2.0-or-later; the Rhubarb source is MIT with third-party notices. Animei independently implements generic rendering concepts in Python/Pillow. No Krita or Rhubarb code or binaries are vendored. See NOTICES.md. The adapter uses a locally installed Rhubarb binary only on the supplied audio.

## Modules

Version 0.2 adds independently written analytic 2-bone inverse kinematics, weighted triangular skin deformation using optional NumPy, keyed morphs and bounded OpenRaster import. These are CPU tools rather than a GUI or a generative system.

- **acting.py / contacts.py**: offline reusable poses, beat and secondary-motion compiler; frame-baked world-space IK endpoint contact constraints.
- **authoring.py**: validated rig templates from named aligned source layers.
- **rendering.py**: local bounded cache, profiler and verified streaming rendering.
- **core.py**: scene validation, bounded source loading, independent numeric channels, transformations, cel and mouth cue evaluation, parent hierarchy, clipped affine compositing.
- **rig.py**: inverse kinematics, bind/pose matrices, morphs and premultiplied CPU triangle rasterization.
- **ora.py**: bounded OpenRaster ingestion for compatible layers.
- **paint.py**: deterministic path flattening and antialiased primitives, transparent layers and OpenRaster export.
- **cli.py**: human/agent CLI, private local Rhubarb integration, layer onion skin, frame preview, streaming FFmpeg encoder and output verification.
- **examples/make_demo.py**: original code-generated fictional character with editable layers and poses.
- **tests**: boundary handling, interpolation, path confinement, parent validity, raster position, ORA and rendering integration.

Why Python first? Minimal implementation and dependency footprint, quick testing, portability and maintainability. It is not a single 1.7 MB binary; Pillow and FFmpeg are external dependencies. The video pipeline streams one rendered frame at a time rather than storing all frames. Native Rust or WASM acceleration is a later profiling-led step, not an unmeasured performance promise.

## Development roadmap

1. **0.1 alpha — this commit:** documented working local scene system, paint/export, animation and lip-sync CLI.
2. **0.2 art/acting and motion — implemented:** basic safe OpenRaster import, analytic two-bone reach, layer-based bone hierarchy, weighted skin deformation, keyed mesh morphs, pose/rig validation and 120-frame proof.
3. **0.3 acting, authoring and reliability — implemented:** tapered pressure ink, explicit named-layer rig template, reusable pose/beat compiler, additive secondary motion, optional bounded exact raster caching, deterministic profiling, encoder stall protection and decoded-frame checks.
4. **0.4 contact-aware production — implemented:** world-space IK endpoint locks, editable bounded paint-time clipping and brush smoothing, two-touch exact raster admission with measured HD behavior. Still pending: live deforming masks, contact-locked full walk cycles and foot orientation, general multi-bone IK, richer facial expressions and shot timing.
5. **0.5 precise contact and artwork — implemented:** timed scene-space paths for prop contacts, grip landmarks, editable foreground ordering and measured exact crop paths.
6. **0.6 facial authoring and audio timing — implemented:** discrete artist-named facial cel tracks, frame-baked blink/wink recipes and frame-authoritative AAC mux validation.
7. **0.7 project and mouth cue authoring — implemented:** editable frame-baked lip cels and bounded silent multi-shot project timelines with trim/reorder/save, one-scene cache and one-pass local export/verification. Speech recognition, audio mixing, cross-shot transitions and full studio art tooling remain pending.
8. **0.8 moving grips, master audio and project recovery — implemented:** prop-relative contact anchors, joint-angle bounds, single project-level PCM narration/audio with frame-matched output and independent immutable project checkpoints. No multi-track mixer or full artwork backups.
9. **0.9 grounded walk, portable bundles and two-shot dissolves — implemented:** authored stance/swing paths, secure validated project backup and restore, opt-in overlap with fixed audio timeline. Full artistic studio, audio mixer and terrain physics remain future work.
10. **0.10 performance cues, visual planning and bounded clip mix — implemented:** frame-anchored expression/pose timing, paginated actual-frame storyboard and review sidecar, local overlapping PCM clip timing and fades with exact backup dependencies. Full GUI and automatic acting are not implemented.
11. **0.11 exposure sheets and local lip-sync validation — implemented:** manual registered drawing/exposure editing, strict bounded local recognizer input/output, verified native HD benchmark and decoded frame timing. Real recognition calibration still requires Rhubarb installation and an authorized recording.
12. **0.12 artist lip review, registration and selective preview — implemented:** actual optional Rhubarb runtime test (synthetic speech, not human recognition accuracy), explicit artist corrections against baseline mouth-grid hash, similarity-based artist-landmark registration and selected-range local video/audio preview. Original source artwork and recognizer cues remain unchanged.
13. **0.13 dialogue beats, pose atlas and RGBA exchange — implemented:** sample-anchored artist-authored performance tied to the local WAV identity, reusable registered pose libraries, selective verified lossless transparent PNG export for compositors. Synthetic speech and held-pose proof do not establish production animation quality.
14. **0.14 connected art and acting, alpha compositing — implemented:** artist-registered articulated parts and variants, mathematically bounded motion arcs baked to integer-frame keys, opt-in alpha-correct project dissolves. Integrated original explorer animation and HD alpha proof verify engineering behavior; no automatic anatomy or studio-quality claim.
15. **0.15 deformable art, dialogue arcs and live matte clips — implemented:** connected artist-authored weighted mesh sections with sampled foldover checks, dialogue-relative motion knots with bounded interpolation, opt-in animated alpha mattes. Original dialogue proof is a stylized rig, not studio-grade or automatic anatomy.
16. **0.16 cinematic staging, camera framing and lighting — implemented:** independently authored depth-layer staging, sample-verified focal camera framing with coverage checks, alpha-correct opt-in artist blend modes. Original observatory discovery scene verifies an authored prop interaction; not automated cinematography or studio-grade art.
17. **0.17 multi-shot continuity and blend acceleration — implemented:** authored similarity registration and position/velocity checks, actual projected boundary review and original three-shot example, bounded optional vectorized alpha blending with scalar parity. Not automatic semantic or visual continuity detection.
18. **0.18 native ink, prop mounts and layer passes — implemented:** direct registered path rasterization, rigid affine hand mounts with explicit artist anchors, verified selective compositor output. Native vertical original scene is a limited-animation proof, not automated anatomy or studio-quality art.
19. **0.19 art revision, bilateral grip and resource preflight — implemented:** bounded registered OpenRaster exchange, artist-constrained secondary FK grip and position/orientation follow, tracked source/resource memory preflight. Original bilateral limited animation is a technical proof, not automated anatomy or studio-grade art.
20. **0.20 grounded acting, geometry exchange and studio workflow — implemented:** authored position/pitch constraints for grounded steps, explicit checksum-bound silhouette revisions with registered landmarks and mesh coverage, optional guided local project creation/review/revision/recovery/export. Technical full-body animation and local workflow proofs are not studio-quality certification.
21. **0.21 linked expressive drawings and optional mesh texture windows — implemented:** atomically select registered drawing sets, original three-quarter two-shot reaction, optional memory-saving private sampling textures with exact-pixel parity; default remains original full textures.
22. **0.22 authored lighting and optional affine windows — implemented:** original pose-specific drawings and four independently controlled surface-light mattes, staged three-shot reveal, opt-in bounded transparent source suffix reduction with exact affine pixel parity.
23. **0.23 profile walking and opaque lighting specialization — implemented:** original native profile/rear-side staged portal, grounded authored gait and physical foreground occlusion, exact NumPy opaque-block lighting blend simplification.
24. **0.24 heel-toe stride and offline setup doctor — implemented:** authored anchored heel/toe roll, intermediate turn silhouettes and bounded dependency diagnostics with an actual local render/decode smoke. No automatic physical balance or verified target-machine performance.
25. **0.25 pose-specific dialogue and audio review — implemented:** original registered attentive/front portrait and map interaction, local synthetic speech and Rhubarb with artist-reviewed cels, bounded exact PCM and frame/sample/shot/mouth waveform review. No automated human phonetic validation or studio-quality promise.
26. **0.26 refined original portraits and optional affine cache windows — implemented:** more mature head proportions, directional shading and independently authored hands/eyes, original silent expressive map-decision scene, and exact zero-origin source windows within explicit positive-budget opt-in cache. Measured cache conversion savings on selected native frames, no broad speed/RAM or studio-quality claim.
27. **0.27 editable portrait lighting and scene revision review — implemented:** registered base/line/shadow/highlight with ordinary linked cels and non-destructive OpenRaster palette handoff, original animated contrast/reaction proof, bounded actual scene frame/source/geometry comparison. No automatic visual acceptance or studio-quality guarantee.
28. **0.28 registered insert art and optional scan-resistant caching — implemented:** original medium/insert artwork and non-destructive registered revisions, three-shot matched prop manipulation, opt-in source cache admission guard with exact native parity and bounded same-budget conversion reuse. No broad speed/RAM or studio-quality guarantee.
29. **Next performance and workflow:** profile, test SIMD and native/wgpu/Rust or WASM compositor selectively; cache dirty layers and tile updates; benchmark on low-memory Linux.
30. **Production-quality:** strong original character designs, art direction, key poses and in-betweens, cleanup/paint, compositing, voice performance and human QC. Optional licensed image/video models only when explicitly selected and suitable. Studio-quality films require more than a renderer.

These are development goals, not claims that the alpha creates complete studio anime movies or performs learned model training.

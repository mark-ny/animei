# Native-resolution registered path artwork

A native-resolution render is not the same as upscaling a small raster. When
an artist has explicit source paths, strokes, curves or shapes, replay those
coordinates directly on the intended canvas. The `NativeInk` helper maps
trusted local artist-authored path recipes to a new native canvas with a
single uniform scale and offset, optionally supersampling for antialiasing.
The same mapping is used for control pivots, registration landmarks and the
explicit strip mesh cross-sections. It does not enlarge old character PNGs,
automatically redraw anatomy, infer missing viewpoints, or train an image model.

## Use a coordinate recipe at native resolution

```python
from anime_engine.native_ink import NativeInk

ink = NativeInk(1080, 1920, scale=2.4, offset=(-228, 120), supersample=2)
image = ink.canvas()  # actual 2160×3840 working surface
ink.shape(image, [(250, 200), (390, 200), (390, 400), (250, 400)], "#397f88")
ink.stroke(image, [(255, 220), (288, 260), (320, 300)], "#e8ba76", 1.5)
ink.oval(image, (300, 320, 335, 350), "#24374e")
ink.save(image, "native-art.png")  # new 1080×1920 PNG, downsampled only from oversampled path strokes
print(ink.point([435, 450]))      # registered native wrist [816, 1200]
```

`point` applies scale and translation; `vector` applies scale only. `map_strip`
returns a fresh copy of an explicit mesh-strip spec with all cross-section
endpoints and declared joint points mapped to the native pixel-edge coordinate
system. Bone weights and artist sample rotations remain unchanged. Compile it
with the normal mesh-strip authoring helper and verify bind alpha coverage and
joint registration at the new canvas. A mapped source path can intentionally
extend outside the composition; images are rasterized on one consistent target
canvas, so review clipping and ensure all relevant joint/prop landmarks remain
within the art. The existing engine's ordinary scene/mesh limits still apply.

`bind` is a convenience context for replaying the repository's known, trusted
local Python path recipes using a `NativeInk` canvas/shape/stroke/oval/save
implementation. It temporarily replaces those helper references on explicitly
supplied Python modules and restores them even on an error. Use only trusted
artist source code in-process, single-threaded; it is not a sandbox or a runner
for downloaded programs. For new art, call the ink methods directly.

## Original native portrait explorer and handheld compass

The included original design uses the same established explorer face, hairpin,
teal travel coat, articulated right arm and continuous sleeve, recreated by
executing explicit path recipes at the new vertical native canvas resolution.
Additional native line detail, iris glints, hand-grip artwork, warm/cool
reflective shading and cabinet/window depth are drawn directly on the larger
canvas. All output character and stage PNGs are 1080×1920. Vector/path commands
are mapped at uniform 2.4× scale and translation `[-228,120]` before rasterizing;
stage/environment and compass art are authored in native portrait coordinates.
The generated artwork was not produced by scaling any previous PNG.

```sh
python -m examples.native_explorer_demo renders/native-explorer
python -m anime_engine preview renders/native-explorer/explorer-scene.json --out renders/native-opening.png
python -m anime_engine rigcheck renders/native-explorer/explorer-scene.json
```

The resulting bind scene contains ordinary registered controls for torso,
head, shoulder, elbow and wrist, plus the continuous 55-vertex weighted sleeve.
The object is a native, separately drawn handheld brass compass with etched
cardinal marks, needle and amber glow. Its bind pivot is `[914,1255]`, supported
by the right hand's `hand-grip.png` and `hand-grip-tight.png`. The shared grip
landmark `[852,1264.8]` is visible in both hand drawings and compass ring; the
specification checks all three alpha values. `compass-control` is a child of
`right-hand` in the neutral source rig. `needle-control` is a child of compass
control, so compass orientation and grip travel together while the needle can
rotate independently to highlight a directed payoff. Keep the compass local
transform fixed when using that hierarchy, or mount it explicitly in an edited
copy using the normal acting tools. The mouth A–H/X and eye/brow/hand variants
are separate authored drawings, not speech recognition.

The actor can motivate a real action: glance toward the held compass, lift it
into the body/face composition, adjust wrist orientation and reveal the
needle's new direction while the glow responds. Pose candidates have been
checked against the real native weighted sleeve, but extreme new lifts may
compress the fabric or approach frame edges. Run dense actual-scene rigcheck,
verify grip position/orientation and inspect the needle/hand silhouette
throughout the intended motion rather than relying on one sampled pose.

## Bounds and honest limitations

- Native canvas dimensions 16–3840, a uniform coordinate scale 0.1–8,
  1–3× supersampling and maximum 16,777,216 working pixels. Output PNG save
  refuses existing files. Path source is trusted local artist code; no
  downloaded/remote artwork, private uploads or untrusted script execution.
  Existing registered asset/scene constraints apply; a 1080×1920 PNG
  consumes roughly 2.07 million decoded pixels, so choose needed variants
  deliberately within the normal 64-million cumulative scene asset budget.
- Mapped pivots and mesh coordinates preserve geometric scale/registration;
  hands and new expression variants still require real artist drawing. This
  is stylized original illustration at native HD resolution, not photographic
  or automatic movie-studio-grade anatomy, dynamic lighting or cloth physics.
  Supersampling smooths path edges but cannot add missing shape/art detail.
  Full decoded motion and visual review remain necessary.

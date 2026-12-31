# Opaque interior affine sampling

On a native moving-camera shot, full-canvas opaque stage art often costs
significantly more to resample than the smaller registered character cels.
A render-only opt-in for the existing bounded patch cache can use Pillow's
three-channel bicubic transform on *provably opaque interior samples*, then
expand to straight RGBA, rather than processing an unnecessary fourth
channel and premultiply/unpremultiply conversion on every raster miss.

Enable explicitly with a positive cache budget:

```sh
ANIMEI_OPAQUE_AFFINE_RGB=1 python -m anime_engine render-project PROJECT.json \
  --cache-mib 64 --out OUTPUT.mp4
```

The default is off. When the cache is disabled this optimization is not used;
an active cache accepts only the explicit values 0 or 1. It is also available
to the existing cache-enabled Scene render/profile paths.

## Exactness and resource contract

This preserves the original affine coefficients, patch bounds, Pillow
bicubic kernel, layer order, authored opacity and source registration.
A cache miss may take the RGB route only if:

- It is a retained immutable RGBA asset in the bound Scene (not an arbitrary
  direct-call buffer), whose actual decoded alpha extrema are both 255.
- It is not an existing exact integer-translation crop, which retains the
  earlier path.
- Its inverse map is finite, bounded (linear coefficients at most 32 in
  magnitude and translations at most 8192), and all four extrema of the
  transformed destination pixel centers lie at least a quarter-pixel
  inside the original source. This conservative margin leaves room for
  arithmetic error on permitted destination dimensions. The constant
  255 alpha would remain constant throughout Pillow's bicubic edge-clamped
  samples. RGB channels thus match the RGBa samples, and expansion to RGBA
  restores the same constant alpha. Outside fill, near-boundary transforms,
  unusual coefficients and every partially transparent source remain on
  the established premultiplied path.

The source-image RGB representation has its own typed cache key, distinct
from RGBa and the existing alpha-window entries. It shares the same 128-entry
and pixel-byte ceilings; Pillow's internal RGB backing is conservatively
charged four bytes per pixel. Opacity metadata is already bounded and
scene-scoped, and cache rebinding retains no cross-scene raster references.
If a scene needs both the interior and exterior path, both representations
can occupy budget and compete with ordinary patch admissions. No source art,
layer definitions or render defaults change. It does not affect the mesh
rasterizer, authoring loaders or existing dissolve semantics.

The cache report records `opaque_affine_rgb_transforms` and
`opaque_affine_rgb_hits` (source-representation cache hits, not final-patch
hits). The enabled path still performs real bicubic transforms. It does not
approximate motion, omit frames or substitute pre-rendered shots.

## Verification and reproducibility

Focused tests compare exact RGBA bytes against Pillow's original
premultiplied path on 105 safely mapped opaque cases including rotation,
reflection, skew, fractional and edge-interior sampling, and the outside,
near-boundary, alpha-254, alpha-zero, integer crop, unbound and rebinding
fallbacks. A real two-shot H.264/AAC regression with original local
nonmusical impulse samples compares every decoded RGB pixel, PCM sample
(including padding) and clock. Cache admission and existing affine-window
regressions continue to pass.

To reproduce the native opening comparison use the first two shots of
the original published observatory beacon story:

```sh
python -m examples.courier_beacon_finale build NEW_STORY
python - NEW_STORY <<'PY'
import sys, json
from pathlib import Path
root = Path(sys.argv[1])
doc = json.loads((root / "project.json").read_text())
doc["shots"] = doc["shots"][:2]
(root / "opening-project.json").write_text(json.dumps(doc))
PY
export ANIMEI_AFFINE_WINDOW=1 ANIMEI_MESH_TEXTURE_WINDOW=1
export ANIMEI_CACHE_SCAN_RESISTANT=1 ANIMEI_COMPACT_RENDER_ASSETS=1
export ANIMEI_FRAME_REUSE=0 ANIMEI_VECTOR_DISSOLVE=1 ANIMEI_MESH_RASTER_TILES=1
ANIMEI_OPAQUE_AFFINE_RGB=0 python -m anime_engine render-project NEW_STORY/opening-project.json --cache-mib 64 --out BASELINE.mp4
ANIMEI_OPAQUE_AFFINE_RGB=1 python -m anime_engine render-project NEW_STORY/opening-project.json --cache-mib 64 --out CANDIDATE.mp4
python -m anime_engine.render_equivalence NEW_STORY/opening-project.json --baseline BASELINE.mp4 --candidate CANDIDATE.mp4 --out COMPARISON.json
```

The input is the actual silent first 72 frames (3 seconds, 1080×1920
at 24 fps) with the original camera animation, placement motion and
match-on-action close release. Only the shot-list trim differs from the
published source; the art, animation and scene files remain identical.
This is limited-animation artwork, not a studio-quality certification.

A narrower renderer-only comparison isolates the native opaque
`stage-far` layer using its real authored camera and transform for each
of the first shot's 44 frames (not a resized projection or a video).
Prepare a fresh process for each mode, with the same source and positive
cache budget, and alternate order to reduce timing bias:

```sh
ANIMEI_OPAQUE_AFFINE_RGB=1 python - NEW_STORY/wide/observatory-place-scene.json <<'PY'
import hashlib, sys, time
from anime_engine.core import Scene, matrix
from anime_engine.rendering import PatchCache
scene = Scene(sys.argv[1], _render_compact=True)
layer = scene.ids["stage-far"]
cache = PatchCache(64)
cache.bind(scene)
h = hashlib.sha256()
start = time.perf_counter()
for index in range(44):
    t = index / scene.fps
    cam = scene.camera.evaluate(t)
    cam["x"] += scene.width / 2
    cam["y"] += scene.height / 2
    camera = matrix(cam, (scene.width / 2, scene.height / 2))
    world, opacity = scene.world_matrices(t)
    image, origin = scene._layer_patch(layer, t, camera, world, opacity, index, cache)
    assert origin == (0, 0) and image.size == scene.size
    h.update(image.tobytes())
print(time.perf_counter() - start, h.hexdigest(), cache.stats())
PY
```

Six alternating fresh-process runs on Linux x86-64 (Python 3.12,
Pillow 13.0.0, shared engineering load) yielded the following isolated
44-frame native stage measurements. The timing region includes actual
layer-patch rasterization and RGBA hashing, not full shot composition or
video encoding.

| Observation | Original RGBa | Opt-in RGB |
|---|---:|---:|
| Elapsed seconds, individual runs | 22.224 / 26.637 / 24.758 | 15.388 / 19.611 / 28.292 |
| Elapsed median (s) | 24.758 | 19.611 |
| Process CPU median (s) | 24.633 | 19.573 |
| Python peak RSS median (MiB) | 176.879 | 176.645 |

Median elapsed time was 20.8% lower on this isolated layer. One enabled
trial was slower than the original trials under changing shared load.
All six runs hashed identical native RGBA bytes
(`32c9db44b070836bc54211a405fcb9be2da12e7a505181b2a4ec418b86b21836`),
and each enabled run took 44 RGB transforms with 43 representation-cache
hits. This establishes measured layer work in this workload, not a
universal throughput or memory-reduction claim.

## Full native opening export

Two independent ordinary MP4 encodes of the actual 72-frame opening
(the same 112 original source files; only a new explicit two-shot
manifest) had these measured results:

| Measured property | RGBa baseline | Opt-in RGB |
|---|---:|---:|
| Verified frames (1080×1920, 24 fps) | 72 | 72 |
| Full subprocess wall including validation and verification (s) | 94.973 | 146.052 |
| Python render-process peak RSS (MiB) | 257.969 | 257.887 |
| Peak cached pixel bytes | 66,016,952 | 66,016,952 |
| Cache RGB fast transforms / source hits | 0 / 0 | 44 / 43 |

On the concurrently loaded host this single complete candidate run
was slower, despite the lower median measured isolated layer time.
Do not assume a full-project acceleration, and leave the option off
unless your own actual shot profile benefits. The same bounded cache
peak and near-identical process peak do not imply a memory saving.
Both native files were byte-for-byte identical MP4 SHA-256
`8800322bf51f2d9fd86d87bb13ee3907fdd72a371351890ebfc8652a87bf0b03`.
The original narrative has no audio; the independent AAC regression
described above separately verifies actual RGB/PCM/sample-clock parity
on a two-shot calibration timeline. No licensed/third-party media is used.
Complete independent decoded comparison also matched all 447,897,600 RGB24
bytes, no different frames, exact video track clock, SHA-256
`f67958ab9c1c9d1ac9e9aa4bec0a5752022b83e379ab7c58f992d302bbb82447`
and exact encoded bytes. PCM checks are not applicable to this silent
native source. The comparison report's canonical receipt is recorded by
the existing render equivalence tool.

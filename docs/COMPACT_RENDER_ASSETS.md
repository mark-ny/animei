# Compact retained affine source rasters (opt-in final project render)

Many layered full-canvas character drawings are RGBA images registered to the
same 1080×1920 canvas, with most pixels transparent. The renderer used to retain
each entire decoded RGBA image throughout the scene, even when its immutable
affine sampling source could safely omit a large transparent right/bottom tail.
The preexisting affine-window optimization reduced repeated premultiplication
work, but did not reduce the underlying decoded asset pool.

Enable the extra **render-project only** mode explicitly:

```sh
ANIMEI_COMPACT_RENDER_ASSETS=1 \
ANIMEI_AFFINE_WINDOW=1 ANIMEI_MESH_TEXTURE_WINDOW=1 \
ANIMEI_CACHE_SCAN_RESISTANT=1 ANIMEI_FRAME_REUSE=0 \
python -m anime_engine render-project project.json --out compact.mp4 --cache-mib 64
```

Any value other than 0 or 1 is rejected by this entry point. Default behavior
is unchanged. This does not activate for ordinary artist Scene/Project loaders,
image passes, OpenRaster handoffs, profile/preview commands, or unrelated
tools. The output is still the ordinary verified and atomic project MP4.

## Exactly what changes

- Each eligible source is decoded in its original full dimensions, validated
  against the **original** per-asset, per-scene, project and dissolve pixel
  budgets and charged at its original size. The actual alpha bbox is obtained
  from that decode. The original source size remains available inside the
  rendering-only Scene, including original mouth-bank dimension validation.
- The existing conservative `source_window` rule retains only the original
  zero-origin portion, including up to four known transparent pixels on every
  shortened right/bottom edge; it requires at least a halving of source pixel
  area. North/west edges and all affine coefficients are unchanged. Premultiplied
  conversion discards hidden RGB under zero alpha; both the cached and uncached
  project compositor preserve the same established bicubic sampling behavior.
- Mesh sources are conservatively excluded, including any path alias also
  referenced by a normal layer or mouth/cel asset. Mesh geometry, sampling
  against original image extents, texture windows and bind values remain
  unchanged. Fully transparent sources and nonqualifying crops remain full.
  No source files, cels, transforms, masks or source references are rewritten.
- Both validation and the later active-scene loads use the same mode, with the
  existing local path containment, original source budgets, file identity and
  revision checks. Public authoring loaders keep original source images and
  dimensions independently of the environment flag.

The render report adds `compact_render_assets`, listing one ledger per unique
validated scene: number of source assets, number compacted, original and retained
RGBA pixel bytes, and the maximum original/retained bytes across those scenes.
These exact sums describe **retained source pixel buffers only**, not cache,
mesh-texture, compositing, Python, decoder, or encoder lifetime allocation. The
crop still requires one full source decode and transient copies. Runtime RSS
must be measured; this is not a hard system-memory limit.

## Verification

Focused regressions compare actual cached and uncached RGBA frames with sparse
native-origin crop candidates, hidden RGB, parent motion, fractional camera
transforms, changing cels and mouth banks, matte-only and nonnormal blend passes,
mesh aliases, clipping, and premultiplied dissolves. Original decoded budget and
mouth-dimension mismatch rejection are tested; project dependency stamps remain
unchanged and stale source reloads fail. A real local FFmpeg H.264/AAC encode
of a short test project is independently decoded and compared with and without
the option, including exact PCM and RGB.

## Measured original native dialogue sequence

Two fresh, sequential processes rendered the same published-source original
238-frame, four-shot 1080×1920 / 24 fps courier signal narrative (119/12 seconds),
including its existing local 48 kHz stereo synthetic dialogue. Both used
`ANIMEI_AFFINE_WINDOW=1`, `ANIMEI_MESH_TEXTURE_WINDOW=1`,
`ANIMEI_CACHE_SCAN_RESISTANT=1`, `ANIMEI_FRAME_REUSE=0`, and a
64 MiB cache; the only renderer option varied was
`ANIMEI_COMPACT_RENDER_ASSETS=0` versus `1`.

| Measured property | Full retained source | Compact retained source |
|---|---:|---:|
| Python render process peak RSS (MiB) | 371.715 | 255.055 |
| Largest unique scene source RGBA bytes (ledger) | 240,537,600 | 120,749,192 |
| Total elapsed including validation and independent render verification (s) | 199.736 | 214.995 |
| Waited-child cumulative user + system CPU seconds | 253.013 | 268.059 |

This workload showed a 31.4% lower measured Python process peak RSS and
a 49.8% smaller largest retained source pixel pool (19 of 29 retrieval
assets compacted). It was slower during this run. Workload and machine load
vary; waited-child CPU includes accounted subprocesses, and the largest
waited-child kernel RSS stayed about 396 MiB in both runs. None of these
numbers is total host RAM or a hard memory/performance guarantee.

Both actual ordinary MP4 files were byte-identical
(SHA-256 `c19c51dd29c3c172ef5757fb7e3621062ca96365b483243fe6464474419ea17e`).
Independently decoding every RGB24 frame and full AAC-to-PCM16 sample
produced exact RGB, exact presentation PCM, exact full PCM including 160
decoder-padding samples, and exact project track clocks. The comparison
receipt SHA-256 was
`b82e15c6de38c27bf9ed0ed4cc66d70e64b19b5c04cf7763d89bf465086db2e9`.
These results demonstrate actual bounded equivalence of this original scene,
not proof of universal exactness for arbitrary external artwork or creative
quality. The separate focused RGBA regressions exercise additional affine,
matte, blend, cel and mesh-alias cases.

# Rendering reliability and performance

Animei uses the same authored transforms, mesh validation, bicubic resampler and
layer composition whether the optional render cache is enabled or disabled.
It renders and streams one RGB frame at a time instead of retaining a sequence
of full-resolution frames.

## Agent workflow

```sh
# Sample all 120 frames of the neutral example (or up to 120 in a longer scene).
python -m anime_engine profile renders/rig/rig-scene.json
python -m anime_engine profile renders/rig/rig-scene.json --cache-mib 16

# Profile a longer scene's middle interval without encoding.
python -m anime_engine profile shot.json --start 120 --step 2 --max-frames 100

# Render, encode, fully decode and publish a new MP4.
python -m anime_engine render shot.json --out shot.mp4 --cache-mib 16

# Recreate the neutral benchmark in a fresh empty directory.
PYTHONPATH=. python examples/benchmark_render.py renders/benchmark
```

Compare `rgba_sha256` only when scene, asset bytes, frame selection and Pillow
version are the same. Compare `render_seconds`, `frames_per_second`,
`worst_frame_ms` and cache hit counts. A matching hash proves the exact sampled
RGBA byte sequence is unchanged; it does not judge motion, acting or composition.
The profile excludes scene loading, conversion to video format and encoding.
Process peak RSS includes decoded art and temporary working memory but not FFmpeg's
separate process; on systems without resource usage reporting it is null.

## Optional cache

`--cache-mib` defaults to **0** (off), accepts whole numbers through **128**,
and sets a shared upper bound for cached RGBA/RGBa pixel buffers. Cache entries
are limited to 128 and use least-recently-used eviction. The cached intermediate
is the same premultiplied RGBa used by Pillow's RGBA bicubic transform.
A rigid raster patch is reused only for an identical asset, exact composed
transform including camera, and exact inherited opacity in the same scene.
Meshes are deliberately not cached: mesh deformation and fold checks still run.
The cache cannot be shared across modified scene assets; source images should
remain immutable throughout a render.

Start with 0 on memory-constrained systems, then compare with 8 or 16 MiB.
The cache budget is not a total process memory limit. Large or continuously
moving scenes may see little improvement or use more memory; avoid claiming a
universal speedup.

## Output integrity

The renderer checks the MP4's H.264 stream, dimensions, frame rate, frame count
and expected audio presence. It then performs an error-fatal complete FFmpeg
decode, confirms the decoded video frame count, and only then links the verified
temporary file to a new output path. Existing files are never overwritten. One
local FFmpeg write is allowed in flight; if it blocks for 120 seconds, the encoder
is terminated and the partial output cleaned up. Encoder finishing is separately
limited to 120 seconds, metadata probing to 30 seconds, and decode to 180 seconds.
These are operation timeouts, not a total render deadline. Errors may include
the last 2 KiB of FFmpeg diagnostics. The destination filesystem must permit
hard links, as with earlier Animei releases.

## Benchmark

Use the original neutral 540×960, 24 FPS, five-second rig demo. It includes
parent motion, IK, sleeve skinning, expression meshes, and an animated camera.
The held-camera variant removes **only** the camera track (other motion stays
unchanged). Run the supplied benchmark script on your own hardware before
selecting a cache configuration.

### Measured initial results

One sequential run on a Linux x86_64 cloud worker (9 visible logical CPUs,
Python 3.12.16, Pillow 13.0.0, NumPy 2.3.5, FFmpeg 7.1.6). Other work was running
on the host, so treat these as observed measurements, not a guaranteed speedup.
Each profile used a fresh Python process and all 120 frames.

| Workload | Cache | Frame rendering | Frames/s | Peak Python RSS | Rigid patch hits |
|---|---:|---:|---:|---:|---:|
| Animated camera | Off | 19.9185 s | 6.025 | 71.543 MiB | — |
| Animated camera | 16 MiB | 16.5248 s | 7.262 | 87.848 MiB | 0 |
| Held camera | Off | 18.0783 s | 6.638 | 71.570 MiB | — |
| Held camera | 16 MiB | 8.0963 s | 14.821 | 87.977 MiB | 238 |

The moving-camera example took 17.0% less frame-rendering time (595 source
cache hits). The held-camera example took 55.2% less (357 source cache hits).
RGBA hashes matched exactly for both pairs. Actual uncached v0.2 MP4 export
took 20.35 s and cached verified export took 19.85 s. Every one of the 120
decoded video frame checksums (`ffmpeg -f framemd5`) matched the v0.2 MP4.
The cached run's peak Python RSS was 91.0 MiB, excluding FFmpeg. No GPU was
required; these tests did not cover 4K, long-duration or real dialogue production.

Future optimizations should focus on profiling larger representative shots,
cache admission under continuous camera motion, and mesh rasterization only
where exact correctness can be tested. Cache settings should remain opt-in.

### Integrated v0.3 HD proof

The root integration rendered a native **1080×1920**, 24 FPS, 120-frame,
5-second variation of the original rig (source art authored at 540×960; direct
scene-space scaling, not video upscaling). Reproduce:

```sh
PYTHONPATH=. python examples/make_hd_demo.py renders/hd-demo
python -m anime_engine rigcheck renders/hd-demo/fullhd-scene.json
python -m anime_engine render renders/hd-demo/fullhd-scene.json --cache-mib 16 --out renders/hd-demo/proof.mp4
```

The integration checked 14,400 triangulated faces across all frames with no
foldovers. Complete verified render took **61.55 s**; process peak RSS **124.523
MiB**, excluding FFmpeg. The 16 MiB cache got **zero** hits and 1,192 evictions
in this larger moving-camera scene: a useful failure case for cache admission
work, not evidence of an HD speedup. HD decoded frames: 120/120. All 29
regression tests passed. This proof uses diagnostic illustration, not final
studio-quality artwork.

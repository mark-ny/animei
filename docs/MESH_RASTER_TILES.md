# Bounded mesh raster scratch for large native close-ups

A piecewise-affine mesh triangle can span most of a native HD or 4K
canvas, especially for a large cloth surface or background deformation.
The original NumPy rasterizer computes the barycentric map for the
entire clipped triangle bounding rectangle at once. It allocates
multiple float64 arrays for coverage, inverse texture coordinates and
bilinear sampling. Even the existing private mesh-texture window does
not bound those destination-side working arrays.

For memory-constrained mesh scenes, explicitly enable:

```sh
ANIMEI_MESH_RASTER_TILES=1 ANIMEI_MESH_TEXTURE_WINDOW=1 \
ANIMEI_AFFINE_WINDOW=1 ANIMEI_COMPACT_RENDER_ASSETS=1 \
ANIMEI_CACHE_SCAN_RESISTANT=1 ANIMEI_FRAME_REUSE=0 \
python -m anime_engine render-project project.json --cache-mib 64 --out tiled.mp4
```

`ANIMEI_MESH_RASTER_TILES` defaults to `0`; both values use the same
mesh interpolation arithmetic. Values other than `0` or `1` are rejected
when constructing a mesh. The option takes effect whenever the mesh is
constructed, including ordinary native scene frames and project renders.
The other switches are independent optional optimizations; for the
same scene, compare with your chosen settings and change only the tile
switch. No new dependency beyond the mesh renderer's existing optional
NumPy requirement.

## Exactly what is bounded

- Subdivide each *already clipped* triangle bounding rectangle into
  nonoverlapping integer-coordinate tiles with at most **65,536**
  destination cells per tile (the final partial tile may be smaller).
  Every pixel center is exactly the same `x+.5,y+.5` as the original
  rasterizer. Each triangle retains its existing order and global
  covered-cell mask, so shared edges and overlapping triangle ownership
  are unchanged. No mesh geometry, source registration, clipping rules,
  interpolation, hidden-RGB handling, alpha or rounding is altered.
- The original destination RGBA patch and its coverage mask are still
  allocated once for the full clipped mesh. Source textures, caches,
  asset validation, full canvas composition and encoder buffers are
  not bounded by the tile limit. The existing total mesh-patch budget,
  pose/foldover checks, full-size mesh source compatibility and defensive
  texture-window fallback still apply. This is **not** a process or
  aggregate system memory cap.
- Only destination-side intermediate per-tile numerical arrays are
  limited. Tiling may increase Python/NumPy dispatch overhead for some
  scenes; small triangles already fit into one tile. Leave it off when
  there is no demonstrated benefit for your workload. No general speed
  or memory guarantee and no target-hardware claim.

Focused actual RGBA regressions compare the full and tiled paths for
large clipped fractional mesh morphs, both texture-window modes,
three opacities, transparent hidden RGB, overlapping triangles,
out-of-canvas geometry, foldovers, the defensive texture fallback and
partition coverage. Existing mesh and rig compatibility tests run with
both settings independently.

## Native authored stage benchmark

The local benchmark uses the source-only original v0.45 courier
observatory project from `examples.courier_signal_cutaway`. Its existing
1080×1920 `wide/observatory-place-scene.json` scene already contains
five detailed articulated mesh artwork variants. To explicitly test a
large native mesh (rather than claim the fine-grained sleeve triangles
use this much scratch), copy the generated local source to a new
benchmark folder and give the actual full-canvas `stage-far` layer
(`stage-atmosphere.png`) this additional mesh:

```json
{
  "vertices": [[0,0],[1080,0],[1080,1920],[0,1920]],
  "triangles": [[0,1,2],[0,2,3]],
  "morphs": {"drift": [[0,0],[4,-3],[3,2],[0,1]]},
  "morph_keys": {"drift": [{"t":0,"value":0},{"t":1.5,"value":1}]}
}
```

This is an intentionally large moving texture test, not an improvement
to the published original artist's story. The benchmark manifest at
24 fps uses wide local frames `[0,36)` followed by the original seated
capsule insert `insert/capsule-signal-scene.json` local frames `[0,12)`.
It includes an original two-second 48 kHz stereo PCM calibration track,
with short non-musical reference impulses near start and the single
cut. No sourced audio or changes to the original authored scenes are
needed outside the separate benchmark copy.

The isolated actual stage raster kernel (three native 1080×1920
outputs, fractional geometry and existing backdrop) produced exactly
matching per-frame RGBA bytes. Fresh measured Linux Python-process
peaks were 394.398 MiB untiled versus 110.215 MiB tiled (72.1% lower on
this isolated large-triangle workload); this includes the texture and
Python itself, not the full scene. Single-run CPU times varied and did
not establish a speedup. Use a full project encode and independent
complete decode to verify your own source:

```sh
ANIMEI_MESH_RASTER_TILES=0 ANIMEI_MESH_TEXTURE_WINDOW=1 \
ANIMEI_AFFINE_WINDOW=1 ANIMEI_COMPACT_RENDER_ASSETS=1 \
ANIMEI_CACHE_SCAN_RESISTANT=1 ANIMEI_FRAME_REUSE=0 \
python -m anime_engine render-project mesh-tile-proof.json --cache-mib 64 --out ordinary.mp4

ANIMEI_MESH_RASTER_TILES=1 ANIMEI_MESH_TEXTURE_WINDOW=1 \
ANIMEI_AFFINE_WINDOW=1 ANIMEI_COMPACT_RENDER_ASSETS=1 \
ANIMEI_CACHE_SCAN_RESISTANT=1 ANIMEI_FRAME_REUSE=0 \
python -m anime_engine render-project mesh-tile-proof.json --cache-mib 64 --out tiled.mp4

python -m anime_engine.render_equivalence mesh-tile-proof.json \
  --baseline ordinary.mp4 --candidate tiled.mp4 --out full-comparison.json
```

The measured complete native stress project had two shots, 48 frames,
1080×1920 at 24 fps, exactly two seconds, and real stereo calibration
PCM. The comparison used source revision
`c3f428a69cabb332c0ce12ed1bebfe6fd4d0e65bfce6bb05e1262ce57d9ce7e2`.
Fresh baseline and candidate processes used the same renderer/cache
settings above (vector dissolves enabled in both but no actual
transition dissolves present). The baseline used the previous released
implementation; the candidate used this new opt-in mode.

| Measured property | Untiled | Tiled |
|---|---:|---:|
| Python render worker peak RSS (MiB) | 596.012 | 285.891 |
| Overall elapsed including setup/encode and verification (s) | 130.031 | 127.021 |

The measured full-project render worker used 52.0% less peak RSS in
this large-triangle scenario. Shared concurrent system load and the
single sample make the wall-time difference unsuitable as a speed
claim. This worker RSS excludes encoder/subprocess memory and is not
a RAM requirement or a hard upper bound.

Both ordinary H.264/AAC MP4s were byte-identical (806,587 bytes),
SHA-256 `a5b75fff9ac2e5da5e12d965ead4043e73a1f97ebd1e540f1954541d480a1b89`.
The complete independent comparator decoded every native RGB24 frame
(298,598,400 bytes, SHA-256
`37a065203b59b55b678e80ab511b64dbef4f8d269d2cab424533d3d0ddf8bd51`)
and all decoded stereo PCM16 samples (96,256 frames/channel, including
256 AAC trailing padding; SHA-256
`fc8bd822aa377a3560fef93f24d464fe1af0169ce407e4d239fea20febe1098e`).
All 48 RGB frame digests and both full and presentation-only PCM
matched exactly. The exact rational track start/duration were 0 and
2 seconds for both streams. Independent comparison receipt checksum:
`748e4e2cfa577364378fb08d31531819bc0ab2d8da076816a49f63654d36c85f`.
A decoded actual six-frame sheet of the stylized native character and
capsule was visually inspected; the shortened sequence intentionally
cuts abruptly and is an engineering memory benchmark rather than an
artist-approved finished story. Exact byte equality on these tests
establishes the observed improvement, not universal equivalence or
production artistic quality.

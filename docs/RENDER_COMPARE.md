# Compare renderer configurations on your own project

The existing renderer has opt-in exact raster optimizations aimed at different workloads. A large moving native scene can thrash a conventional patch cache, while a sequence of identical held frames can benefit greatly from reuse. Conversely, sparse texture/window modes may reduce memory or conversion work and still be slower. Rather than change default rendering behavior or prescribe one universal setting, compare explicit source ranges locally.

```sh
python -m anime_engine.render_compare project.json \
  --range 0 4 --range 64 68 --range 106 110 \
  --preset guarded-window --preset guarded-window-mesh \
  --preset uncached-window-mesh --cache-mib 64 --repeats 2 \
  --out render-comparison.json
```

Choose representative **half-open absolute project frame ranges** covering different motion/light/mesh phases, ordered and nonoverlapping. The tool snapshots one exact validated project closure, renders and hashes actual native RGBA for every selected frame, and compares all candidates with an implicit legacy-cache baseline. Each candidate runs in its own fresh Python subprocess with exactly specified existing optimization flags. All eight known flags are explicitly recorded and applied in each child; options not selected by the fixed preset are disabled even if inherited from the parent shell. In particular compact-assets, vector-dissolve, mesh-raster-tiles and opaque-affine are off in these six original presets; use the normal diagnostic CLI for experiments with other explicit configurations. The parent environment is unchanged. Repeat 2 alternates candidate order for the second round. Any frame/hash mismatch, timeout, insufficient bounds or stale source fails closed without publishing the result. No media is exported, no source changes, and no default setting is changed.

The available presets are fixed combinations of existing renderer features:

| Preset | Patch cache | Affine window | Scan-resistant | Mesh window | Frame reuse |
|---|---:|---:|---:|---:|---:|
| legacy-cache (baseline) | selected MiB | off | off | off | off |
| guarded-window | selected MiB | on | on | off | off |
| guarded-window-mesh | selected MiB | on | on | on | off |
| guarded-window-mesh-hold | selected MiB | on | on | on | on |
| uncached | none | off | off | off | off |
| uncached-window-mesh | none | on | off | on | off |

For a particular tested workload, use the corresponding existing environment variables on a normal CLI render; for example, on a shell that supports inline variables:

```sh
ANIMEI_AFFINE_WINDOW=1 ANIMEI_CACHE_SCAN_RESISTANT=1 \
ANIMEI_MESH_TEXTURE_WINDOW=1 ANIMEI_FRAME_REUSE=0 \
python -m anime_engine.preview render project.json \
  --start 64 --end 68 --divisor 1 --cache-mib 64 --out checked-preview.mp4
```

To choose no cache plus the two windows, use `--cache-mib 0`, `ANIMEI_CACHE_SCAN_RESISTANT=0`, `ANIMEI_AFFINE_WINDOW=1`, `ANIMEI_MESH_TEXTURE_WINDOW=1`, `ANIMEI_FRAME_REUSE=0`. For manual reproduction of these presets, also set `ANIMEI_COMPACT_RENDER_ASSETS=0`, `ANIMEI_VECTOR_DISSOLVE=0`, `ANIMEI_MESH_RASTER_TILES=0` and `ANIMEI_OPAQUE_AFFINE_RGB=0` explicitly if they are enabled in your shell. These are workload tests, not automatic settings.

The fresh JSON comparison report contains actual source revision/hash closure, selected absolute frame indices, each frame's native RGBA SHA-256 and aggregate digest (all presets and repeats must match), measured validation/setup wall and CPU time, render+hash wall and CPU time, Python process peak RSS, exact cache admission/eviction/source conversion counters, held-frame reuse counters and separate sample medians. A source identity is not proof of artistic quality or permission to share the referenced files. The tool does not include actual source media. It is an advisory profiling report, not a hardware benchmark or automatic selection mechanism. Every child is local and uses fixed engine-owned arguments; no network or editor execution.

## Bounds and interpretation

- 1–4 ordered ranges, at most 24 selected frames, 64 million native pixels per run, 256 million native pixels cumulatively, 1–4 candidates plus baseline, at most two repeats, 1–128 MiB configured patch cache. The native project dimensions determine work before any preview downsampling.
- Total subprocess time budget defaults to 300 seconds (10–600 allowed), after source snapshot; ordinary snapshot/validation and report publication need additional time. Worker RSS includes validation/setup and raster work but excludes any encoder or other processes. Cache bytes account for that cache's pixel storage only. Mesh/source windows also have internal allocations and independent tradeoffs. This is not a real total memory cap or an estimate of your physical host's memory requirements.
- Report timing includes actual native rendering and hashing, not encoder, audio processing or playback. Long/full project scheduling and moving working sets differ. Use short samples before choosing a preset, repeat during comparable workload, and check actual rendered video.
- Compare exact work counters first: high misses/evictions and source conversion volume, reuse count, cache peak. A low source-conversion counter does not necessarily mean low RSS or fast rendering. In shared environments wall and even process CPU observations can vary; never extrapolate one sample to another renderer or hardware. Existing default behavior stays unchanged.

## Measured native articulated/lighting example

On the original v0.40 observatory place/release combined-stage project, 1080×1920, 24fps, 120 frames, five authored articulated mesh variants and camera/lighting motion, the example command above sampled frames 0–3, 64–67 and 106–109. Each of eight fresh-worker runs rendered and hashed all 12 selected native frames, with independently matching per-frame and aggregate native RGBA SHA-256
`9888587d27aa66847956e9d0e4803b35368ef5453f68e4675612152420978e59`.
Actual source revision `1bc75c9308af6a77f0992d86d401b094cb2f09d643ac5d3d5036886645e476d9`.

| Preset | Wall seconds (two observations) | CPU seconds (two observations) | Worker peak RSS MiB (two observations) |
|---|---:|---:|---:|
| legacy-cache 64 MiB | 14.50 / 15.05 | 15.19 / 15.59 | 565.27 / 565.32 |
| guarded-window 64 MiB | 14.03 / 21.18 | 14.73 / 21.82 | 533.36 / 533.00 |
| guarded-window-mesh 64 MiB | 18.70 / 15.88 | 19.27 / 16.38 | 366.86 / 366.95 |
| uncached-window-mesh | 19.14 / 20.44 | 19.59 / 21.08 | 298.09 / 297.99 |

Exact cache counters repeated in both runs: legacy 186 evictions, 0 source hits, 269,666,028 source conversion pixels, 0 patch hits; guarded presets 0 evictions, 146 source hits, 24,041,113 source conversion pixels, 4 patch hits, 36,456,302 source pixels avoided by windowed conversions. Both guarded modes reduced this particular measured conversion workload by about 91%. The mesh-window presets substantially lowered sampled Python RSS on this scene; uncached+windows had lowest measured worker RSS but higher CPU and wall than legacy. These are useful workload choices, not general RAM or speed guarantees. Timing was mixed or slower with flags under shared concurrent load; **no overall speedup claim**. Prior auxiliary independent samples showed the same source counters and hashes; mesh-window peak RSS about 383 MiB and uncached windows 322 MiB, versus 564 MiB legacy. A separate held-reuse-enabled sample matched exact pixels but reused 0/12 frames; leave it off for this continuously changing selection.

Actual full-resolution range `[64,68)` independently encoded using legacy64 and guarded-window-mesh64 produced byte-identical native H.264 MP4s, SHA-256 `ddf2e84bd9362bbf0e92a2ea061c7ef96ea361190cbef037c04c02258769ada8`. Separate full FFmpeg RGB24 decoding of each yielded 24,883,200 bytes with identical SHA-256 `9ccf7b1771150d9c95e66e9d361913065dbb38db400001b6a5c1a4debd1640ad`. All four frames independently verified at 1080×1920, 24fps, 1/6 second, silent. The legacy and guarded-mesh encoding runs observed Python process peaks531.84 and361.703 MiB respectively, 55 versus0 cache evictions; single shared-load wall10.78 versus8.8 seconds is not a repeated throughput comparison. This proof covers sampled native frames and the short encoded interval, not all 120 frames, user machines, 4K or different artwork.

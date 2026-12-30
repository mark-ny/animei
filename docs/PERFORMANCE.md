# Rendering reliability and performance

Animei uses the same authored transforms, mesh validation and layer composition
whether the optional render cache is enabled or disabled. General transforms use
Pillow bicubic interpolation; exact integer translations in the cache-enabled
path can use byte-equivalent pixel copies (see below).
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
To avoid cache pollution during a moving-camera shot, rigid patches are
admitted only on their second exact observation within a bounded history of
256 keys. That history stores no raster buffers, is cleared when binding a
new scene and does not count against the pixel budget. One-use patches never
displace cached reusable sources. Repeated patches and premultiplied sources
continue to share the LRU budget, so holds can still exploit patch reuse.
Statistics report `patch_bypasses` (first observations retained as keys),
`patch_admissions` (repeated observations admitted), `patch_oversize`
(patches too large for the budget), and `recent_patch_keys` (current
key-history size).
A rigid raster patch is reused only for an identical asset, exact composed
transform including camera, and exact inherited opacity in the same scene.
Meshes are deliberately not cached: mesh deformation and fold checks still run.
The cache cannot be shared across modified scene assets; source images should
remain immutable throughout a render.

For pure integer translations (identity linear transform, integral pixel
coordinates), the cache may replace bicubic interpolation with an exact crop.
Translucent artwork is still premultiplied and unpremultiplied using Pillow to
preserve rounding and transparent pixel behavior. Fully opaque RGBA sources
can be cropped directly, including zero-fill beyond their edges. This avoids
repeated full-source premultiplication and interpolation when a large static
background cannot fit a tiny cache. Opacity checks use a scene-scoped, bounded
128-key weak-reference metadata cache, containing no raster buffers. All
subpixel, scaled, rotated, skewed or extreme transforms stay on the existing
bicubic path. Statistics expose `integer_crops`, `opaque_crops`,
`opacity_checks` and `opacity_keys`. These counts are distinct from source
cache hits and misses; opaque direct crops do not consult the premultiplied
source cache. The optimization is opt-in with the cache; the default renderer
remains unchanged.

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

### Reproduce cache-admission benchmark at HD

The benchmark now supports a direct HD scene-space render, not an upscale of
an encoded video, and verifies exact RGBA equivalence before emitting reports:

```sh
PYTHONPATH=. python examples/benchmark_render.py renders/benchmark-hd --hd --cache-mib 16
# For a bounded preview of the moving-camera workload:
PYTHONPATH=. python examples/benchmark_render.py renders/benchmark-hd-preview --hd --workload animated_camera --max-frames 48
```

Each cache setting runs in a fresh process. Compare the same revision, scene,
sample and Pillow version; compare timing cautiously on shared hardware.
A short sample is not evidence for full-shot or 4K performance.

A full 120-frame moving-camera comparison on a Linux x86_64 cloud worker
(Python 3.12.16, Pillow 13.0.0, NumPy 2.3.5, 9 visible logical CPUs)
compared the prior 0.3 LRU policy to the new two-touch policy with 16 MiB
enabled, on the same neutral HD scene:

| Measurement | Cache off | Prior LRU | Two-touch |
|---|---:|---:|---:|
| Profile rendering | 72.9795 s | 85.6764 s | 81.9711 s |
| Peak process RSS (excludes FFmpeg) | 95.391 MiB | 119.781 MiB | 101.094 MiB |
| Peak cached pixel bytes | — | 16,775,624 | 8,305,664 |
| Source hits / misses | — | 0 / 600 | 595 / 5 |
| Patch hits / misses | — | 0 / 600 | 0 / 600 |
| Resident cache evictions | — | 1,192 | 0 |

The aggregate exact RGBA SHA-256 was identical for all three runs:
`5b0221ed3346bf02a83ab4e6caf67f40cc39266e33cd1589275b20a461381f99`.
The two-touch run bypassed all 600 one-use camera patches, leaving only five
source intermediates in the cache and a capped 256-key history. This is a
repeatable reduction in cache churn for this workload, but the wall time and
peak RSS are single observed measurements with other agents running on the
same machine. The 4.3% observed frame-rendering improvement is not a guaranteed
speedup; in fact, the later uncached run was faster than both cached runs on
this shared machine, so leave caching disabled unless profiling shows a benefit.
The new policy can miss more early frames of a static shot because it
requires an additional exact observation before caching a patch.


### Contact calibration: tiny-cache integer translation

The original neutral contact demo has two pinned ankles, a 540×960 opaque
background, and moving articulated limbs. In a 12-frame Python cProfile
using the 1 MiB cache, affine transform plus conversion accounted for 2.263 s
of 2.579 s in frame rendering. Its background pixel buffer alone is about
1.98 MiB, so the tiny cache could not admit that source or its patch. The
integer crop path avoids unnecessary resampling without changing the image.

Reproduce with the dedicated benchmark, optionally comparing a pristine
checkout of the previous renderer:

```sh
PYTHONPATH=. python examples/benchmark_contact.py renders/contact-bench --cache-mib 1 --max-frames 24 --repeats 3
PYTHONPATH=. python examples/benchmark_contact.py renders/contact-compare --cache-mib 4 --max-frames 24 --repeats 3 --before /path/to/previous/animei
```

Three fresh-process trials per configuration, alternating previous/current
ordering on a shared Linux cloud worker (Python 3.12, Pillow 13.0.0, NumPy
2.3.5), measured the first 24 frames of the original 540×960, 24 FPS contact
scene. No video was encoded in these profile timings.

| Cache | Renderer | Median frame render | Median peak RSS | Peak cached bytes | Source misses | Evictions |
|---|---|---:|---:|---:|---:|---:|
| 1 MiB | Previous | 3.7391 s | 30.910 MiB | 339,956 | 32 | 0 |
| 1 MiB | Integer crop | 0.9136 s | 28.984 MiB | 339,956 | 8 | 0 |
| 4 MiB | Previous | 0.9547 s | 31.012 MiB | 4,191,968 | 17 | 9 |
| 4 MiB | Integer crop | 1.1851 s | 29.031 MiB | 2,413,556 | 8 | 0 |

All sampled aggregate RGBA hashes matched, including the uncached initial
profile:
`5983db6aebd54428c6e62a77cde702a6402a5a2827a614fcf7a6d5beb0569afa`.
The 1 MiB observed median decreased 75.6%, with 24 opaque crop operations
avoiding repeated oversize-source conversions; at 4 MiB resident pixel
buffers decreased 42.4% with no evictions, but median render time increased
on the shared host. These small sequential samples are not universal speed
or memory guarantees. Cache settings stay opt-in.

A full four-second CLI MP4 export of the same contact scene at 4 MiB
cache verified 96/96 H.264 frames for both previous and new renderers.
All 96 decoded per-frame FFmpeg `framemd5` lines matched exactly.
Observed total render+verification times were 6.71 s previous and 7.56 s
current; encode/render stage 6.142 s previous and 5.502 s current. Neither
timing is a controlled end-to-end speed claim. The new renderer used
2,413,556 peak cached pixel bytes versus 4,191,968 previously. The full
regression suite passed 42/42 tests, including opaque/translucent random
pixel crops, out-of-bounds mapping, source immutability, fractional affine
fallback, bounded metadata and verified MP4 export.

## Frame-authoritative audio timing and decoded continuity

A rendered recording is interpreted as contiguous samples positioned at scene
frame zero (not its container's PTS offset). The encoder resamples to modern
48 kHz AAC, resets sample timestamps, then pads with actual silent samples or
trims at the nearest integer sample to `frames × 48000 / fps`. It does not
stretch speech, infer dialogue, or silently preserve external container offsets.
For intentionally delayed narration, include actual leading silent samples in
the local recording. This contract matches sample-time-based lip cue authoring.

The MP4 uses a 48 kHz movie timescale; video and audio must start at zero and
have the expected duration to within one sample (20.83 µs). The audio stream
must be AAC at 48 kHz. Complete video decode still checks exactly the requested
number of frames; a separate error-fatal audio decode checks contiguous decoded
PCM timestamps, positive packet sample counts and total decoded samples. This
uses FFmpeg's text `framecrc` report, not an entire raw recording held in Python.
AAC's final decoded frame may contain up to 1,023 codec padding samples; the
MP4 track's verified duration controls actual playback. A timing discontinuity
is rejected even when container start and duration metadata look correct.
The verified output still publishes atomically only after both checks pass.
The CLI reports `audio_sample_rate`, `audio_timeline_samples` and
`decoded_audio_samples` (null for a silent project).

A real regression demonstrated that the previous verifier accepted a 37-frame
video whose audio started about 0.203 s late and was only 0.380 s long. Tests
now reject delayed AAC, prematurely ended audio, and a dropped range of AAC
packets whose start, duration, rate and timebase metadata match the valid
track. Other tests cover short 44.1 kHz recordings with silent padding,
long 32 kHz recordings with nonzero container starts (normalized, not delayed),
non-integer sample/frame timing, and a single 60 FPS frame.

Reproduce the original **non-musical diagnostic** (two generated noise pulses,
no protected asset, music or voice):

```sh
PYTHONPATH=. python examples/av_sync_demo.py renders/av-sync
python -m anime_engine validate renders/av-sync/scene.json
python -m anime_engine render renders/av-sync/scene.json --out renders/av-sync/proof.mp4
```

One local run: 1080×1920 at 29 FPS, 37 H.264 frames / 37 decoded frames;
video duration 37/29 s = 1.275862 s, audio PTS 0, audio presentation duration
61,241 samples / 48,000 Hz = 1.275854 s, decoded duration 61,440 samples
(includes 199 trailing AAC padding samples). Video and audio duration differ
by only 0.0079 ms. Wall time 7.36 s, peak Python RSS 46.672 MiB, excluding
FFmpeg; shared-cloud observations, not a hardware guarantee. Center pixel
measurements in decoded video confirmed the indicator was active on exactly
frames 5–7 and 21–23. Decoded PCM energy above a 2,500 RMS threshold in 5 ms
windows showed pulse starts at 0.170 / 0.720 s versus authored 0.172414 /
0.724138 s, both within 5 ms; pulse ends at 0.280 / 0.830 s, also within
5 ms. The decoded final tail after 1.0 s was exactly silent. This verifies
media timing and padded export, **not** voice recognition, lip-shape accuracy,
art quality, intentional multi-track mixing, or long-form studio production.

## Trimmed multi-shot export

A validated shot project can use the same encoder as a single scene.
The exporter resolves, validates and streams source scenes at their authored
frame rate. It renders each trimmed source frame exactly once in timeline
order, feeds a single RGB stream to FFmpeg, and encodes one H.264 MP4. It does
not export and concatenate already-compressed shot videos, which can add
generation loss or produce inconsistent cut boundaries. The usual one-frame
write, stall protection, bounded optional raster cache, complete decode and
atomic no-overwrite publication apply. The cache invalidates on a scene
switch rather than retaining raster patches from another shot.

The project manifest uses a common `canvas.width`, `canvas.height`, and
`canvas.fps`, with ordered shots each identifying a scene and optional source
`start` / `end` frame integers. Both source and destination intervals are
half-open. For example `start:2,end:14` contributes 12 frames, not 13. The
export report records these ranges explicitly; scene transforms and cels are
evaluated at original source frame time, not shifted to the beginning of a
trim. All included scenes must be silent. A scene with an audio
asset is rejected rather than silently discarding it. This version supports
hard cuts, bounded two-shot dissolves and a master recording or explicit
clip mixer, not per-shot rate changes or resumable rendering.

Original neutral two-shot diagnostic:

```sh
python examples/project_export_demo.py renders/two-shot
python -m anime_engine.timeline validate renders/two-shot/project.json
python -m anime_engine render-project renders/two-shot/project.json --out renders/two-shot/proof.mp4 --cache-mib 1
python -m anime_engine verify-project renders/two-shot/project.json renders/two-shot/proof.mp4
```

`verify-project` independently reloads the manifest and verifies a local MP4
with the expected single H.264 stream, dimensions, FPS, zero-start timing,
duration, and complete frame decode. The verification input is restricted to
an existing local file and ISO-BMFF video demuxing, not arbitrary playlists or
network protocols. It verifies structural conformance, not pixel identity or
visual quality. A same-length, same-resolution, unrelated MP4 can pass this
structural check; compare decoded source-frame content for edit fidelity.

In one shared-cloud run, the original 360×640 12 FPS wide/close proof encoded
and decoded all 24 frames (2.000 seconds). Source ranges were wide [2,14)
and close [1,13); the hard cut occurred at output frame 12, with the last wide
frame 11 and first close frame 12. Direct independent source-scene rendering
vs the decoded H.264 image for all 24 frames yielded mean absolute RGB-channel
error 1.331/255, worst per-frame mean error 1.423/255; boundary errors 1.300 and
1.381/255 respectively. The observed render+verification wall time was 5.28 s,
Python process peak RSS 25.945 MiB (does not include FFmpeg), and 1 MiB optional
cache peak cached raster buffers 921,600 bytes; shared-machine figures are
not a performance guarantee. Additional regression uses A→B→A trimmed source
ranges with independently known per-frame colors; all seven decoded frames
match the intended source frame within H.264 RGB tolerance, and cache on/off
decoded bytes match exactly. Invalid audio-bearing source scenes, altered-length
manifests, truncated MP4s, and mislabeled playlist inputs fail closed with
no overwritten output.

After the local-only verifier hardening, a repeat CLI render of the same
project produced all 24 identical decoded frame checksums. Observed elapsed
time 1.88 s, peak Python RSS 25.57 MiB, same 921,600-byte cache peak. The
machine had other active workloads, so the two timings should not be treated
as a measured speedup. The isolated regression suite passed 66/66 tests
(baseline plus the two project-export tests).


## Project master recording audio timing

Projects can retain a single authorized local PCM WAV master starting at
project time zero while all source scenes remain silent. The renderer forces
WAV input demuxing and local file access, normalizes the sample clock to
48 kHz, then pads/trims to the same frame-authoritative sample count used by
the single-scene export. It does not allocate a full decoded PCM timeline in
Python; recording decoding and silence padding happen in FFmpeg. Verification
reports both the expected presentation samples and fully decoded AAC samples.

The original `examples/project_audio_demo.py` generated the same neutral
360×640 12 FPS two-shot project and a 44.1 kHz mono PCM calibration file.
A shared-cloud CLI run encoded and decoded 24 frames in 4.26 s
(encode 3.494 s, Python peak RSS 25.863 MiB, 1 MiB optional cache peak
921,600 bytes). Independent `verify-project` returned exactly 96,000
presentation samples (2 s); 96,256 decoded AAC samples include 256 trailing
codec pad samples. In 5 ms RMS windows, the three above-threshold decoded
noise pulses were 0.380–0.440, 0.960–1.060 and 1.300–1.360 s, matching the
authored windows. Immediately before and after the 1.000 s hard cut, RMS
was 8,781 and 8,813 respectively (continuous energy across the edit). After
1.6 s the decoded tail was exactly silent. Independent RGB frame comparison
against source-frame rendering yielded mean 1.331/255, max per-frame mean
1.423/255; boundary errors were 1.300 and 1.381/255, as expected for lossy
H.264. These are modest diagnostic measurements, not proof of artistic
quality or a speedup. The 29 FPS regression checks fractional-sample
rounding, nonzero trim offsets, long-master truncation, short-master padding,
and rejection of missing/late audio even with intact video.

## Bounded two-shot dissolves with master audio

A positive incoming-shot `dissolve` consumes that many project frames by
overlapping the preceding shot's final source frames with the incoming
shot's first source frames. Both authored scene clocks advance independently.
The integer presentation count is the total trimmed shot lengths minus
overlap frames; a dissolve never inserts repeated holds or resamples source
time. The optional master recording still starts at project time zero and
is padded/trimmed to the shortened length.

The loader checks every adjacent overlap against a combined 64-million
decoded asset pixel bound (the existing single-scene pixel budget); it
retains two different scenes only during the dissolve, one outside. The
renderer releases the outgoing scene and rotates the incoming scene into
the active slot at the end without decoding it again. Repeated-source blends
share a single source raster set. The one existing patch-cache budget is
not doubled; a different incoming scene renders uncached, while the outgoing
uses the same cache as adjacent hard frames. Two output-size RGBA source
rasters and the blended output coexist briefly; additional transform/codec
memory is outside the cache budget. This is a bounded offline effect, not
a promise of real-time or low-RAM 4K playback.

Original reproducible diagnostic:

```sh
python examples/project_dissolve_demo.py renders/dissolve-proof
python -m anime_engine render-project renders/dissolve-proof/project.json --out renders/dissolve-proof/proof.mp4 --cache-mib 1
python -m anime_engine verify-project renders/dissolve-proof/project.json renders/dissolve-proof/proof.mp4
```

Observed shared-machine CLI proof: 360×640 at 12 FPS, 12+12 source frames
minus 4 overlap frames = 20 fully decoded video frames (1.6667 s). The
overlap is timeline [8,12), with incoming weights 1/5, 2/5, 3/5, 4/5.
Independent source-scene renders, blended at explicitly derived source
indices/weights and compared against all decoded H.264 RGB output frames,
had mean channel absolute error 1.352/255, worst per-frame mean 1.437/255.
Overlap per-frame errors were 1.342, 1.372, 1.391, 1.416/255; preceding
and following pure-frame errors 1.306 and 1.364/255. The 44.1 kHz original
noise calibration master retained 0.250–0.300, 0.630–0.720, 0.960–1.050 and
1.180–1.230 s pulses in 5 ms decoded RMS bins. Overlap-entry pre/post
energy was 8,796 / 8,858 RMS, exit 8,844 / 8,811; decoded tail after 1.4 s
exactly silent. Independent verification returned exactly 80,000 audio
presentation samples, 80,896 decoded AAC samples (896 allowed trailing pad).
Observed elapsed encode+verify 2.46 s, encode 1.689 s, Python RSS peak
28.207 MiB and one 1 MiB cache with 921,600-byte cache peak (not FFmpeg
memory, not a benchmark speedup).

Regression coverage checks exact fractional weights/two source clocks across
two transitions with nonzero source trims, pure frames byte-identical to
direct source renders, optional cache pixel parity, out-of-order seeks,
weak-reference release of unused scene buffers, same-source deduplication,
checkpoint round-trip, invalid/overlapping lengths and combined source
budget rejection, and a real MP4 decoded at every frame with master pulses
crossing both overlap boundaries. No external model, paid service, or
copyrighted music is involved.


## Bounded frame-aligned audio clip mixing

The optional clip mixer accepts up to eight local 48 kHz signed PCM16 WAVs
with explicit source frame trim, timeline placement, fixed gains and short
linear fades. It uses blocks of at most 4,096 stereo sample frames; sources
are read in bounded blocks and the mixer writes temporary stereo PCM directly
to disk, never capturing the full decoded PCM in Python. At 300 seconds the
temporary WAV is about 57.6 MB (54.9 MiB), removed with the render staging
directory. Source storage is bounded to 128 MiB across unique files, and clip
work is bounded to 600 aggregate seconds. Fixed concurrent gain sum ≤1
prevents intentional sample clipping. No DSP resampling, dynamic limiting,
compression or automatic loudness normalization is introduced in the mixer;
the pre-existing AAC export path normalizes sample rate/timestamps afterward.

Original reproducible CLI proof:

```sh
python examples/project_audio_mix_demo.py renders/clip-mix
python -m anime_engine render-project renders/clip-mix/project.json --out renders/clip-mix/proof.mp4 --cache-mib 1
python -m anime_engine verify-project renders/clip-mix/project.json renders/clip-mix/proof.mp4
```

A neutral original mono noise clip with gain 0.5 extends over project samples
[4,000,52,000), with 8,000 / 12,000-sample fade-in/out. An independent original
right-only stereo clip with gain 0.5 extends [28,000,80,000), with 8,000 samples
at each fade. Both intersect the visual dissolve [32,000,48,000) samples
(frames 8–11 at 12 FPS). A separate analytic calculation using source PCM
and explicit indices/weights matched all 80,000 stereo sample pairs of the
written mix **exactly**, peak absolute sample 23,584/32,768. Raw mix creation
plus validation took 0.192 s in this shared-machine short diagnostic.

A 360×640 12 FPS CLI MP4 decoded 20/20 video frames and verified 80,000
presentation audio samples (1.6667 s); 80,896 decoded AAC samples include
896 trailing pad samples. Decoded right/left RMS in the 0.80–0.90 s overlap
was 7,814/5,364 (reflecting the secondary right-only source); after the primary
ended (1.25–1.35 s), right remained 5,910 while left was exactly silent.
Initial fade-in increased left RMS from 1,540 (0.11–0.14 s) to 5,818
(0.30–0.40 s); final right fade decreased 5,910 to 1,495 (1.61–1.64 s).
Both channels were exactly silent before the clips began (0–0.06 s).
Decoded stereo persisted on both sides of each dissolve boundary, consistent
with the independently verified PCM clock. AAC is lossy and the broadband
diagnostic RMS is lower than input; tests compare actual decoded windows,
not claim byte-identical AAC sound. Observed encode+verify 1.96 s, Python
process peak RSS 27.785 MiB, usual cache peak 921,600 bytes (not FFmpeg memory).
This is a short local proof, not a 300-second throughput guarantee.

Regression checks a full 72,000-sample stereo mix against independent analytic
fade/gain calculations, 29 FPS fractional rounding and nonzero source trim,
strict rejection of malformed/truncated/escaping/unsupported WAVs and edits
which would truncate a placed clip, clip preservation through checkpoints
and portable archive restoration with byte-identical remixed WAV, and actual
decoded AAC gain/fade behavior across visual transitions. Legacy single-master
WAV and silent projects retain their existing export paths.

## Native-HD project benchmark and strict decoded video clock

Generate a repeatable, original 1080×1920 project with full-resolution
background art, transparent lighting, separate character body/eyes,
foreground, moving cameras, a four-frame visual dissolve, a hard cut, and
two explicitly placed local non-musical PCM calibration clips:

```sh
python examples/project_hd_benchmark.py renders/hd-project
python -m anime_engine.timeline validate renders/hd-project/project.json
python -m anime_engine render-project renders/hd-project/project.json --out renders/hd-project/proof.mp4 --cache-mib 32
python -m anime_engine verify-project renders/hd-project/project.json renders/hd-project/proof.mp4
```

For raster-only comparison (no video/audio encoding):

```python
from anime_engine.timeline import Project
from anime_engine.rendering import profile
from time import process_time
p = Project("renders/hd-project/project.json")
start = process_time()
print(profile(p, cache_mib=32, max_frames=36))
print("process CPU seconds", process_time()-start)
```

The 12 FPS project is 36 frames / 3 seconds. The visual timeline uses
source ranges establish [2,18), close [3,19) with overlap [12,16),
and return [16,24) starting at project frame 28. Audio render and verification
report exactly 144,000 presentation samples with 144,384 decoded AAC samples
(384 allowed trailing pad). In the baseline shared-machine render, all
36 frames were decoded successfully; 32 MiB cache peak was 21,811,200 bytes
and process RSS was 132.078 MiB (not FFmpeg memory). Every raw RGBA frame's
concatenated SHA-256 was
`6d66b647e1191953ad21732cf868cba612784315297d67e5c5ff5f5a25019b87`
in the tested environment. The neutral art demonstrates engineering
capability, not an artist-reviewed animation or real-time performance claim.

### Profile findings and a rejected optimization

A cProfile run identified Pillow bicubic affine transforms as the principal
raster cost (27.787 s self time of 33.384 s total under shared workload).
A prototype used three-channel RGB bicubic filtering only when an opaque
RGBA source was provably interior to all output samples/taps, retaining
premultiplied RGBA fallback elsewhere. In a four-transform microbenchmark
on actual HD art it took 1.14 s versus 1.51 s for the existing path and was
byte-exact. Random subpixel/shear/reflection and edge-fallback checks also
matched. However, the whole project's measurements were not consistent:

| Same fixture, 32 MiB cache | Original | Prototype |
| --- | ---: | ---: |
| First uncoded profile | 22.402 s | 23.700 s |
| Reversed-order repeat uncoded profile | 20.598 s | 23.199 s |
| Reversed-order repeat process CPU incl. hashing | 21.416 s | 23.800 s |
| First full encode+verify | 33.54 s | 29.01 s |
| First full encode+verify process peak RSS | 132.078 MiB | 130.164 MiB |

The prototype ran 31 times in the full project. There was no reproducible
end-to-end improvement, so its production code was **reverted**. The original
resampling/cache behavior remains the default. Every rendered RGBA byte
matched between the attempted optimization and baseline, as did all 36
decoded RGB frame hashes and all 141 decoded stereo PCM frame hashes
(independent FFmpeg framemd5 comparison, including packet timing). Those
results do not justify shipping the slower raster path. Shared-compute
timings fluctuate; use repeatable same-fixture measurements on target hardware,
not individual favorable timings, to assess future changes.

### Verify every decoded video timestamp

Video verification now uses native-timebase wrapped AVFrame packets in
FFmpeg framecrc instead of only counting decoded frames in a null sink.
This still fully decodes H.264, but emits a bounded text report with PTS,
DTS, duration, and tiny frame-reference packets, not full raster frames.
Wrapper CRC values are not image checksums and are ignored. Each decoded
frame's timing must match the exact rational project frame clock; a positive
reported frame duration must be exactly one frame interval. Stream start,
end, average FPS, dimensions, expected count and strict AAC timing checks
remain in force. There is no extra video decode pass.

A targeted six-frame H.264 example was remuxed with the second presentation
timestamp shifted by one-quarter frame while preserving aggregate start,
duration, frame count, dimensions, codec, and average FPS. It passes the
aggregate timing checks but the new verifier rejects its uneven decoded
frame timeline. The native-HD proof generated with the unchanged default
renderer passes the stricter verifier; the HD regression checks exact cached
and uncached pixels at representative dissolve entry, mid-blend, exit and
hard-cut frames. Verification is still structural, not authentication that
an arbitrary video depicts the intended art.


## Frame-range review export

The local `anime_engine.preview` render/verify commands use the same
frame composer and strict video/AAC verifier as ordinary project export.
A review view selects exact original project frames (at most 300 frames
and 15 seconds) and downsamples after compositing. This avoids rendering
unselected video frames and reduces encoder image size for divisors 2/4;
it does **not** reduce the size of the underlying scene rasterization,
nor is it a general rendering speedup. The optional clip mixer processes
only the selected absolute sample blocks; fade and source indices remain
anchored to the original timeline. Legacy WAV master mode resamples from
time zero before cropping the absolute sample window. Up to one tail
sample is padded/trimmed for fractional frame rates.

Reproduce:

```sh
python examples/project_hd_benchmark.py renders/hd-review
python -m anime_engine.preview render renders/hd-review/project.json --start 10 --end 31 --divisor 2 --out renders/hd-review/review.mp4 --cache-mib 32
python -m anime_engine.preview verify renders/hd-review/project.json --start 10 --end 31 --divisor 2 --out renders/hd-review/review.mp4
```

A shared-machine CLI run of the native 1080×1920 layered benchmark exported
only original project frames [10,31) at 540×960, 12 FPS, 21/21 decoded frames,
1.75 s. Dissolve range [12,16) became review [2,6); the hard cut at project
28 became review 18. The selected project audio interval [40,000,124,000)
became exactly 84,000 presentation samples and 84,992 decoded AAC samples
(992 allowed codec tail samples). Independent `preview verify` passed.
Observed encode+verify 19.65 s, encode 18.983 s, Python process peak RSS
118.207 MiB, cache peak 21,811,200 bytes (not FFmpeg memory). These numbers
are for the shorter, lower-resolution review, not a comparable full-scene
optimization benchmark or a guarantee on other hardware.

Independent decoding of all 21 review frames and comparison with separately
composed native project frames 10–30 followed by Lanczos downsampling yielded
mean RGB channel absolute error 1.466/255, worst per-frame mean 1.527/255.
At review dissolve entry/exit (2 and 6), errors were 1.441 and 1.438/255;
before/after the hard cut (17 and 18), 1.527 and 1.429/255 (expected lossy
H.264). The raw 84,000-sample stereo mix for the range was **byte-identical**
to the same interval extracted from the full project PCM mix. Actual AAC
decoding preserved both channels' nonzero energy around the dissolve
and right-only energy after the other clip ended. At the hard cut,
review-relative 1.45–1.48 and 1.52–1.54 s RMS values were respectively
0/4,295 and 0/4,452 left/right (low-level codec differences from the PCM
reference are expected). Regression coverage also checks a one-frame 29 FPS
preview whose absolute window has 1,656 samples but relative duration
requires exactly 1,655, a silent gap in a clip mix, a 44.1 kHz master
recording's absolute pulse placement/padded tail, and immutable source
frame blending when a review begins halfway through a dissolve.


## Lossless RGBA PNG sequence interchange

The standalone PNG sequence command exports a bounded frame range at native
resolution without video encoding or audio export. It keeps the source
scene/project render and optional patch cache unchanged, processes one
output raster at a time, and independently reopens every RGBA PNG before
publication. Maximum 300 frames, 256 million cumulative rendered pixels,
256 MiB PNG/index output, 1 MiB manifest. The bounded PNG sink rejects a
write before overflowing the byte budget, including during compression.
The temporary RGBA hashing buffer is bounded by a single output frame
(max 3840×3840 RGBA ≈56.25 MiB), with underlying scene transforms, source
assets, cache and Pillow allocations subject to existing engine bounds.
There is no whole-sequence pixel buffer. The separate verify command
streams the same files and compares their exact RGBA hashes with independently
rendered source frames. Data and mapping verification is stricter than
the lossy MP4 structural checks.

Native-HD reproducible proof on original transparent vector-style art:

```sh
python examples/rgba_sequence_demo.py renders/rgba-proof
python -m anime_engine.png_sequence export renders/rgba-proof/wide/scene.json --scope scene --start 4 --end 10 --out renders/rgba-proof/scene-png --cache-mib 16
python -m anime_engine.png_sequence verify renders/rgba-proof/wide/scene.json --scope scene --start 4 --end 10 --out renders/rgba-proof/scene-png --cache-mib 16
python -m anime_engine.png_sequence export renders/rgba-proof/project.json --scope project --start 8 --end 14 --out renders/rgba-proof/project-png --cache-mib 16
python -m anime_engine.png_sequence verify renders/rgba-proof/project.json --scope project --start 8 --end 14 --out renders/rgba-proof/project-png --cache-mib 16
```

Both 1080×1920 12 FPS ranges produced 6/6 independently decoded RGBA PNGs
with exact pixel hashes and nonopaque pixels in all six frames. Scene PNGs
totaled 678,485 bytes (680,984 with index); multi-shot project PNGs
1,342,371 bytes (1,345,349 with index). The first scene frame contained
1,800,215 fully transparent, 30,185 intermediate-alpha and 243,200 fully
opaque pixels; first project overlap frame contained 1,455,371 / 375,643 /
242,586 respectively. Three frames from each sequence were independently
composited over navy, cream and teal backgrounds and matched source-frame
composites byte-for-byte. A visual review confirmed transparent scene
edges and a semi-transparent shadow; project overlaps retained the existing
two-view straight-channel dissolve (visible ghosting, not a new alpha-
correct compositing transition). No claim about real-time performance or
an external editor's alpha handling is made.

Regression coverage verifies the explicit omit-canvas option with opaque
and transparent layers, exact encoded/reopened RGBA pixels and original
project source/dissolve maps, explicit video-only audio metadata, output
byte/pixel/frame budgets, exclusive directory publication even if a target
appears unexpectedly, and rejection of symlink paths, extra files,
tampered index mappings and changed PNG pixels.


## Opt-in premultiplied-alpha cross-dissolve

For transparent-image interpolation, the new `dissolve_alpha:
"premultiplied"` mode uses exact rational frame weights and integer
premultiplied-alpha/color sums, unassociating with the exact weighted
alpha before a single nearest-integer (half-up) quantization. It processes
at most 64 output rows per scratch block and retains the existing two-shot
source/caching limits. No full float raster, external model or extra
dependency is used by the renderer. This is an opt-in correctness mode,
not a speedup; all existing/default straight-channel dissolve frames
remain byte-identical. The output PNG retains normal straight RGBA,
and ordinary MP4 still discards alpha.

Reproduce on the previous cycle's original native-HD transparent art:

```sh
python examples/rgba_sequence_demo.py renders/alpha-dissolve
python -m anime_engine.timeline dissolve renders/alpha-dissolve/project.json --shot close --frames 4 --alpha-mode premultiplied --out renders/alpha-dissolve/premul.json
python -m anime_engine.png_sequence export renders/alpha-dissolve/premul.json --scope project --start 8 --end 14 --out renders/alpha-dissolve/premul-png --cache-mib 16
python -m anime_engine.png_sequence verify renders/alpha-dissolve/premul.json --scope project --start 8 --end 14 --out renders/alpha-dissolve/premul-png --cache-mib 16
python -m anime_engine.preview render renders/alpha-dissolve/premul.json --start 8 --end 14 --divisor 2 --out renders/alpha-dissolve/preview.mp4 --cache-mib 16
python -m anime_engine.preview verify renders/alpha-dissolve/premul.json --start 8 --end 14 --divisor 2 --out renders/alpha-dissolve/preview.mp4
```

The actual 1080×1920 sequence [8,14) decoded 6/6 RGBA frames including all
four dissolve frames, independently verified, 1,395,764 PNG bytes
(1,398,873 with timeline index). All 8,294,400 native pixels across the four
overlap frames matched an independent vectorized integer reference
computed directly from the original source-scene renders. The diagnostic
used NumPy for reference comparison only; the production compositor remains
Pillow + Python integer arithmetic.

Against the ideal unquantized weighted premultiplied source composite over
opaque backgrounds, measured RGB absolute channel error for 4,512,081
intermediate-alpha samples per background was:

| Background | Legacy straight-channel MAE | Premultiplied MAE | Maximum old / new |
| --- | ---: | ---: | ---: |
| Navy (16,24,32) | 20.3063 | 0.00762 | 62 / 1 |
| Cream (243,233,212) | 20.3538 | 0.01556 | 62 / 1 |
| Teal (80,125,139) | 20.3280 | 0.01487 | 62 / 1 |

The new result removes the erroneous attenuation of color where a
contributor's alpha fades, within unavoidable 8-bit quantization. The
comparison montage still shows both intended wide/close images overlapping.
This is correct cross-dissolve color behavior in the stored channel space,
not object motion interpolation or removal of artistic ghosting.

The half-resolution MP4 review independently decoded 6/6 frames at 12 FPS
(540×960, 0.5s), with the same overlap range and opt-in mode reported.
Observed render+verification 7.38s, peak Python RSS 63.566 MiB, optional
cache peak 4,012,800 bytes (not FFmpeg RAM), for this short shared-machine
diagnostic only. The MP4 is not an alpha proof; the verified RGBA PNG
sequence and independent composites are. Regressions include exact small
RGBA values, hidden RGB in transparent pixels, random rational reference
and alternate-background composites across scratch blocks, invalid modes,
legacy pure-frame parity, original source weights, edit/preview/sequence
metadata and checkpoint/bundle round trips.


## Runtime alpha-matte compositing

A native-HD rig profile of 24 original frames (indices 12–58, step 2,
16 MiB cache) identified rigid Pillow bicubic transforms as the largest
cost: 19.011 s self time of 25.616 s profile total under shared compute.
Mesh rasterization accounted for 3.112 s across 72 calls. Rather than
claim a speculative speedup on a secondary bottleneck, this revision adds
independently editable, screen-space alpha matte compositing. It factors
the same rigid/cel/mesh positioned patch generation out of the compositing
loop. Scenes without matte fields keep exact original patch/alpha-composite
ordering. The same sampled native-HD rig before and after the refactor
produced identical RGBA SHA-256
`c25f335c1ec2ed4fd4b41ed411c4af8434c7f2c857ef9614339cceccb416aa89`
and identical cache counters. Observed raster-only before/after times
25.095/24.696 s and peak Python RSS 101.027/104.344 MiB were shared-machine
observations, not a general speedup claim.

The optional matte source patch is rasterized at most once per frame and
reused for visible/masking use. Bounds are eight unique matte sources
and 16,777,216 cumulative retained matte patch pixels per frame, separate
from existing source-pixel/cache limits. A clipped target crops just the
intersecting positioned rectangle and multiplies the alpha channels
without changing straight RGB. A new crop prevents modifying a cached
patch; the compositor does not allocate a full-frame matte for each layer.

Reproduce the neutral native-HD moving light diagnostic:

```sh
PYTHONPATH=. python examples/runtime_matte_demo.py renders/runtime-matte
python -m anime_engine render renders/runtime-matte/scene.json --out renders/runtime-matte/proof.mp4 --cache-mib 16
```

The original robot body, independent animated lighting strip, separate
hidden silhouette matte and moving camera produce 1080×1920 at 12 FPS.
The actual masked MP4 decoded 24/24 frames (2s); the native video PTS
verifier and independent `verify_mp4` passed. All 24 decoded RGB frames
compared against native source rendering had mean channel absolute error
0.815/255, worst per-frame mean 0.823/255 (H.264 loss). At frame probes
5, 12 and 19 the transparent clipped lighting pass exactly matched the
independently computed screen-space alpha product. Without clipping, the
light contributed 325,424 pixels outside the independently rendered
silhouette across those three frames; with masking it contributed **zero**.
A visual before/after montage confirmed the light retained its own motion
and soft gradient while no longer spilling around the silhouette. This
is original diagnostic art and normal-alpha lighting, not photorealism
or automatic segmentation.

Observed render+verification 11.19s with peak Python RSS 78.809 MiB,
16 MiB optional cache peak 15,787,836 bytes. These are one shared-machine
fixture's measurements, not a target-hardware performance guarantee.
Regression checks alpha multiplication, immutable cache patches, independent
matte/target transforms and held cels, source visibility and reused masks,
zero-opacity and invalid/budget rejection, skinned/morph mesh mask,
selective target renders, bundle restoration and full decoded MP4.

## Opt-in source-over layer blend modes

Artist layers may opt into `multiply`, `screen` or saturating
`add` color, while default/explicit `normal` preserves the existing
Pillow source-over compositing. Nonnormal blend math uses integer
premultiplied source/backdrop contributions and one final half-up
quantization; it correctly accounts for semitransparent backdrop coverage,
not just an opaque-canvas RGB formula. It works after existing alpha mattes
and source opacity. The optional patch cache still stores independent
unblended source rasters; no backdrop-dependent result is cached or baked.
This is a new artist capability, not a raster acceleration.

At most 16 nonnormal layers per scene and 64 million cumulative nonnormal
patch pixels per frame are permitted. The compositor writes 64-row chunks,
bounding source/backdrop/output scratch independently of frame count,
and changes only the destination canvas. Existing source/patch/matte
memory limits still apply. These are stored-channel artistic blend
functions, not linear-light or HDR rendering, and no new dependencies
or external services are required.

A before/after sample of the prior representative native-HD rig
(cache 16 MiB, original main f1a6c8b vs this implementation, frames
12–22 step 2, six original frames) retained identical RGBA SHA-256
`9a0440423251f4e8240cb543b0172622ba44985191727f8b71f54008de0b13d6`,
and identical patch/source cache counters, including 8,305,664-byte peak.
Observed shared-machine raster times 9.590 / 7.808 s and Python peak
RSS 96.406 / 96.262 MiB are not an acceleration claim; no default blend
math was changed.

Reproduce original native-HD independently editable lighting proof:

```sh
PYTHONPATH=. python examples/layer_lighting_demo.py renders/layer-lighting
python -m anime_engine render renders/layer-lighting/scene.json --out renders/layer-lighting/proof.mp4 --cache-mib 16
```

The neutral original layered robot carries a multiply shadow, a moving
screen reflection and an additive glint, all clipped by its separate live
silhouette matte. `normal.json` contains the same artwork/animation/matte
with ordinary alpha compositing. A shared-machine CLI run at native
1080×1920, 12 FPS, rendered and fully verified 24/24 video frames (2s);
independent `verify_mp4` also returned 24. Observed render+verify 50.78s,
encode 49.79s, 92.043 MiB process peak RSS (not FFmpeg memory), optional
16 MiB cache peak 16,758,276 bytes. Nonnormal per-pixel Python blending
adds work; no real-time or speedup guarantee.

Independent vectorized integer composition from the original source
layer renders matched every RGB/alpha byte of three native source-frame
probes (frames 4, 12, 20, 6,220,800 pixels). The corresponding decoded
H.264 frames had mean channel absolute error 0.803/255, worst sampled
mean 0.811/255. The new blend appearance differs from ordinary alpha-over
at 728,169 pixels across the three reference frames; a before/after
montage showed the shadow retaining material detail, the sweep brightening
without flattening the white trim, and the additive glint strengthening
the highlight within the edited silhouette. This visual example is
diagnostic artwork, not a claim of photorealistic shading.

The separate exact rational-reference tests cover random translucent source
and backdrop pixels across multiple row blocks, opaque and transparent
identities, placement validation, explicit normal/default equivalence,
layer order, independently moved matte and target, source/cache immutability,
budget rejection, bundle restoration and actual full decoded MP4.

## Optional exact NumPy backend for nonnormal layer blending

The same multiply/screen/add source-over equations now have an automatic
optional vector backend. NumPy is loaded lazily only for actual nonnormal
layer blending: ordinary alpha-over scenes keep their original Pillow path
and incur no NumPy import for this feature. The scalar integer implementation
remains available when NumPy is absent, without changing scene behavior.
There is no new mandatory dependency. The existing optional `mesh` extra
(`pip install .[mesh]`) also provides NumPy if a user elects to install it;
mesh rendering itself still requires that optional dependency.

Vector strips are capped to 65,536 source pixels and at most 64 rows,
decreasing rows for wide patches. Only the overlapping nonzero-alpha
subset is expanded to unsigned 32-bit arithmetic, not a whole-image float
raster. Source-alpha zero preserves backdrop bytes (including hidden RGB).
Backdrop-alpha zero reveals the source unchanged. The largest possible
color numerator is 255⁴ = 4,228,250,625; including the half-denominator
rounding term remains below 2³². Each contribution is nonnegative and
the total bounded by that maximum, so uint32 operations do not wrap and
there is no intermediate float quantization. Source patches remain
immutable. The scalar fallback uses the same integer equation and legacy
row buffer size. Direct programmatic `blend_patch(..., backend="python")`
forces scalar for diagnostics, `backend="numpy"` requires the optional
backend, and the Scene renderer uses `auto`.

### Measured repeatable result

The previous neutral native-HD lighting scene has three independently
animated nonnormal passes, each with the original runtime alpha matte.
A cProfile run of eight original frames (2–23, step 3) on the previous
implementation showed `blend_patch` 7.796s cumulative out of 11.508s
total (68%): the measured bottleneck, rather than a speculative change
to ordinary affine rasterization.

Reproduce in fresh processes (the second command simulates an actual
unavailable NumPy import before any engine imports; use the non-mesh
lighting fixture):

```sh
python examples/layer_lighting_demo.py renders/layer-lighting
PYTHONPATH=. python examples/benchmark_layer_blend.py renders/layer-lighting/scene.json
PYTHONPATH=. python examples/benchmark_layer_blend.py renders/layer-lighting/scene.json --without-numpy
```

Four serial profiles in vector/scalar/scalar/vector order, 16 MiB cache,
same source artwork and native 1080×1920 output:

| Backend | Raster seconds, repeats | CPU seconds incl. profile hashing, repeats | Python peak RSS MiB, repeats |
| --- | --- | --- | --- |
| Auto vector | 5.488 / 3.975 | 6.502 / 4.920 | 85.699 / 85.574 |
| Scalar, NumPy unavailable | 11.923 / 11.870 | 11.871 / 11.993 | 77.699 / 77.609 |

Median observed raster time 4.731 vs 11.896 s (60.2% less); process CPU
median 5.711 vs 11.932 s (52.1% less). The higher vector RSS includes the
optional library import and bounded numerical scratch; increase approximately
8 MiB in these repeated profiles. All four runs and the pre-change profile
had exactly identical concatenated RGBA SHA-256
`867dbc86069e1d963a68225277cd78e19db19facedab2ee64996a46f01172788`
and identical cache counters. This is a repeated improvement on this
specific measured bottleneck, not a claim of faster ordinary transforms
or a target-hardware guarantee.

### Full native-HD export, with and without NumPy

```sh
python -m anime_engine render renders/layer-lighting/scene.json --out renders/layer-lighting/vector.mp4 --cache-mib 16
```

For the same actual CLI render call in a process with NumPy unavailable:

```python
import sys
sys.modules["numpy"] = None
from anime_engine.cli import main
main(["render", "renders/layer-lighting/scene.json", "--out",
      "renders/layer-lighting/scalar.mp4", "--cache-mib", "16"])
```

On the shared machine:

| Full 24-frame / 2s native-HD lighting MP4 | Encode + verify | Peak Python RSS |
| --- | ---: | ---: |
| Exact previous main, scalar | 34.48s | 87.762 MiB |
| Updated auto vector | 18.40s | 102.945 MiB |
| Updated scalar fallback, NumPy unavailable | 41.53s | 89.344 MiB |

Each CLI export verified 24/24 decoded frames, exact native frame PTS;
the auto output was independently re-verified. Auto was 46.6% faster
than the fresh previous-base full render in this observed run, and 55.7%
faster than the updated missing-NumPy render. Shared-host variance is
visible even between two scalar runs; the repeated profile CPU comparison
is the more direct evidence. Vector peak RSS increased 15.2 MiB vs exact
base, 13.6 MiB vs fallback, including NumPy library and scratch.
All three full MP4 files were byte-identical (SHA-256
`a80cbf0311a3d7f4922e18cbf2ca5c43daead1288f128c0358d38bf5fc7775e2`),
with identical rendered content and no audio tracks in this neutral
diagnostic. Independently decoded RGB24 framemd5 rows for all 24 frames
(including timestamps) also matched exactly across all three files,
SHA-256 of concatenated rows
`e575523fc28200376a255239ef8c6f8f6486fe5a23dcda42a2653b225d6ff089`.
Cache peaks were all 16,758,276 bytes.

Regressions test all 65,536 possible source/backdrop alpha pairs with
extreme/random colors including the uint32 worst case of opaque white,
each blend mode, random exact rational-reference scene tests,
multi-block offsets and source immutability, the vector scratch cap,
actual optional import failure, and full Scene rendering parity against
scalar fallback. No changed visual output or new installation requirement.


## Explorer layer-pass proof and rejected cache admission prototype

Profiled the original integrated explorer setup scene from the previous
editorial fixture (640×800 authored art, 24 FPS, articulated 80-triangle
sleeve and moving camera) directly at 1536×1920 output. A uniform scene-root
scale of 2.4 and identically scaled camera translations preserve the
authored composition; this is a high-resolution scene-space render,
not natively redrawn HD source art or an upscaled final video. Eight sampled
frames (12–33, step 3) showed 12.085s cProfile total, 8.942s in rigid
affine transform C calls, .997s mesh rasterization and .971s image
conversion. The 16 MiB cache encountered 112 source misses, zero hits,
104 evictions. Many source files are full-canvas sparse sprites.

A prototype protected recently used source buffers from repeated scans.
It reliably halved the source misses to 56, added 56 hits and eliminated
104 evictions at the same cache budget, with exact RGBA hash
`270f435dd74cbb0a1db496088beed854526fd66d74a2fbe9d88868e5d16286a0`.
However same-fixture reversed-order raster timings were inconsistent:
prototype 13.768/18.619s vs exact base 14.712/15.098s; process CPU
14.766/19.572 vs 15.928/16.066s; observed Python peak RSS around 152.7 vs
160.6 MiB. There was no repeatable end-to-end time benefit. Therefore the
cache prototype was **reverted** and the original rendering/cache behavior
remains the default. Do not infer a speedup from cache counters alone.

Instead the PNG sequence exporter now supports explicit scene-layer
selection and a separately requested hidden matte-only pass. This is an
artist interchange/review tool, not a raster optimization. Selected
passes render native frame geometry, world/camera transforms, opacity,
matte dependencies and authored layer order, and retain all verified
RGBA output/byte/frame limits. Full sequence export and ordinary MP4
paths are unchanged.

Actual direct-HD explorer pass selection, using the same setup scene:
```sh
python -m anime_engine.png_sequence export hd-setup.json --scope scene --start 12 --end 16 --layer backdrop-far --layer backdrop-mid --layer desk-back --out background-png
python -m anime_engine.png_sequence export hd-setup.json --scope scene --start 12 --end 16 --layer legs --layer torso-art --layer left-arm-art --layer head-art --layer eyes-art --layer brows-art --layer mouth-art --layer prop-glow --layer prop --layer sleeve-art --layer hand-art --transparent-canvas --out character-png
python -m anime_engine.png_sequence export hd-setup.json --scope scene --start 12 --end 16 --layer foreground-desk --transparent-canvas --out foreground-png
```

Run the same command with `verify` instead of `export` to regenerate
and verify every selected RGBA frame. The actual 1536×1920 proof yielded
four verified frames per selection: 1,796,967 background PNG bytes
(no transparent pixels), 4,202,133 character/prop PNG bytes (all frames
with alpha), and 659,597 foreground PNG bytes (all frames with alpha).
The first character frame had 1,842,624 zero-alpha, 187,313
intermediate-alpha, and 919,183 opaque pixels. Independent compositing
of background, character and foreground passes with normal alpha-over
matched the ordinary scene to maximum 1 channel level, mean absolute
RGB error .000566–.000621/255 across those four frames (normal 8-bit
grouping quantization, not an exact regrouping guarantee). The visual
review checked the transparent character/prop on navy and cream, the
separate desk pass, and the reassembled versus full shot.

A separate native 1080×1920 runtime-lighting fixture verified three
hidden silhouette matte frames ([5,8), exact RGBA independently
compared to the same visible source raster). The pass is explicit
and does not expose hidden mattes in normal rendering:

```sh
python examples/runtime_matte_demo.py renders/matte-review
python -m anime_engine.png_sequence export renders/matte-review/scene.json --scope scene --start 5 --end 8 --matte-layer silhouette --out renders/matte-review/matte-png
```

The independently rendered full-scene HD MP4 review range [12,18)
from original base and final implementation both verified six decoded
1536×1920 frames at 24 FPS. MP4 bytes matched exactly, SHA-256
`73fd5114e2b5a185adc88e3ae6dd405a0e6e9f9cb864a46c73f8e1d39f788a16`.
Shared-machine times were 22.45s/26.39s and Python peak RSS
143.926/143.191 MiB; no speed claim. The selected-layer feature is
covered by exact source/PNG tests including independent hidden matte
comparison, canonical selection order, invalid IDs, scope restrictions,
verification mismatch and omitted/default legacy metadata.

## Resource preflight (read-only)

Before a long render, inspect the real validated source art rather than infer RAM
needs from compressed PNG file sizes:

```sh
python -m anime_engine.preflight shot.json --cache-mib 0
python -m anime_engine.preflight project.json --scope project --cache-mib 16 --max-tracked-mib 256
```

The JSON report inventories each unique decoded source (shared layer/cel uses
counted once per loaded scene), file size, decoded RGBA byte count, alpha bounds,
layers and bytes outside those bounds. Assets are sorted by largest transparent
margin first. A large transparent margin is a useful lead for artist review,
**not a safe automatic crop**: registration, sprite pivots, held cels, skinned
mesh coordinates, sampling edges and transparency must remain correct. No
source or renderer is changed.

For each actual half-open timeline interval the report counts simultaneously
decoded source memory, one full RGBA output surface (three for a dissolve), and
the full configured cache reservation. Repeated edits of the same scene share
one decoded source set even during a dissolve; two distinct loaded scene files
count separately, even if they refer to the same PNGs. The largest interval is
identified in `peak`; disjoint hard-cut scenes are not summed as simultaneous
memory. Optional `--max-tracked-mib` checks this specific ledger and prints
the full JSON even on budget failure (exit 3); malformed scenes and invalid
arguments exit 2, valid reports within the requested budget exit 0.

This is a planning ledger, **not a total RSS estimate or protective OOM limit**.
It performs ordinary scene/project validation including full sprite decode.
It excludes private premultiplied mesh sampling textures, temporary decoder,
affine/raster, matte/blend, RGB conversion and encoder buffers, Python objects,
allocator overhead and FFmpeg's separate
process. Passing the ledger does not imply the scene fits in a machine's RAM.
Profile and render a short native preview to measure actual working-set use,
leave practical headroom, then verify the final output and review motion.

A measured example using the original native 1080×1920 explorer-lift source
(60 frames at 12 fps) found 22 unique full-canvas asset images:
182,476,800 decoded RGBA bytes (174.02 MiB), including 160,481,036 bytes
(153.05 MiB) outside alpha bounding boxes. In a diagnostic two-trim project
using the same source with a two-frame dissolve, eight rendered frames
produced a peak ledger of 207,360,000 bytes (197.75 MiB, cache off).
A 200 MiB ledger limit passed and a 160 MiB limit returned exit 3. The actual
eight-frame full-resolution MP4 export took 25.22 s on the shared test machine;
all eight frames decoded correctly, and independent verify passed. Actual
Python process peak RSS was 290.80 MiB (excluding FFmpeg). The gap illustrates
why an inventory budget is not a machine-memory guarantee. This test did not
modify source registration, optimize raster code or assert a speedup.

## Optional geometry-bounded mesh sampling textures

A mesh still validates and retains its original registered RGBA source and all
authored coordinates. With `ANIMEI_MESH_TEXTURE_WINDOW=1`, the private
premultiplied float32 sampling texture covers only the mesh's fixed source
vertex extent plus a conservative two-pixel
apron, clipped to the original image bounds. This is **not** a crop or rewrite
of the artist's source, not an alpha-bounds crop, and does not change mesh
vertices, UV coordinates, morphs, pivots, skin weights or layer registration.
All bilinear samples still compute the same global clamped source coordinates,
integer floors, neighboring indices, floating-point fractions and interpolation
arithmetic. Only the final integer texture lookup is offset into the smaller
backing. A guard falls back to the full original texture if an unexpected
sample ever leaves the conservative window. Meshes spanning most of the
image naturally retain nearly all of their original private texture memory.

The source vertex bound and rasterizer's small barycentric edge tolerance imply
less than one pixel of possible extrapolation from the fixed source triangle.
The two-pixel apron covers that tolerance, the half-pixel-center adjustment,
and the adjacent bilinear sample. Exact tests compare the window with the
full-texture path for fractional vertices, clipped destinations, varying
opacity, morphs, transparent pixels with hidden RGB, the 8192-coordinate
boundary, images touching the original borders, and forced full fallback.

The default (unset or `0`) keeps the original full-texture sampling path;
the extra per-triangle crop lookup is not used. This opt-in process setting is available to
ordinary scene/project exports, previews and profiles without changing the
scene JSON, artist assets, project revisions or dependency hashes. Invalid
values fail when loading a mesh. For a memory-constrained machine, use:

```sh
ANIMEI_MESH_TEXTURE_WINDOW=1 python -m anime_engine render shot.json --out shot.mp4
ANIMEI_MESH_TEXTURE_WINDOW=1 python -m anime_engine render-project project.json --out project.mp4
```

Reproduce the exact local comparison in fresh processes:

```sh
# Use the same original scene path, Pillow and optional NumPy in both runs.
ANIMEI_MESH_TEXTURE_WINDOW=0 PYTHONPATH=. python examples/benchmark_mesh_texture.py /path/to/shot.json --samples 9
ANIMEI_MESH_TEXTURE_WINDOW=1 PYTHONPATH=. python examples/benchmark_mesh_texture.py /path/to/shot.json --samples 9
# Full raw parity for a bounded scene: sample every original frame (repeat in both modes).
ANIMEI_MESH_TEXTURE_WINDOW=1 PYTHONPATH=. python examples/benchmark_mesh_texture.py /path/to/shot.json --samples 66
```

Compare raw SHA-256 only for the same source bytes, frames and dependency
versions. The benchmark includes per-frame hashes, retained mesh texture array
bytes and Python process peak RSS, but not FFmpeg process memory. Run in fresh
processes in alternating order for useful timing comparisons. Timing varies
with shared CPU and memory load; this is a measured **memory** improvement,
not a universal rendering speedup.

On the original native 1080×1920 full-body 66-frame explorer shot (four
80-triangle skinned meshes, 24 unique full-canvas RGBA assets), nine sampled
frames matched exactly in all six fresh baseline/revised processes:
`59bfd1d87835695dd50cb8958cf4cc2b2b125e057bf31bf2838b3e7b8529a4ab`.
The retained private mesh textures fell from 132,710,400 to 6,119,904 bytes
(95.39% less). Three baseline process RSS readings were 398.555, 398.309 and
398.316 MiB; revised readings were 248.500, 249.164 and 249.402 MiB (37.45%
lower median). Original decoded RGBA source canvases were unchanged.
The sampled render wall times varied markedly: baseline 8.539 / 13.149 /
17.085 s, revised 9.536 / 14.781 / 18.284 s, under concurrent shared test
work. All sampled revised wall times were higher in these trials. Full
66-frame raw runs matched every frame exactly (aggregate SHA-256
`7e0444f9ffcc67e16fc322b74e28684f69998c10328e8b900f323a64fd3cf16d`),
with process RSS 398.445 versus 264.434 MiB and sampled full raw render wall
time 94.63 versus 145.47 s. The full native MP4s were byte-identical
(SHA-256 `2d0a600687a5352fbdcc926891f843f33bc77d835b70e025bde5670360221c5a`);
all 66 frames independently decoded and decoded RGB byte hashes matched.
Actual full export peak process RSS was 401.59 versus 266.133 MiB.
The direct raster-only measurements also suggested possible extra sampling
work, so the bounded-memory mode is explicit and the legacy path remains the
default. These measured values apply to this one workload, never total host
RAM, and no speedup is asserted.

## Optional zero-origin affine source window

The renderer's rigid affine path already uses a tight **output** patch, but
Pillow's RGBA bicubic transform first converts the **entire input sprite**
to premultiplied RGBa. Native registered character art often occupies only a
small part of a full-canvas source. With `ANIMEI_AFFINE_WINDOW=1`, the rigid
path may first crop away a fully transparent right/bottom suffix of that
input, retaining the source origin at (0,0) and a four-pixel transparent apron.
The crop applies only when the retained input area is at most half the original,
so the additional crop copy is bounded. Each uncached crop is transient;
when an explicit raster cache is also enabled, its premultiplied source
window may be retained in that existing shared byte budget instead of a
full-source premultiplied image. No original source asset is modified or discarded.

This is not a general alpha-bounds crop or a change to registration. Left and
top source boundaries, all affine coefficients, output patch size, opacity,
matte, blend and output compositing semantics are unchanged. The key assumption
is an immutable RGBA source whose exact alpha bounding box was computed by
the Scene loader. Pixels beyond that bound have alpha exactly zero, not
merely very low opacity; after Pillow's premultiplication all four channels
are zero even when the artwork contains hidden nonzero RGB. A four-pixel
zero apron preserves bicubic neighbor sampling, clamping at a shortened
source boundary and outside transparent fill. No floating-origin subtraction
is introduced. Meshes and opaque/nearly-full input images stay on their
original implementation. Cached windows use the same zero-origin rule,
including exact integer crops and bicubic sampling.

Default/unset or `ANIMEI_AFFINE_WINDOW=0` preserves the legacy rendering path.
Mode `1` is opt-in; invalid values are rejected during scene load. Use it
with the default cache disabled, or explicitly opt into both the affine
window and a positive `--cache-mib`. The latter uses a smaller cacheable
source texture when eligible; default mode `0` retains the full-source cache:

```sh
ANIMEI_AFFINE_WINDOW=1 python -m anime_engine render-project project.json --out project.mp4
ANIMEI_AFFINE_WINDOW=1 python -m anime_engine render scene.json --out shot.mp4
ANIMEI_AFFINE_WINDOW=1 python -m anime_engine render-project project.json --out cached.mp4 --cache-mib 64
```

Reproduce a native project parity and timing comparison in fresh alternating
processes, using the same source bytes and Pillow version:

```sh
ANIMEI_AFFINE_WINDOW=0 PYTHONPATH=. python examples/benchmark_affine_window.py project.json --frames 0 8 16 24 32 34 42 50 60 71
ANIMEI_AFFINE_WINDOW=1 PYTHONPATH=. python examples/benchmark_affine_window.py project.json --frames 0 8 16 24 32 34 42 50 60 71
# For bounded projects, repeat with --all to compare the entire raw sequence.
```

This utility hashes each original RGBA frame (not only encoded H.264) and reports
wall time, CPU time and Python peak RSS, including source loads during the
sampled timeline. Do not interpret an identical hash as creative approval.
The mode was tested with Pillow 13.0.0; run the exact parity tests on a changed
Pillow build before relying on the opt-in. Preflight still counts the original
decoded assets, because they remain resident, and excludes transient raster
buffers. No total memory or universal speed guarantee is implied.

Measured on the original two-shot 1080×1920 explorer reaction (72 frames at
12 fps), an eight-frame baseline profile spent 14.559 s in total, 10.940 s
in Pillow affine transforms including 8.091 s in the underlying C transform.
The input-window opportunity is only the repeated source conversion, not an
alternative C interpolation algorithm or output tile shortcut. Across ten
sampled frames, 55 of 115 rigid transforms could use a window: their combined
premultiplication input (including the other unchanged transforms) decreased
from 238,464,000 to 155,679,012 pixels (34.72% fewer). The original source
canvases remained resident; no overall process RAM improvement was demonstrated.

Six alternating fresh-process ten-frame runs matched the exact raw aggregate
SHA-256 `77f2807a22d4ccb64c3d6dfdc88a8e383cf58f0b0673c00e25635cccba647386`.
Baseline wall times were 17.979 / 14.452 / 16.693 s; opt-in wall times were
12.245 / 13.632 / 19.807 s. The observed median was lower, but the third
opt-in run was slower under shared concurrent work. CPU times were likewise
mixed. Python RSS medians were 247.266 versus 247.223 MiB. These measurements
are specific to this workload; the input pixel reduction is exact, but no
repeatable end-to-end speedup or overall RAM reduction is claimed.

The complete native reaction was additionally rendered in separate processes
and all 72 uncompressed RGBA frame hashes matched individually and in aggregate:
`8059fd12557c7bd0938f573ab0d495a579a1a66729f27d09936dfb43b795d9b6`.
Full raw render wall times were 125.308 versus 124.416 s; process peak RSS
247.563 versus 247.203 MiB. Actual opt-in project export independently verified
all 72 frames at 1080×1920, 12 fps, 6 s (silent), and the MP4 bytes were identical
to the preceding baseline native export:
`c5e80bd6ad12221f65798437ed4c405cef5b43b351c944002652a9ee27f989b3`.
Independent decoded RGB aggregate also matched:
`4da26b0ff952ab4732cef9e40410f82f1dfe7217da1070a73f79aaae74dd21da`.
These results demonstrate this workload's exact output parity and source
conversion input reduction, not a creative acceptance or general speedup.

## Exact opaque-backdrop lighting blend fast path

The NumPy multiply/screen/add backend now specializes blocks whose **entire
existing backdrop alpha is 255**. This is common when lighting is composited
over an ordinary opaque background. It does not change the normal Pillow
alpha-over path, scalar fallback, partially transparent backdrop behavior,
source or backdrop colors under transparent coverage, block pixel cap or
project/source registration. Source alpha may vary; an all-zero source block
returns the unchanged backdrop. Sparse active blocks operate only on their
nonzero source pixels, and dense opaque blocks avoid fancy-index gathering.

The legacy separable source-over equation simplifies exactly for backdrop
alpha 255. With 8-bit backdrop/source channel values `Cb,Cs` and source alpha
`sa`, the result channel is:

- Multiply: `Cb - (sa*Cb*(255-Cs) + 32512)//65025`
- Screen: `Cb + (sa*Cs*(255-Cb) + 32512)//65025`
- Add: `Cb + (sa*min(Cs,255-Cb) + 127)//255`

The old denominator is `255*65025`; cancel the common factor 255, fold
the integer backdrop term out of the numerator, and retain its half-up
rounding. The reduced denominators are odd, so the subtraction form has
no half-tie ambiguity. All products fit uint32; alpha stays 255. This is
integer algebra, not an approximate shader, reduced precision or new blend
model. Tests independently compare every 8-bit source-alpha/backdrop-color/
source-color triple (16,777,216 per mode) against the unsimplified formula,
plus sparse/dense source patterns, hidden RGB, zero source alpha, mixed
backdrop fallback, immutability and the unchanged scalar implementation.

Reproduce an actual lighting-kernel benchmark from an authored project,
running the example in the chosen current or baseline engine checkout:

```sh
PYTHONPATH=. python examples/benchmark_opaque_blend.py project.json \
  --frames 0 12 24 34 37 44 50 60 72 83 --repeats 3 --batches 3
```

The benchmark samples at most 80 deterministic real NumPy input blocks,
retaining no more than 40 MiB of their source/backdrop bytes. Scene capture
is excluded from its timing. Compare exact output hashes and repeated CPU
times on the same original project; this is a kernel benchmark, not an
end-to-end export benchmark.

The original native 84-frame explorer lighting/reveal project, sampled at the
ten frames above, spent 20.487 s in baseline rendering, of which 3.212 s
was nonnormal `blend_patch` work and 2.480 s was the NumPy kernel
(Pillow affine work was still the largest overall cost). The actual project
sample produced 427 opacity-255 backdrop blocks; 127 had fewer than half
their source pixels active. Capturing every sixth block yielded 72 real
samples, 2,435,658 pixels. Replaying the **same** captured bytes three times
per batch in the same process, alternating baseline/new kernel, retained the
exact aggregate output hash
`b074b24487315fd42e66b40dff3a5616e30f68a2848d163f4037758c5604ba9e`.
Baseline kernel CPU times were 0.926 / 0.962 / 1.662 s; new kernel times
0.446 / 0.249 / 0.416 s, a 56.7% lower median for those opaque blocks.

Separately, six fresh-process ten-frame native project comparisons all
matched raw RGBA hash
`4f5b1659eddb568799c32d362effd5282ca720fe8e8a173976bce453ad27fa49`.
Baseline wall times were 18.190 / 23.564 / 25.202 s; new times were
16.348 / 19.594 / 39.919 s under concurrent shared work. These mixed full
render numbers do not establish a whole-frame speedup. The measured gain
is scoped to the opaque-block blend kernel on this workload; there is no
general host RAM or export-throughput guarantee.

A further same-process check used the already-loaded original reaction
scene, alternating only the old/new NumPy blend function for scene frames
50, 60, 72 and 83. All six raw frame aggregate hashes matched
`f6795a5495209bd7145373f98a01ea347d3ea8dc1d1d1944dc9a9f79aa9bc1bd`.
Observed baseline CPU times 25.678 / 17.222 / 18.724 s versus new
15.200 / 11.259 / 9.914 s were lower in these batches, but still affected by
shared concurrent rendering. The directly replayed same-input opaque blocks
are the useful controlled kernel measurement; no universal full-scene
improvement follows from the observed end-to-end timings.

The complete original native three-shot reveal was independently rendered
as raw RGBA in separate baseline/new processes; all 84 per-frame hashes and
the aggregate were exact:
`db06594b87b368bd5048c97333d85e99b7ccec4c972f823866705e4bc9694d80`.
The full raw runs took 313.424 versus 206.605 s wall time and used
308.473 versus 301.480 MiB peak Python RSS, respectively. Actual final
MP4 export independently decoded all 84 frames at 1080×1920, 12 fps, 7 s
(silent). Output bytes matched the preceding verified baseline MP4:
`81ffcd44a1e8afc9f757dd7dc07bc208250ea03621f9562f0f4b1664b3efc5ed`.
Independent decoded RGB aggregates also matched:
`732e1a928b6928216c35c7bc995cf2bd87c765e66b669317e46e1cc6a731dd4b`.
The final export took 317.15 s versus the prior baseline export's 182.34 s
under different shared concurrent workloads. No full-project speed or
memory reduction is claimed. Exact decode and reviewed contact sheet are
technical proof, not human artistic approval of a final production.

## Combined affine-window and bounded raster cache

Explicitly enabling both `ANIMEI_AFFINE_WINDOW=1` and a positive
`--cache-mib` now allows the existing source cache to retain an eligible
zero-origin premultiplied **window** instead of the full-canvas premultiplied
source. The original immutable registered RGBA art remains loaded. The
window uses the same alpha-zero tail, four-pixel apron, half-area threshold,
unchanged affine coefficients and unchanged output patch as the uncached
opt-in. Pure integer crops also retain the original zero-fill and
premultiply/unpremultiply behavior.

The current bound Scene owns source identities and exact alpha bounding boxes.
A window entry is keyed by source identity and its exact crop box; ordinary
full-source entries keep their original key. Existing Scene changes clear
source and patch entries and opacity metadata, and a project reopening or
source reload uses the existing validated dependency checks. Direct unbound
cache callers, assets outside the bound Scene, mode unset/`0`, unsuitable
alpha bounds or opaque/full images use the existing full-source path.
Ordinary default cache admission, eviction and patch key semantics are
unchanged. No new option silently enables a cache.

The shared pixel ledger counts actual retained RGBA/RGBa raster width ×
height × four bytes for both source and patch entries, so a smaller retained
source window consumes only its actual bytes of the same configured cache.
Counters now include `source_window_hits`, `source_window_conversions`,
`source_pixels_converted` (actual source conversion input pixels on misses)
and `source_pixels_avoided` (full minus window input pixels for conversions
that used the window). Cache hits do not perform a conversion and are not
counted as avoided pixels again. A hit or smaller conversion is not a
guarantee of less total process RAM, and cache mode still retains the
original registered source canvases and has transient raster allocations.

Reproduce a comparison on the same project using fresh processes and an
explicit cache budget:

```sh
ANIMEI_AFFINE_WINDOW=0 PYTHONPATH=. python examples/benchmark_affine_window.py project.json --frames 10 11 12 13 14 15 16 17 52 53 54 55 56 57 58 59 --cache-mib 64
ANIMEI_AFFINE_WINDOW=1 PYTHONPATH=. python examples/benchmark_affine_window.py project.json --frames 10 11 12 13 14 15 16 17 52 53 54 55 56 57 58 59 --cache-mib 64
```

Compare the same source bytes, frame hashes, cache budget and Pillow
version. The original native registered dialogue project, sampled at those
16 frames across the two shots, produced exact RGBA aggregate hash
`84348f85bb093443bb9e5e17853406edb9eefed7e2bb7449b8962334d5e62b90`
with the legacy uncached/cache paths and the combined opt-in.

At 64 MiB, the legacy source cache had 200 misses/0 hits and 190 evictions.
The combined opt-in had 33 source misses/155 hits (74 window hits), 1
eviction and 18 exact patch hits. Actual converted input pixels fell from
317,846,400 to 32,068,318; the latter includes 14,133,482 source input
pixels avoided specifically by window conversions, while repeated cache
and patch hits account for the additional avoided conversion work.
The measured peak retained pixels were 67,020,000 versus 65,965,220 bytes,
both inside the same 67,108,864-byte cache budget. At 16 MiB the sample
still thrashed (200 misses/0 hits, 208 evictions); window conversion
input nonetheless fell from 317,846,400 to 205,265,778 pixels. This is why
the benefit depends strongly on the actual scene and cache budget. An
artist on a memory-constrained machine should start uncached, compare a
representative range and inspect measured RAM rather than assume either
cache setting is universally faster or lighter.

Repeated alternating fresh-process runs of that 16-frame sample retained
these exact cache counters and RGBA hashes. At 64 MiB, legacy wall times
were 22.927 / 32.540 / 24.800 s versus opt-in 22.335 / 24.931 /
21.726 s, observed median 24.800 versus 22.335 s; CPU median 25.194
versus 22.553 s. Observed Python RSS median was 294.004 versus
269.551 MiB at the same cache budget. The uncached sample was lower
at 230.480 MiB. At 16 MiB, the repeated wall times were mixed
(37.445 / 45.500 s legacy, 30.654 / 51.364 s opt-in), and median
RSS was almost the same. Shared-load timing and the particular source
working set make these workload-specific observations, not a universal
speed or RAM claim. The cache counters and conversion pixel reductions
are exact.

The newly authored native decision portrait (1080×1920, 24 fps) was
also sampled at source frames 54–61 after its art revision was frozen.
Uncached, legacy 64 MiB cache and opt-in 64 MiB cache all matched
aggregate raw SHA-256
`049f5d9f420741eba7a4037b68aa3dbc520f888b61fd7514b95b72290db4cc1b`.
At the same cache budget, source misses/hits changed from 96/0 to 12/72,
evictions 97 to zero, patch hits zero to 18, and converted input pixels
150,628,800 to 11,821,173 (92.15% fewer). Retained byte peaks were
67,020,000 versus 57,558,492. One same-scene observation had 15.868
versus 6.736 s wall time, with process RSS 293.723 versus 278.078 MiB;
uncached RSS was 237.680 MiB. Treat this individual timing only as
supporting evidence, not a relative speed guarantee. A real native
four-frame range preview [54,58) using the opt-in cache independently
decoded all four frames at 1080×1920, 24 fps.

The entire original two-shot 108-frame dialogue project was then rendered
as raw RGBA in separate legacy-uncached and opt-in-64-MiB-cache processes.
All per-frame hashes and the full aggregate matched exactly:
`b2c225b7ca68879d853ca2de4a0ac0b658a8a2306222e2a57b30fef016909abc`.
Full raw wall times were 212.066 versus 171.540 s and Python peak RSS
231.098 versus 274.602 MiB. These runs use different cache modes and shared
machine conditions; they are not isolated universal speed or memory
comparisons. Actual native opt-in MP4 export independently verified all
108 frames at 1080×1920, 24 fps, 4.5 s, with exact 216,000 audio
presentation samples (216,064 decoded AAC samples including codec padding).
It was byte-identical to the previous verified uncached baseline MP4:
`d122e47c2c79b39965935b804fc0c61e3102d112049d0afcc0173b08b513674f`.
Independent decoded RGB and decoded PCM aggregate hashes also matched,
respectively `52b6c81ea5fda5537729e7f5e52dc9420ee3df8db34cb1dba9e37e8510380920`
and `ba989b4f8e4bbbfe1c2a1e072a9c1c84c5484e2d0d74c0fac8734ce939749c4a`.
The actual opt-in full render's retained cache peaked at 66,462,020 of
67,108,864 budget bytes, with 1,224 source hits, 46 misses, 563 window
hits, 12 evictions and 132 patch hits. Its Python process peak RSS was
276.926 MiB, excluding FFmpeg. This is measured renderer/cache behavior
on original local source art, not a guarantee about a different
workstation or a claim of human artistic approval.

### Optional scan-resistant source-cache admission

A dense layered scene can have more active premultiplied source buffers
than the selected cache budget, even with transparent-tail affine windows.
If the same layers are visited in the same order every frame, ordinary LRU
may evict the earliest sources just before they are needed again. Use the
`profile` source miss/hit, conversion pixel and eviction counters to diagnose
this; a large cache with zero source hits is not evidence of reuse.

For this specific pattern, try a separate opt-in policy:

```sh
# Baseline windowed LRU at the same explicit cache budget
ANIMEI_AFFINE_WINDOW=1 ANIMEI_CACHE_SCAN_RESISTANT=0 \
  python -m anime_engine profile shot.json --cache-mib 64 --start 36 --max-frames 12
# Scan-resistant admission, no budget increase
ANIMEI_AFFINE_WINDOW=1 ANIMEI_CACHE_SCAN_RESISTANT=1 \
  python -m anime_engine profile shot.json --cache-mib 64 --start 36 --max-frames 12
# Optional actual render (choose a fresh output)
ANIMEI_AFFINE_WINDOW=1 ANIMEI_CACHE_SCAN_RESISTANT=1 \
  python -m anime_engine render shot.json --cache-mib 64 --out shot-guarded.mp4
```

The flag is `0` by default; a cache with no positive `--cache-mib` is
still disabled. It is independent of the affine window flag; use `0`
for ordinary full-source conversion if desired. The exact transformed
source and patch keys, Pillow sampling, opacity and compositing are
unchanged. Only admission/eviction order changes.

The policy protects a resident, scene-owned source conversion while its last
access remains within the preceding 128 managed source-transform accesses.
A new source or repeated patch is admitted only if enough unprotected
LRU entries can be reclaimed to fit the **existing** shared byte budget and
128-entry cap. If not, it renders normally without retention; it does not
partially evict useful buffers on a failed admission. Stale source entries
become eligible for eviction after 128 intervening managed accesses, and
all source-protection metadata is discarded at scene rebinding. There is
at most one access timestamp per resident immutable source, not an extra
pixel pool or unbounded history. Unbound direct callers keep ordinary LRU.

This is an intentionally simple scan-resistant policy, not a global optimal
cache: early frequently used sources can take precedence over later costly
ones, and a phase change can briefly bypass or delay the new working set
until old sources age. Exact patch admissions can be blocked under hot-source
pressure. Measure the actual scene; disable it when the baseline already
has useful patch reuse or better throughput. The cache counters
`source_pressure_bypasses` and `patch_pressure_bypasses` show those admission
refusals, and `source_protection_keys` remains within the entry cap. Source
conversion counts include misses that were rendered without retention.
Neither pixel budget nor protection metadata is a total-process RSS or
host-memory guarantee.

Measured native example (original 5-second layered-light character scene from
the v0.27 proof, scene JSON SHA-256
`7a681e291ca8c2b302f0d71ab5e93e5e4803db4bf58a7a10610086723569ce26`):
12 consecutive frames `[36,48)` at 1080×1920 and 24 fps. Fresh processes
with no cache, ordinary 64 MiB full-source LRU, 64 MiB windowed LRU and 64
MiB windowed scan resistance all produced native RGBA SHA-256
`64e97db95666e0b93359443045ee63ebb7fbbff86298b037fae52a11064a8ea4`.
In three repeated samples the counters were exactly reproducible:

| Mode | Source hits / misses | Evictions | Input pixels converted | Peak retained bytes |
|---|---:|---:|---:|---:|
| Full-source LRU (one sample) | 0 / 228 | 217 | 400,125,600 | 67,020,000 |
| Windowed LRU | 0 / 228 | 213 | 257,967,636 | 66,864,892 |
| Windowed + scan-resistant | 172 / 56 | 0 | 90,168,203 | 62,074,412 |

The scan-resistant policy bypassed retention on 36 source misses and kept
20 recent source entries. That is 65.0% fewer source conversion input pixels
than windowed LRU for these frames, without increasing the selected cache
budget. No patch hits occurred in either mode for this moving camera.

Actual wall times (three alternating fresh-process runs with other shared
engineering workloads present) were 24.845/21.102/19.851 seconds windowed
versus 20.741/16.736/41.561 guarded. Timing was mixed and the last sample
ran during additional full-render work; **no general speed-up is claimed**.
The corresponding Python peak RSS observations were 365.168–365.301 MiB
versus 364.391–364.492 MiB, while the uncached sample was lower at 305.809
MiB. Do not equate the improvement in conversion counts or retained bytes
with a reduction in total memory or render time. The guard trades bounded
retention and fewer repeat conversions against potential admission pressure.

A separate actual 3-shot native v0.28 candidate source (medium, separately
composed close insert, then medium reaction; cuts at frames 40 and 80)
was sampled around both cuts: `[37,43)` and `[77,83)`. The twelve
individual RGBA hashes and aggregate
`2bdcad0ea759c248e74b5a8baa2b8b3c86116910c47da95ed1b08f6db1e7842c`
matched independently uncached, windowed 64 MiB, and windowed + guarded
64 MiB. At both actual cross-scene rebindings, the previous cache's retained
bytes, source-protection key count and access clock returned to zero before
loading/using the new scene; the return to the original medium scene started
fresh rather than retaining obsolete caches.

In that one sample the guard cut source input conversion pixels from
143,668,266 to 70,740,115 (50.76% fewer), increased source hits from 22 to
97, and reduced evictions from 120 to 18. Patch hits were 24 versus 27.
The retained peak was the same 67,097,892 bytes, under the 67,108,864-byte
budget. Guarded elapsed time was *worse* in the shared environment (43.997
seconds versus 32.099); Python RSS was also higher (415.613 versus 410.582
MiB, with uncached 347.598 MiB). This establishes source-work reduction and
correct reset behavior, not a universal runtime or memory improvement.

Complete original layered-light scene CLI proof: with the guard and 64 MiB
cache, all 120 native H.264 frames decoded at 1080×1920/24 fps (5 seconds,
no audio). The MP4 was byte-identical to the independently generated
ordinary baseline MP4, SHA-256
`824722f1dde08afcb5a26e4c59c920e75dfa72f5d08b42566b0471087019b1d9`.
Independent raw RGB decode of both files produced 746,496,000 bytes each
with the same SHA-256
`08c37ee17b2acb3852bc9bbcf95c8a5698566b258cc6f5a9ff7a16a38f0277b6`.
The complete guarded render recorded 1,744 source hits, 372 misses, 129
evictions, 128 patch hits, and 657,985,300 input conversion pixels; compared
with the previous windowed-only full render's 2,504,427,816 conversion
pixels, this is 73.7% fewer source pixels converted. Its retained peak
was 67,106,648 of 67,108,864 bytes, with 16 protection records at finish.
The guarded runtime (332.05 s) and Python process RSS (371.781 MiB) were
observed under shared load; no broad speed or total memory claim follows.

Separate from H.264 encoding, two independently launched `profile` runs
hashed all 120 uncompressed RGBA frames. Uncached ordinary rendering and
windowed + guarded 64 MiB both gave exactly
`ee01fb182180f412e543ea3913a3a30f92938c849b7747c1d8e038daf7bb92a1`.
The guarded raw run reproduced the same 1,744/372 source hit/miss totals
and 657,985,300 conversion pixel count as the complete MP4 run. Uncached
raw elapsed 424.176 s/RSS 304.973 MiB; guarded 230.400 s/RSS 368.891 MiB.
These complete raw runs had different concurrent workload conditions, so
the elapsed difference is an observation, not an attributable speed claim;
the exact byte parity, cache ledger and reduced conversion-work counters
are the reproducible evidence.

### Optional exact held-frame compositor reuse

Some animation shots intentionally hold an identical evaluated pose and
camera for many frames. The ordinary raster cache can reuse transformed
source patches, but still composes the full scene every frame. A separate,
explicit opt-in skips repeat composition only for **exact** evaluated states
in the normal renderer/profile workflow:

```sh
# Find actual repeated composition work on a selected native scene.
ANIMEI_FRAME_REUSE=0 python -m anime_engine profile shot.json --cache-mib 0 --start 0 --max-frames 16
ANIMEI_FRAME_REUSE=1 python -m anime_engine profile shot.json --cache-mib 0 --start 0 --max-frames 16
# Normal verified encoding still emits every required frame and keeps the
# original frame rate, timing, audio and all cut intervals unchanged.
ANIMEI_FRAME_REUSE=1 python -m anime_engine render shot.json --out held-review.mp4
ANIMEI_FRAME_REUSE=1 python -m anime_engine render-project project.json --out held-project.mp4
```

The flag defaults to `0`. It is independent of `--cache-mib`,
`ANIMEI_AFFINE_WINDOW`, and `ANIMEI_CACHE_SCAN_RESISTANT`; it can work with
no pixel-patch cache at all. The direct `Scene.frame` / `Project.frame` APIs
and specialized layer passes remain unchanged. The internal render/profile
wrapper owns one previous full RGBA result, capped at 16 MiB (a native
1080×1920 RGBA frame is 8,294,400 bytes). This is **separate** from the
existing selected patch-cache budget. Oversized output or an unknown render
wrapper bypasses it. No pixel buffer or old decoded scene is added to an
unbounded cache. A different evaluated state discards the old result before
rendering another.

Reuse is conservative, not a time threshold or approximate similarity
check. It requires the same immutable loaded scene identity and same shot
ID epoch (even hard cuts back to the same source reset the hold), exact
bit representations of evaluated camera channels, every layer's evaluated
world matrix and inherited opacity after IK, the currently selected mouth
or held cel image identity, animated mesh morph weights, loaded bind
matrices and layer/source/matte/blend relationships. Null and hidden layers
are included. Scene assets, rig topology, and loaded artwork are immutable
while a render operates, as in the existing raster cache; this is not a
mutation-aware public editing cache. The previous scene identity is weakly
referenced, so it cannot retain a prior decoded scene at a shot change or
mistake a recycled object identity for a valid hit. The project uses its
ordinary checked source paths and source loading/rebinding lifecycle before
a reuse hit; the wrapper does not weaken existing source validation. Each
dissolve frame bypasses reuse and resets the retained state, including
same-source overlaps. Unknown render wrappers and oversized output fall
back to ordinary rendering. Supported ordinary PreviewRange outputs use
the same source-range mapping and fixed downsample size.

The renderer reports `frame_reuse` counts only when enabled: requests,
reused, rendered, signature checks, bypasses and peak retained pixel bytes.
Each frame is still emitted and fully verified by the existing encoder,
including audio sample timing. No frame-rate manipulation, interpolated
substitution or presentation-time change occurs. The private saved result
is read only by the existing profile hasher or encoder; callers of direct
frame APIs do not get a mutable shared image. Patch-cache counters reflect
only frames actually composed under reuse, and its separate byte ledger is
unchanged. A dynamically moving scene can spend extra time evaluating state
and see no hits; measure the actual workload. The new one-frame bound is
not a total-process RSS or host-memory guarantee.

Measured original native scene sample: the existing lockbox insert source
(full scene source, not the trimmed project shot) has 34 bit-exact consecutive
held states at frames 1–34. Six final-code independent samples of source
frames `[0,16)` at 1080×1920, 24fps, without the existing patch cache, all
had identical native RGBA SHA-256
`371ae52c019541e040014f206a5082e51cf446d3cb7f94e2a1b79cfc1556eec2`.
All three enabled runs reused 15 results and rendered one. Baseline elapsed
14.844/14.567/23.855 seconds versus 1.401/1.490/1.698 seconds enabled under
shared engineering load. Python peak RSS for these particular runs was
149.855–149.859 MiB baseline versus 142.781–143.109 MiB enabled. The retained
result was exactly 8,294,400 bytes. In a separate one-pair 64 MiB patch-cache
sample of the same held frames, the same raw hash and 15 reusable states
were verified, elapsed 34.037 versus 3.804 seconds, Python RSS226.859 versus
212.734 MiB. These are measured savings **for the exact held frames**;
the separate cache budget and possible transient memory are not bounded by
that observed RSS.

An actual moving native decision portrait source (frames `[54,62)`) had
zero reused frames in two enabled samples. All four runs matched identical
native RGBA SHA-256
`049f5d9f420741eba7a4037b68aa3dbc520f888b61fd7514b95b72290db4cc1b`.
Timing was mixed (baseline19.644/13.718 seconds; enabled15.501/14.775),
with no compositing reduction. The extra evaluation and retained result
can be wasted on continuous motion, so keep the default if there are no
holds.

The actual three-shot lockbox project uses the close-insert source trim
`[40,80)`, so those 34 exact opening source holds are **not** included in
its final project edit. The project instead has seven exact opening
medium-shot holds. Independent samples of 15 full native project frames
(0–8, 39–41, 79–81) were pixel-exact by individual RGBA hashes with reuse
on/off, including both scene cuts, under the same 64 MiB windowed and
scan-resistant patch-cache setting. Seven requests reused and eight rendered;
observed wall 27.981 versus 25.877 seconds and Python RSS413.562 versus
410.559 MiB, a single shared-load observation rather than a general project
speed claim.

The new original full-body courier scene (native 1080×1920, 108 frames at
24fps) provided a deliberately difficult continuous-motion case. Its entire
exact-state scan found **zero adjacent bit-exact holds**, even in the nearly
still opening. Twelve independently evaluated native sampled frames
0/1/2/3/4/37/39/44/48/73/101/104 matched individually with reuse on/off,
all 12 composed normally. Under the same 64 MiB windowed/scan-resistant
cache budget, the single shared-load sample elapsed 5.134 versus 7.009
seconds; Python RSS479.168 versus 488.266 MiB. Enable this feature only for
workloads with measured exact holds; no generic speed or memory improvement
is implied by the feature.

The complete actual lockbox timeline additionally rendered and independently
verified all 120 H.264 frames at 1080×1920/24fps/5 seconds, silent, with the
existing windowed/scan-resistant 64 MiB patch cache and held-frame reuse.
It was byte-identical to the independent earlier full-project original MP4,
SHA-256 `4830f3f0a149edebe121ce9f4d7ff9f949631df104a7deaa22841f3354f802ba`.
The full render reported 7 reused / 113 composed requests; the timeline
still presented every 120 frames. Measured peak retained frame bytes
8,294,400 and existing patch-cache peak bytes 67,106,896 were within their
respective separate limits. Observed wall 229.69 seconds and Python RSS
413.898 MiB under shared workload are proof telemetry, not a comparison
or throughput guarantee.

Independent complete native lockbox insert *source scene* proof (all 120
source frames, including the held opening): ordinary uncached and opt-in
uncached profile runs produced identical uncompressed RGBA SHA-256
`624e86456d24c588fc6a89e8c5655628c26ca41129402498a6970cabdcd0f70c`.
Enabled reported 34 reused / 86 composed frames. Full raw elapsed was
204.917 versus 207.323 seconds, CPU197.089 versus190.414 seconds and Python
RSS149.973 versus151.102 MiB under changing shared-workload conditions.
The clear held-only work reduction does not imply a reliable full-scene
wall-time or total-memory gain.

Two separately encoded full native source MP4s were byte-identical SHA-256
`181c53e46bf655b516f73aebb0213b53a8c384b5b98501c91c9fb27c297e863b`.
Each fully verified 120/120 frames at1080×1920,24fps,5 seconds (silent).
Separate FFmpeg RGB decoding yielded 746,496,000 bytes each, identical SHA-256
`5c186df2cb6ed0488ec4980fe7e567ed264d79f571f8f216d8250ce58b63d649`.
The actual enabled encoder likewise reported 34 reused/86 composed requests,
8,294,400 peak retained frame bytes, no additional patch cache. Its measured
elapsed 212.79 seconds versus preceding baseline273.60; Python peak RSS
162.992 versus163.844 MiB. Those runs occurred with different concurrent
workloads, and the complete raw elapsed result above was mixed. Exact state
hits, byte parity and bounded memory accounting are the reproducible evidence;
choose opt-in based on the actual scene's hold count, not an assumed speed-up.

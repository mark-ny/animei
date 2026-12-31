# Compare two complete encoded project renders

`render_compare` samples exact uncompressed native RGBA across renderer presets. To check the **complete decoded video and audio** from two already rendered project MP4s, use this additional local comparator:

```sh
python -m anime_engine.render_equivalence project.json \
  --baseline ordinary.mp4 --candidate guarded-mesh.mp4 \
  --out full-comparison.json
```

Select two independent ordinary local H.264 MP4 files rendered for the same **complete** project (not partial previews, not URL references). The tool takes a contained snapshot of the explicit project dependency closure and bounded private copies of both movies. It rejects the same file/inode selected twice, symlink paths, invalid dimensions/codecs/frame counts, non-frame-aligned timestamps, audio clock error, failed/truncated decodes, and detectable source/input changes. It uses the existing independent project verifier to check all decoded video PTS and audio timing, then streams actual decoded RGB24 frames and PCM16 bytes and records exact SHA-256 values. The source and selected input movie bytes are rechecked before an atomic new JSON report is published; temporary media copies are removed.

## Output and interpretation

- `baseline` and `candidate` describe each actual selected movie's encoded byte count/hash, exact rational video/audio track start and duration (plus native time base), size/FPS/frame count, decoded RGB24 byte count, aggregate digest and per-frame digests in absolute project-frame order.
- For actual audio, the independent decode records channel count, sample rate, number of decoded PCM sample frames, byte count/digest, effective presentation sample count, AAC codec padding and digest of only the presentation PCM prefix. Both the presentation samples and *all* decoded samples including padding are compared. A silent project has null PCM fields, not fabricated zero samples or an assumed silent track.
- `comparison` reports exact RGB equality and zero-based indices of all differing frames; exact normalized track-clock equality (timebase representation can differ while exact rational timestamps agree); exact whole decoded PCM and presentation-only PCM equality; encoded file byte identity separately. `equivalent` requires exact RGB, full decoded PCM if present, and normalized track clock to agree. Two movies can have different container bytes but decode identically. Audio padding/content differences can make full equivalence false even if presentation PCM matches.
- Entire equivalent, valid comparison writes report and returns CLI exit 0. Two valid but different movies still write a truthful negative comparison report and return exit 3, allowing a workflow to identify mismatch frames without mistaking a negative result for success. Invalid input, stale source, cap or decode errors return exit 2 with no report. Existing outputs are never replaced.

This is exact equality **after decode** of the two selected H.264 RGB outputs and AAC-to-PCM outputs, not uncompressed original RGBA or original pre-AAC PCM parity. Existing `render_compare` covers selected native source RGBA, and the lossless native master covers exact native RGBA/PCM over bounded intervals. The structural verifier confirms the selected files match project clocks; selecting a matching-length but unrelated movie is not authentication of creative source origin. To assess optimization safety, compare output from actual independently executed baseline and candidate renders of one unchanged validated project. No artist approval, editor import compatibility or cross-platform decoder equality is implied.

## Bounded operation

- Whole project at most 360 frames, 15 seconds and 768 million native pixels per movie; each MP4 file at most 128 MiB, report at most 2 MiB. The tool covers up to 360 native 1080×1920 frames (746,496,000 native pixels) at 24 fps; higher resolutions consume the pixel budget sooner, but is not an arbitrary long-video comparator.
- RGB is hashed one native frame at a time and PCM one MiB at a time; only bounded frame digests are retained, not full decoded video/audio. Existing structural verifier and separate decoding use local FFmpeg/ffprobe, fixed regular-file inputs, file-only protocols, bounded I/O stalls and per-stream total decode deadlines.
- Private source and movie copies need temporary space in addition to the original files, and FFmpeg uses its own memory. This is not a total system RAM bound. No source edit, remote URLs, arbitrary execution, downloads, uploads or default renderer changes.

Use `render_compare` for diagnostic cache work and memory observations, then render complete baseline/candidate movies with the desired explicit existing preset (keeping exact same source, native size, FPS and renderer settings) and run this tool. Record separately measured render telemetry rather than using decode equality as evidence of a speed or RAM improvement.

## Complete original native observatory proof

The earlier `render_compare` sample covered only 12 native frames of the original observatory place/release project. This check uses **all 120 frames** at 1080×1920, 24fps, five seconds, with the five authored articulated mesh variants, moving camera, stage lighting and no audio on this particular project. Source revision `1bc75c9308af6a77f0992d86d401b094cb2f09d643ac5d3d5036886645e476d9`. In addition to the earlier ordinary 64 MiB cache render, two independent actual native encodes used the same full project and unchanged renderer, one with guarded-window-mesh64 and one with uncached-window-mesh.

```sh
ANIMEI_AFFINE_WINDOW=0 ANIMEI_CACHE_SCAN_RESISTANT=0 \
ANIMEI_MESH_TEXTURE_WINDOW=0 ANIMEI_FRAME_REUSE=0 \
python -m anime_engine render-project project.json --cache-mib 64 --out ordinary.mp4

ANIMEI_AFFINE_WINDOW=1 ANIMEI_CACHE_SCAN_RESISTANT=1 \
ANIMEI_MESH_TEXTURE_WINDOW=1 ANIMEI_FRAME_REUSE=0 \
python -m anime_engine render-project project.json --cache-mib 64 --out guarded-mesh.mp4

ANIMEI_AFFINE_WINDOW=1 ANIMEI_CACHE_SCAN_RESISTANT=0 \
ANIMEI_MESH_TEXTURE_WINDOW=1 ANIMEI_FRAME_REUSE=0 \
python -m anime_engine render-project project.json --cache-mib 0 --out uncached-mesh.mp4
```

All three complete native encoded MP4 files were byte-identical (1,845,526 bytes): SHA-256
`a591fc7acd4449c055393d27705600874bbbdba06fba4e24eb85e68e3962b9d7`.
The actual comparator, run separately for each candidate against the original ordinary file, independently decoded every frame and verified exact normalized PTS, timebase1/12288, start0, duration5 seconds, all120 frame digests identical, zero differing frames, 746,496,000 decoded RGB24 bytes per movie aggregate SHA-256
`353fc0ae8f0143c57c648fceb3ed64a646b96b84bd19628bc9f6c9393b0809f9`.
A separate direct FFmpeg raw decode of the guarded candidate produced the same digest. Both comparison reports matched exact receipt checksum
`cac50bc9c4ce8c5e612106e19a272f6c7da0d7489fc9d7c702c44fae179adbcd`.
All files are structurally verified. PCM is null because this source is silent. The focused tests separately exercise independently encoded fractional-FPS source with actual calibration PCM and verify both AAC presentation prefix and full decoded PCM, and valid different visual/audio streams yield a negative result.

Measured full-render worker telemetry:

| Explicit existing preset | Python process peak RSS | Cache evictions | Source hits | Converted source pixels |
|---|---:|---:|---:|---:|
| ordinary 64 MiB (prior run) | 564.449 MiB | 1,986 | 0 | about 2.682 billion |
| guarded-window-mesh 64 MiB | 383.297 MiB | 42 | 1,569 | 20,182,313 |
| uncached-window-mesh | 308.949 MiB | none | none | not tracked by a cache |

Guarded run retained 67,096,016 peak cached bytes and had 263 patch hits; the uncached run had no patch cache. These are actual whole-project observations, not extrapolations of the earlier sample. Separate render timings were prior ordinary approx150.4s, guarded104.06s and uncached180.64s, under different concurrent workloads; **not a controlled speed benchmark**, no general speed claim. In this one original project, existing opt-in window modes used lower measured Python worker RSS and guarded cache accounted for substantially less source conversion work. Uncached windows trade away the cache and may reduce this measured worker memory further at runtime cost. The measured RSS excludes encoder children and doesn't guarantee total host RAM, user Lubuntu performance, any other scene or 4K operation. Default settings remain unchanged; use actual source-specific measurements and confirm full decoded equivalence before adopting a preset.

## Complete original four-shot courier story with speech

The wider bounded comparison covers the complete previously rendered native courier story: 238 frames at 1080×1920, 24fps (119/12 seconds), 493,516,800 native pixels per movie. The original locally synthesized dialogue already belongs to this source; no new voice generation or external assets were used. The four source shot and audio dependencies matched the earlier cleanroom story byte-for-byte; the project revision selected by the comparator is `ddff39ea9bab1f07fc6a68c3a68d36f4d3f9321ed7bf83cef6842090697903eb`. The earlier independently rendered full baseline was reused from the cleanroom evidence, not its 12-frame diagnostic preview. A fresh full guarded-window-mesh64 rendition used the same native timeline and encoder with the documented environment and cache settings above.

The complete independent comparator passed, including every native frame and the actual stereo AAC audio:

| Evidence | Both complete movies |
|---|---|
| Encoded H.264/AAC MP4 | 2,464,302 bytes, exact SHA-256 `c19c51dd29c3c172ef5757fb7e3621062ca96365b483243fe6464474419ea17e` |
| Decoded RGB24 | 1,480,550,400 bytes, SHA-256 `a23c31b2f03c7be1cc401655821d5dcb2d10babe958750594bc668662427f43e` |
| Frame digest comparisons | 238 matched, 0 different |
| Decoded stereo PCM16, 48 kHz | 476,160 samples/channel, 1,904,640 bytes, SHA-256 `a9a6f1d6ae5afe925211ad807c0f418b75d714cafde8021383c58415d6513d19` |
| Presentation PCM prefix | 476,000 samples/channel, SHA-256 `09ec08798504f2736beed8f48a767c561ee3a92c01d956e014dd4b73887ac1e1` |
| Trailing codec padding | 160 samples/channel, identical decoded bytes as part of the complete PCM digest |
| Track clocks | Both start zero; both duration 119/12 seconds; video timebase 1/12288, audio timebase 1/48000 |

Receipt checksum: `b82e15c6de38c27bf9ed0ed4cc66d70e64b19b5c04cf7763d89bf465086db2e9`. The comparator completed with exit 0 after independent structural and RGB/PCM decodes. The equality is specific to these selected two encoded outputs; it does not guarantee that arbitrary presets reproduce identical source pixels or audio.

Measured separately, the earlier cleanroom baseline used no cache, had 482.188 MiB peak Python render-worker RSS and 459.85 seconds reported render time. The fresh guarded-window-mesh64 run used 369.516 MiB peak Python render-worker RSS, retained 66,971,564 peak cached bytes, evicted two entries, had 298 patch hits and 2,035 source hits, converted 47,603,601 source pixels and took 173.65 seconds reported render time (177.31 seconds including setup). These were separate runs under different concurrent workloads, with different cache settings. They are **not a controlled speed comparison**, do not measure FFmpeg child RAM or entire system RSS, and do not guarantee the same resource use on another project or computer. The actual prior and new rendered files were identical; the verifier's wider envelope does not change any renderer defaults.

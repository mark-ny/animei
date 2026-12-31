# Native lossless QuickTime editor intermediate

The normal MP4 renderer is a delivery codec (H.264/YUV420p and AAC), and the existing PNG sequence is a lossless image interchange without audio. This optional local tool creates a **single native QuickTime MOV intermediate with exact decoded RGB or RGBA pixels and exact normalized PCM audio**. It uses the locally installed FFmpeg QuickTime Animation codec (qtrle, run-length encoding), not a new external service. It does not replace the default MP4 render path or claim that every video editor imports this codec or its alpha correctly.

```sh
python -m anime_engine.lossless_master export project.json \
  --range 52 60 --pixel-format rgb --out lossless-edit-master

python -m anime_engine.lossless_master verify project.json lossless-edit-master
```

Choose the half-open absolute project interval you want to hand to an editor. For an explicitly alpha-bearing source use:

```sh
python -m anime_engine.lossless_master export transparent-project.json \
  --range 7 13 --pixel-format rgba --out alpha-edit-master
```

- RGB mode is the default, encoded as qtrle RGB24. Every evaluated source pixel must have alpha=255; the tool refuses nonopaque source rather than implicitly discarding/flattening the alpha channel. There is no chroma subsampling or YUV conversion along the lossless RGB path.
- Explicit RGBA mode encodes qtrle ARGB and verifies decoded bytes converted only to RGBA byte order. It preserves actual authored alpha and hidden RGB under zero alpha, including existing dissolve behavior; no alpha is invented for an opaque project. The report records the number of actual nonopaque frames and each frame's alpha extrema. Transparent compositing uses the authored straight RGBA values, not an unrequested premultiplication.
- If a master recording or clip mix exists, the actual absolute project sample interval is normalized with the same 48 kHz PCM16 rules already used by the audio review/mixer. Master source channel count (mono/stereo) or the existing mix's stereo channel count is retained. The final PCM interval has the exact relative frame-duration sample count: independent nearest-sample rounding of absolute endpoints can differ by one sample, explicitly trimmed or zero-padded at the tail as the existing preview clock specifies. There is no AAC or codec padding. Losslessness means exact decoded PCM16 **after normalization**; resampling or conversion from a master with a different sample rate/bit depth is not preservation of those original raw samples. The original audio remains untouched. Silent projects contain no audio stream.
- The MOV movie and video track timescale is the least common multiple of integer project FPS and 48,000. This preserves exact rational frame durations (including 29 fps) instead of quantizing them to a millisecond. PCM track uses 1/48,000. Exact decoded video and audio packet PTS/durations are verified in addition to hashes, dimensions, stream count, codecs and frame/sample count.

The new output directory holds only:

- **master.mov** — actual lossless qtrle QuickTime Animation video, with PCM audio when present. Independent FFmpeg raw decode must reproduce the SHA-256 of every native input frame and the complete normalized PCM sample window before publication.
- **master.json** — exact source closure and semantic revision fingerprints, native size/FPS/range, per-frame project index, decoded pixel SHA-256 and alpha extrema, audio sample rate/channel/interval/relative-tail adjustment/PCM SHA-256, output file SHA-256 and verified stream/clock facts. Verification rereads the explicit source, actually recomposes native frame hashes and regenerates the normalized PCM, copies the bounded MOV to a private local file, independently decodes pixels and audio again, and checks its receipt and source bytes. A receipt is integrity evidence, not a cryptographic signature or creative approval.

## Editor and resource limitations

QuickTime Animation RGB/ARGB with PCM is an intermediate suitable for software that explicitly supports qtrle MOV. Actual import behavior, color management, alpha interpretation, performance and feature support in a particular editor are **not verified** here. Try a short file in your own editor, check compositing over a test background and the audio duration, and use the existing PNG sequence/PCM workflow if it cannot import this codec. Do not mistake a transparent source for transparency support in a playback app. This output is not a compressed sharing video, HDR/color-managed interchange, or a substitute for testing final delivery.

Bounds: 1–120 frames, at most 15 seconds, at most 64 million actual native input pixels (e.g. a short 1080×1920 range), 256 MiB final movie, 2 MiB report, existing contained project source/asset/audio limits. Video streams through bounded single-frame buffers; exact hashes are retained, not the full rendered movie in memory. FFmpeg is given a file-size stop request; the exporter verifies the exact final size and rejects any truncated/oversize result. Temporary encoder output, a contained source snapshot, a verification copy and normalized audio require additional local space; this is not a universal RAM/disk usage prediction or throughput guarantee. Use shorter ranges on a low-memory machine.

No source paths are accepted from the report as executable instructions. Only the explicitly selected validated local project closure and contained fixed media paths are used; no URLs, arbitrary command parameters, downloads, editor plug-in installation or uploads. Output must be a fresh local folder and is published atomically only after the actual codec, pixel, PCM, timing and source checks pass. Abort leaves the original project intact. The existing default PNG/MP4/frame-job behavior is unchanged.

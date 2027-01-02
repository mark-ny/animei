# Constant-gain PCM mix blocks

Project exports and range previews use a bounded local stereo PCM16 mixer for up
to eight clips (voices, owned recordings, effects). The engine still processes
4096 timeline samples per block, with exact nearest-sample mapping and optional
fades. The constant-gain interior fast path is always available in standard
Python; it has no extra dependency, configuration, cache, or model service.

For a block wholly outside both fade intervals, avoid the per-sample envelope
call and channel-position arithmetic. Use two strided channel lists in the
existing accumulation order (mono weights are reused for both channels; stereo
weights remain separate). Multiplication and addition keep the original
binary64 rounding order; final Python round-to-even and PCM16 saturation are
unchanged. Boundary blocks still run the original fade equation. All temporary
lists and array slices are bounded by the current block, not duration or clip
count. They may use somewhat more scratch memory than the scalar loop.
Source identity, file guards, clip headroom, file-close/error cleanup and the
range/absolute sample clock are untouched. No public API or manifest format
change.

## Verification

On a local Linux x86-64 Python 3.12 benchmark, 45 seconds at 29 fps, eight
overlapping 40-second mono/stereo PCM48k clips at gain 0.125 and 1-second
fade-in/out, using deterministic nonmusical test samples:

| Measurement | Previous | Block fast path |
|---|---:|---:|
| Median wall time (three interleaved runs, seconds) | 20.204 | 11.575 |
| Median process CPU time (seconds) | 20.057 | 11.539 |
| Median peak Python RSS (KiB, excluding encoder) | 16,608 | 17,024 |
| Profiled sample envelope calls | 15,360,000 | 794,624 |

Mix generation used 42.7% less median wall time in this fixture. RSS was about
2.5% higher at the median. Exact output WAV (all six repeated runs and both
profiled runs): 8,640,044 bytes, SHA-256
`28b0adeba7a42b5ad8ef3f96eabbe9f69ff0fde034feeff4225590d656c31ee7`.
The measurements exclude video rendering and depend on host, workload and
Python implementation; not a general export speed or memory-saving guarantee.

An actual `python -m anime_engine render-project` on native 1080x1920, 29fps,
29-frame, two-scene animated calibration project with a 3-frame dissolve and
two overlapping mono/stereo source noise clips produced identical complete
MP4 bytes with the previous and candidate mixers. FFmpeg independently
decoded every RGB frame and PCM sample; output SHA-256 matches:

- MP4: `b1ac195e344312bea8a4a280d2b794450bdaac107131ed22a9682512bd1d4925`
- RGB24: `93f226a2188e413fcc809b359a9f884658bd7a96c7b9ea5947b4f2e11610cb7a`
- PCM16: `89874e45b663f516e910c4455fdbf363ccb6154b2ce3dce8a81e446e87f02b4d`

Both reports verified 29 native frames and 48,000 timeline samples
(48,128 decoded AAC samples including container-controlled tail padding).
The RGB test is a renderer calibration, not finished storytelling artwork.

Regression tests compare the exact original scalar accumulation equation,
including signed extremes, non-dyadic gains, overlapping signed values,
mono/stereo, offset positions and fade boundaries; full and absolute range
WAV bytes match the scalar oracle. Existing native audio, preview and source
identity tests remain applicable.

```sh
PYTHONPATH=.:tests python -m unittest -v test_audio_mix_fast_path test_project_audio_mix test_project_preview test_render_source_identity
```

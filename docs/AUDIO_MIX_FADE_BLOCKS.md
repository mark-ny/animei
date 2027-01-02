# Bounded variable-gain PCM mix blocks

The v0.64 constant-gain fast path described in [AUDIO_MIX_BLOCKS.md](AUDIO_MIX_BLOCKS.md)
remains unchanged. Fade-heavy clips now avoid repeated scalar function calls and
channel-position arithmetic as well. For each existing bounded mix block, an
exact gain list is initialized to the clip gain; only samples inside each fade
are recalculated. The fade-in calculation precedes the fade-out calculation,
using the original division-before-multiplication order. Separate channel
accumulations preserve overlap order and binary64 rounding. Mono shares the
same weighted values across channels.

There is no linear approximation, resampling change, new dependency, public
API, recipe format, encoder option or external service. Scratch arrays/lists
are bounded by the existing 4096-sample block; they do not scale with clip
duration. Input validation, source identity checks, exclusive output creation,
cleanup after failure, absolute project sample ranges, sample mapping, final
round-to-even and saturation are unchanged.

## Measurements

Compared with exact baseline v0.64 (commit
`eb93b4c71ac8ae24822ca0d82c3d913bde29394c`), using Linux x86-64 Python
3.12.16 and eight overlapping 4-second mono/stereo PCM48k clips in a 7-second
29 fps project. Every clip uses two-second fade-in and fade-out at gain 0.125;
this deliberately stresses fades instead of the already optimized constant
interior. Inputs are reproducible pseudorandom nonmusical test samples.

| Three interleaved runs | v0.64 | Variable-gain blocks |
|---|---:|---:|
| Median wall time (s) | 1.712 | 0.735 |
| Median process CPU time (s) | 1.664 | 0.734 |
| Median peak Python RSS (KiB) | 16,688 | 17,152 |

Observed median wall time was 57.1% lower in this fade-heavy fixture, with
about 2.8% higher median RSS. Host load varied during the runs, and the
measurement excludes rendering and encoding. This is not a universal export
speedup or memory-saving claim. All six output WAVs were exactly 1,344,044
bytes with SHA-256
`6f75b1279cffcb9218324e83b42bf49eda159a6d4d12b58061e42e8169c25bbf`.

## Native verification

Both versions actually rendered the same original native 1080x1920, 29 fps,
29-frame, two-scene abstract animation with a three-frame dissolve, fractional
frame/sample boundaries, overlapping mono/stereo noise tracks, and adjacent
fade-in/fade-out envelopes covering each track. FFmpeg 7.1.6 independently
decoded every RGB frame and PCM sample. Both versions produced the exact same
complete MP4, RGB24 and PCM16 hashes, respectively:

- MP4: `6042062fa729b483a41781ee7b8529d9d1ea43113936fdbd74c4ada28b2eeb1d`
- RGB24: `93f226a2188e413fcc809b359a9f884658bd7a96c7b9ea5947b4f2e11610cb7a`
- PCM16: `cc189af68128e46f4a833238c1d9d0d0b5ca3837081f5108e5baa64026d4acd3`

Both export reports confirmed 29 native frames and 48,000 timeline samples
(48,128 decoded AAC samples including encoder tail padding). The fixture is
a calibration, not a finished anime scene. No external art or music was used.

Focused suite: 20 tests passed, including the independent scalar float
accumulation oracle, adjacent/one-sided fade boundaries, offsets, mono/stereo
layouts, signed extreme values, non-dyadic gains, exact absolute-range PCM
bytes, real preview rendering, and stale/mutating-source rejection.

```sh
PYTHONPATH=.:tests python -m unittest -v test_audio_mix_fast_path test_project_audio_mix test_project_preview test_render_source_identity
```

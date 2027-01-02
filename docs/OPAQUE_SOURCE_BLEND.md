# Exact opaque-source / opaque-backdrop blend specialization

The optional NumPy implementation reduces intermediate arrays for an actually
opaque source over an actually opaque backdrop in the existing multiply and
screen blend modes. The source's first, last and middle alpha values are cheap
negative probes only. The entire bounded block still has to be all 255 before
the narrow-integer path runs. This does not infer opacity from colors or use
source metadata, so antialiasing, transparent edges, mattes, and opacity
animation continue to use the existing general equation. The existing add
mode, nonopaque backdrop path, normal Pillow compositor, scalar fallback,
input validation, encoder and source-identity checks are unchanged.

For opaque source and backdrop the integer denominator cancels from 65025
to 255. The exact half-up results are

- multiply: (Cb * Cs + 127) // 255
- screen: Cb + (Cs * (255 - Cb) + 127) // 255.

An intermediate numerator is no more than 65152, so uint16 is sufficient;
no floating-point operation or changed quantization is involved. Existing
bounded vector scratch blocks remain capped at 65,536 pixels. The uint16
RGB temporaries reduce array element width, not necessarily total process
memory (other buffers/decoder/encoder dominate).

The existing full opaque-backdrop test exhausts all 256³ source alpha and
channel triples in each mode against an independent integer equation. Added
tests cover odd-size bounded patches, source byte immutability, a mixed pixel
that is not at one of the cheap-probe positions, and scalar/vector parity.

For reproducible local measurement, compare exact source checkouts using
`python tests/bench_blend_uint16.py --baseline BASE --candidate CANDIDATE --out NEW_FOLDER`.
It generates original abstract RGBA fields with changing source crops and
nonmusical calibration PCM; runs the same full native-size blend operations
and guarded 1080×1920/29fps MP4 render; verifies all decoded frame/PCM hashes
and source bytes. The auxiliary same-process diagnostic
`PYTHONPATH=. python tests/bench_blend_uint16_paired.py BASE NEW_FOLDER/fixture`
alternates only the two exact opaque-backdrop kernel implementations inside
the same actual `blend_patch` call, using one available CPU where affinity is
supported. It is not a whole-export benchmark. Keep both measurements and
raw run variability; report only the workload actually measured.

## Measurement on the cycle-64 synthetic fixture

The accepted implementation is the narrower second attempt. The first
attempt also specialized mixed-alpha add and used a complete scan for
multiply/screen before early rejection. Its exploratory five-pair direct
test showed +14.89% mixed-screen wall time; an additional 20-pair diagnostic
showed +11.44%. Its native export median was 15.87s versus 15.97s.
It was held, despite byte-identical native output. Add and mixed-alpha
arithmetic were restored and cheap source-alpha probes introduced.

For the final narrow version, 20 alternating same-process one-core pairs
at native 1080×1920 dimensions gave the following medians. Times include
the actual bounded Pillow/NumPy blend-patch operation, not image loading:

| Workload | Baseline | Narrow | Change |
|---|---:|---:|---:|
| Opaque multiply | 97.20 ms | 75.00 ms | −22.84% |
| Opaque screen | 84.10 ms | 69.79 ms | −17.02% |
| Mixed multiply | 89.68 ms | 90.99 ms | +1.46% |
| Mixed screen | 92.52 ms | 92.16 ms | −0.39% |
| Unchanged add control | 79.80 ms | 95.41 ms | +19.56% |

The unchanged control reveals considerable wall-clock job variability.
The paired median ratio estimates for opaque multiply/screen were
−22.03%/−14.91%; mixed multiply/screen −5.50%/+3.18%. Do not infer a
universal speed increase or an add-mode regression from these noisy
observations. The exact add math and fallback paths were retained.

Three further alternating full native-render pairs on the same original
abstract overscan scene (two opaque grading blends, one translucent add,
29 animated frames at 1080×1920 and 29 fps, 1 second calibration audio)
gave baseline seconds [19.45, 19.14, 18.89] and narrowed seconds
[16.19, 16.94, 15.35]. Median wall time 19.14→16.19s (−15.41%);
encode median 17.364→15.578s (−10.29%). Process-only peak RSS
121.328→121.371 MiB (+0.035%); this is not a system memory claim.
Every complete MP4 was byte-identical, decoded 29 frames with equal
per-frame RGB SHA-256, equal decoded stereo PCM SHA and 48,128 decoded
samples including codec padding (48,000 authored). The full raw RGBA
profile hash for all 29 frames was likewise identical before/after:
`49bb6d8dfff54afd1fd72c8014c4b5d1078ec8c0a0b208b202119d677a016739`.
All fixture input hashes were unchanged. Measurements apply only to this
specific synthetic grading fixture and environment; not arbitrary anime
shots, arbitrary hardware, or the baseline default normal-alpha path.

All nine focused tests passed, including the independent exhaustive
opaque-backdrop reference, the new narrow parity tests, existing art
blend/matte composition, and input budgets.

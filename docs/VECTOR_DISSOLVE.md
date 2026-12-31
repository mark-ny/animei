# Optional native premultiplied dissolve acceleration

A project using `dissolve_alpha: "premultiplied"` can opt into an exact bounded NumPy implementation of the existing rational dissolve. The default scalar implementation, ordinary cuts, straight-alpha dissolves, overlap validation, audio mix and encoder are unchanged. This is not optical-flow in-betweening or a new creative transition.

With NumPy already installed (the existing optional `mesh` extra), use:

```sh
ANIMEI_VECTOR_DISSOLVE=1 python -m anime_engine render-project project.json --out vector.mp4
```

`ANIMEI_VECTOR_DISSOLVE=0` (the default) keeps the original scalar calculation. If NumPy is unavailable, or a direct API raster exceeds the vector block width or is empty, this option falls back to the scalar implementation. An invalid flag is rejected when a premultiplied dissolve is invoked. The flag does not add a required dependency or cache, or allow larger project dimensions, transition durations or asset budgets.

The implementation crops consecutive strips with at most 65,536 pixels per vector block. Both fully opaque inputs use unsigned 16-bit weighted RGB with the same half-up rule after cancelling common coverage. Mixed-alpha blocks use unsigned 32-bit weighted coverage and color numerators, divide by exact (not quantized) weighted alpha, and write transparent black wherever final alpha quantizes to zero. For denominator `d <= 121`, weighted coverage is at most `255*d`, and weighted RGB at most `255*255*d`; all these intermediates and rounding offsets fit their chosen types. No floating-point approximation, hidden-color shortcut or altered input bytes. Scratch scales with the bounded block, not frame count; both full source frames and the output remain necessary. NumPy's own import/runtime memory and the renderer/encoder are not bounded by that block size.

## Original native artwork kernel check

The reproducible benchmark fixture is `examples/project_hd_benchmark.py`, an original layered robot in a workshop. One original rendered wide/detail pair at 1080×1920 (fully opaque) and one translucent original glow/foreground pair on the same native canvas were dissolved at weight 7/13. After the NumPy import, three alternating scalar/vector runs on each pair measured process CPU time around the dissolve itself. All six native RGBA digests for each pair matched exactly:

| Native 1080×1920 input | median scalar CPU (s) | median vector CPU (s) | same RGBA SHA-256 |
|---|---:|---:|---|
| Rendered opaque wide/detail | 2.0055 | 0.0671 | `39cc0b18ebe53f2f2b27ec63e608d9d6b9aaea6f72a64867ce7869bd1dcde9b4` |
| Original mixed-coverage glow/foreground | 1.0898 | 0.3317 | `288d6bb9711f15c5ade5e74380d5f12f27f6154963695f2e317c68be17122bbe` |

NumPy 2.3.5, source-specific local observations, with other tasks active. The range of measured vector mixed-coverage CPU samples was 0.179–0.650s; do not interpret the medians as universal speedups or estimated full-render acceleration. These isolate the arithmetic after source rendering; the full fixture test below includes source rasterization, project mixing, video encoding and verification.

Focused tests cover valid reduced rational denominators through 121, transparent and nearly transparent coverage, opaque and mixed RGBA, bounded strips and partial tails, untouched inputs, opt-in fallback, direct widths and empty rasters. Existing rational math and actual project encode tests passed with both explicit flags.

## Complete native video and audio benchmark

Recreate the source in a new, private local folder using the existing original benchmark generator. Only the shot trims and dissolve are revised; the existing calibration PCM (non-musical test signals), layered artwork, moves and audio envelope stay unchanged. From the repository root:

```sh
python -m examples.project_hd_benchmark /tmp/animei-vector-proof
python - <<'PY'
import json
from pathlib import Path
p = Path('/tmp/animei-vector-proof/project.json')
d = json.loads(p.read_text())
d['shots'][0]['end'] = 24
d['shots'][1].update(end=21, dissolve=12, dissolve_alpha='premultiplied')
(p.parent/'dissolve-proof.json').write_text(json.dumps(d, indent=2)+'\n')
PY
# Run sequentially in fresh processes, with identical remaining settings.
for flag in 0 1; do
  ANIMEI_AFFINE_WINDOW=1 ANIMEI_MESH_TEXTURE_WINDOW=1 \
  ANIMEI_CACHE_SCAN_RESISTANT=1 ANIMEI_COMPACT_RENDER_ASSETS=1 \
  ANIMEI_FRAME_REUSE=0 ANIMEI_VECTOR_DISSOLVE=$flag \
  python -m anime_engine render-project /tmp/animei-vector-proof/dissolve-proof.json \
    --cache-mib 64 --out /tmp/animei-vector-proof/render-$flag.mp4
done
python -m anime_engine.render_equivalence /tmp/animei-vector-proof/dissolve-proof.json \
  --baseline /tmp/animei-vector-proof/render-0.mp4 \
  --candidate /tmp/animei-vector-proof/render-1.mp4 \
  --out /tmp/animei-vector-proof/full-comparison.json
```

Measured three-shot project's 36 frames at 1080×1920, 12 fps, 3 seconds, contain a 12-frame premultiplied dissolve on timeline frames [10,22). Validated 15-file source revision `198424bfab63ac23b521ae098eefa394a5077f3d4ebd0948736264b10453d78d`, manifest SHA-256 `4e03fbac2756b1a32f0168989fa14bc0bfe1f559549f98cff00846d6e78a9a53`. Two independently executed actual CLI renders (v0.44 base scalar vs new vector) were byte-identical, and independent full project comparison matched all video frames and audio samples:

| | Both complete movies |
|---|---|
| Encoded MP4 | 810,932 bytes; SHA-256 `8797b3bede646421c9edfa4d73449b88f505604979ba803a741e734f9eafb8a0` |
| Decoded RGB24 | 223,948,800 bytes; SHA-256 `6a31e6377da2b82db96d81e4b307ac409c3302cc3f58aee15d38ea5b661afe05`; zero of 36 frames differ |
| Complete decoded stereo PCM16 at 48 kHz | 144,384 sample frames (577,536 bytes); SHA-256 `1afac2a835ccc5490b9e54181084bdbf71a21fb72baf4bb4483dcb3ceb02493c` |
| Presentation-only PCM | 144,000 sample frames; SHA-256 `7e238705ee831aa0f55c1cb9f93582b63885e764da86ce946a4a82e5c1ce12d2`; identical 384 extra codec padding samples in complete PCM |
| Track clocks | Both start zero, duration exactly 3 seconds; video timebase 1/12288, audio 1/48000 |

The complete comparator recorded exact RGB, full PCM including padding, presentation PCM, track clocks and encoded byte identity (receipt `78dde473e1f1e39775a775a3993d5e50b049bec4e0527dc7e3651fe6b49f942a`). This encoded equality does not replace the direct native RGBA tests above; H.264 itself is lossy.

| Whole CLI run | Scalar | Vector |
|---|---:|---:|
| Wall elapsed including setup, independent full verification (s) | 89.997 | 60.350 |
| Waited child user + system CPU (s) | 99.743 | 70.439 |
| Python render-worker peak RSS (MiB) | 104.332 | 113.508 |
| Waited child observed maximum RSS (KiB) | 373,244 | 373,328 |
| Peak cached pixel bytes | 13,926,532 | 13,926,532 |

The vector candidate completed about 32.9% sooner in this particular sequential run (approximately 29.4% less waited-child CPU), with somewhat greater measured Python worker RSS; waited child peak RSS was similar. Background tasks varied between executions. The fixture deliberately includes a one-second crossfade occupying one-third of its output frames; a hard-cut-only project cannot benefit and a different scene may see a different result. This is neither a controlled machine-wide benchmark nor a memory-reduction guarantee. The optional path was also tested with mixed-coverage native RGBA, but real fixture project backgrounds in this complete MP4 proof are opaque. No new creative-quality, 4K, user-machine or studio-readiness claim.

# Guarded direct scene rendering

The ordinary local `macro-anime render scene.json --out clip.mp4` path
previously retained decoded source images/cues but only compared its audio
path before publication. An already validated scene could silently publish
stale images or a replaced recording even after an observable source edit.

Now the Scene loader captures device, inode, byte count, nanosecond mtime and
ctime first for its manifest, each unique local image (including held/mouth
cels), cue document and recording. The image decode also checks the opened
descriptor before/after conversion. Validation and ordinary direct scene
MP4 export check those exact captured identities, not a new identity taken
from files after their pixels were already loaded. Local source aliases are
checked against their original resolved paths. Project validation reuses this
same read-time snapshot and retains alias mappings so an alias retarget to an
existing dependency cannot silently escape its render-boundary checks.

A detected edit, deletion or retarget aborts before publication, discards the
temporary candidate and keeps any existing output intact. Rendering code,
pixel/sample math, encoder options and atomic no-overwrite behavior are
unchanged. No source files are copied or hashed by this new metadata check;
the checks add bounded stat/resolve work and small per-dependency metadata.

These checks are **not a cryptographic content authentication or filesystem
transaction**. They don't promise detection of a mutation after the final
check; editing while rendering is unsupported. A metadata-only change can
conservatively require reopening. These changes protect the ordinary direct
Scene/Project/PreviewRange MP4 paths at render boundaries, not arbitrary
custom wrapper classes or every artist/preview output in the engine.

## Verification

Pure regression cases (no FFmpeg needed) exercise a mutation during image
decode/cue load, same-size edits with restored mtime to each captured source,
deletion, alias retarget, stale-project snapshot and an injected prepublication
edit. The native regression changes a cue only after genuine encoder/decode
verification and requires no published MP4 or private temporary candidate.
For the unchanged source parity fixture, run an isolated pair of native CLI
exports including full decoded RGB24 and PCM16 hashes and encoded MP4 hash:

```sh
python -m unittest discover -s tests -p 'test_scene_render_identity.py' -v
python tests/bench_scene_identity_paired.py --base /path/to/previous-checkout \
  --candidate . --out /path/to/new-proof-folder --pairs 2
```

The paired fixture is synthetic native 1080×1920, 24fps, two seconds,
articulated transformed layers, held expression cels and nonmusical calibration
noise. Timings are observations on a controlled setup, not a speed improvement
or memory guarantee.

### Controlled cycle-65 proof

Two alternating native CLI pairs completed on the same unchanged synthetic
sources under the ordinary `render` command (48 frames each). All four MP4
files were byte-identical and their entire decoded RGB24 and PCM16 streams
matched, including the effective audio sample clock. The actual native
mutation regression failed on the previous checkout (it published instead
of raising), and the guarded checkout rejected that same edit after a real
encode/decode verification. A second native regression preserves the bytes
of a previously verified export when a stale scene is rejected before
encoding. The controlled timings (base median 29.766s, guarded median
26.987s) are recorded only as observations; this change targets correctness
and does not claim rendering speedup.

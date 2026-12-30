# Local Linux toolchain acceptance

Animei is an agent-first local Python engine, not a complete desktop
animation application. This guide is intended for a small Linux workstation
(such as Lubuntu) and a trusted local/offline installation. It does not
install software automatically, download packages, execute third-party
installation scripts, upload assets or require a remote model.

## Requirements and manual installation

- Python 3.10 or newer.
- Pillow >=10.4 and <14.
- FFmpeg and its matching ffprobe on PATH, with libx264 H.264 and AAC
  available for the existing renderer. Obtain trusted binaries or the
  corresponding operating-system packages.
- Optional NumPy >=1.26 and <3 for mesh rendering and vectorized layer blend
  acceleration. Ordinary rigid/cel animation does not require NumPy.
- Optional Rhubarb: an already-installed executable you explicitly trust.
  Animei never attempts to download it or search for an arbitrary executable.

Keep an isolated virtual environment. For a genuinely offline installation,
obtain trusted wheels compatible with your Python version and machine
architecture in advance; a local engine wheel alone does not bundle Pillow,
NumPy, FFmpeg or Rhubarb. Example user-run commands:

```sh
python3 --version
python3 -m venv ~/animei-env
. ~/animei-env/bin/activate
# Replace /path/to/wheelhouse with the folder of your trusted local wheels.
python -m pip install --no-index --find-links=/path/to/wheelhouse macro-anime-engine
# For deformation/mesh workflows, install the optional mesh dependency:
python -m pip install --no-index --find-links=/path/to/wheelhouse 'macro-anime-engine[mesh]'
python -m anime_engine --version
```

If the OS lacks Python's virtual-environment support or FFmpeg, arrange
installation of the relevant trusted OS packages first. The doctor only
reports missing or broken requirements; it does not invoke a package manager.
Use `python -m pip show Pillow numpy macro-anime-engine` in the same activated
environment when troubleshooting a version mismatch.

## Doctor: dependency checks and a real tiny render

```sh
# Ordinary 2D/cel readiness and a real local H.264/AAC encode/decode.
python -m anime_engine.doctor

# Require the optional NumPy backend and exercise a tiny actual mesh.
python -m anime_engine.doctor --require-mesh

# Inventory only; no encoding or external executable invocation.
python -m anime_engine.doctor --check-only

# An explicit trusted local Rhubarb path is checked for executability only.
python -m anime_engine.doctor --check-only --require-lipsync \
  --rhubarb /absolute/path/to/trusted/rhubarb
```

The doctor checks the selected Python interpreter and the engine version.
A source checkout without installed package metadata is permitted; a
distribution/module version mismatch is reported. Pillow and optional NumPy
are imported and their numeric release versions checked against package
requirements. The FFmpeg/ffprobe PATH checks only establish an executable path;
their actual codec/decode capability is tested by the smoke render. Missing
NumPy is not a blocker for basic animation unless `--require-mesh` is set.
An explicit Rhubarb path must be absolute and executable; no recognizer binary
is run, and no claim about actual speech recognition is made. To validate a
specific trusted installation later, use the existing `macro-anime lipsync`
workflow with your own authorized speech recording.

The smoke test creates a fresh temporary 64×96, 12 fps, four-frame original
project, including simple authored motion and a nonmusical PCM calibration
track. It checks the ordinary preflight ledger (16 MiB tracked budget),
does a real H.264/AAC export, then independently verifies complete decode,
all four video frames and the exact 16,000 audio presentation samples. In
mesh mode it also renders an actual moving two-triangle mesh. The tiny project
and output are cleaned up; no personal files are read or written. On Linux
the separate worker and its encoder process group are terminated on timeout.
Default timeout is 60 seconds; `--timeout 1..120` sets another bounded limit.

Status and exit code:

- `smoke_passed` (0): required local dependencies and the tiny render
  passed. Review the detailed frame/audio/resource report.
- `dependencies_checked` (0): required inventory checks passed, but no
  render or decode was requested. This is not video readiness verification.
- `blocked` (2): missing/incompatible required dependency or failed
  smoke. The JSON `failed_checks`, `smoke` and `actions` fields describe
  what to check next. An invalid explicitly supplied Rhubarb path also blocks
  even if the dependency was otherwise optional.
- A missing optional backend may be listed with an action while the basic
  smoke still passes.

The output contains only local environment capability observations. The
reported physical/available Linux memory or visible cgroup limit, where
readable, applies to the environment that actually ran the doctor, not a
different remote workstation. A tiny render does not prove production-grade
anime, actual speech recognition, GPU capability, or the ability to fit a
large project into total RAM.

## Offline build and installed-wheel smoke

On a machine with the trusted engine source, build tools (setuptools >=68,
wheel), current Python and runtime dependencies already available, prepare
a **temporary** build copy. This avoids writing generated packaging metadata
into the working project or installing into the system interpreter.

```sh
# Run from the trusted Animei repository root.
ROOT="$(mktemp -d)"
mkdir -p "$ROOT/src" "$ROOT/wheelhouse" "$ROOT/site" "$ROOT/launch"
python - "$ROOT" <<'PY'
from pathlib import Path
import shutil,sys
dst=Path(sys.argv[1])/"src"
shutil.copy2("pyproject.toml",dst/"pyproject.toml")
shutil.copytree("anime_engine",dst/"anime_engine",
                ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
PY
PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_CONFIG_FILE=/dev/null \
  python -m pip wheel --no-index --no-deps --no-build-isolation \
  "$ROOT/src" -w "$ROOT/wheelhouse"
PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_CONFIG_FILE=/dev/null \
  python -m pip install --no-index --no-deps --target "$ROOT/site" \
  "$ROOT"/wheelhouse/*.whl
(
  cd "$ROOT/launch"
  PYTHONPATH="$ROOT/site" python -c 'import anime_engine,anime_engine.doctor; from importlib.metadata import version; print(anime_engine.doctor.__file__, anime_engine.__version__, version("macro-anime-engine"))'
  PYTHONPATH="$ROOT/site" python -m anime_engine.doctor --require-mesh
)
```

The printed module location should be inside the temporary site folder
and the distribution/module versions should match. Running outside the
source directory tests the wheel rather than accidentally importing the
working tree. The command only builds and installs the unbundled local engine
into the temporary target; dependencies are reused from that interpreter.
Wheel bytes may differ with packaging timestamps or a version bump, so
record the SHA-256 of the wheel actually used. Remove the temporary folder
when you no longer need its wheel or report.

## Working with larger scenes on memory-constrained Linux

After the tiny smoke, use the existing resource ledger and a short real
preview of your actual project. Keep the cache off while you establish
whether the scene fits the machine:

```sh
python -m anime_engine.preflight project.json --scope project --cache-mib 0 \
  --max-tracked-mib 256
python -m anime_engine.preview render project.json --start 0 --end 12 \
  --divisor 2 --out preview.mp4 --cache-mib 0
python -m anime_engine.preview verify project.json --start 0 --end 12 \
  --divisor 2 --out preview.mp4
```

A 256 MiB example ledger ceiling is an illustrative application budget,
not a physical-memory recommendation. Exit 3 from preflight means the
measured tracked ledger exceeds the requested budget, not necessarily an
out-of-memory error. Preflight excludes decoder/raster/mesh working buffers,
Python overhead and FFmpeg process memory. Reduced output size is composed
at the source resolution first, and so may not reduce native rendering RAM.
Test an exact representative range and leave practical headroom. The
existing optional `ANIMEI_MESH_TEXTURE_WINDOW=1` can reduce private mesh
sampling backing for sparse art, with a possible throughput tradeoff; it
does not eliminate the full registered source image memory. Review the
final rendered playback yourself before delivery.
See [PERFORMANCE.md](PERFORMANCE.md) and [STUDIO.md](STUDIO.md).

## Measured local acceptance

On the separate cloud development interpreter (Python 3.12.16, Pillow
13.0.0, NumPy 2.3.5, local FFmpeg/ffprobe), the 0.23.0 wheel built entirely
offline and installed into a temporary target. The imported doctor file
was verified against the frozen source hash. Both installed-wheel basic
and mesh doctor smokes passed: 4/4 decoded frames at 64×96, 12 fps and
16,000 presentation audio samples (16,384 decoded AAC samples including
codec padding). The tracked tiny ledger was 26,880 bytes; observed Python
process peak RSS was 25.082 MiB basic and 30.449 MiB mesh, excluding FFmpeg.
No Rhubarb recognition was tested. These are not measurements of a user's
Lubuntu computer.

The original native 1080×1920 portal scene (72 frames at 12 fps) was also
used through the installed wheel. Its project tracked ledger was
248,832,000 bytes (237.305 MiB); a 256 MiB threshold passed and 128 MiB
returned exit 3. Actual range [33,39) exported/verified all six reduced
540×960 frames with 378.957 MiB Python peak RSS; range [33,37)
exported/verified all four native 1080×1920 frames with 378.871 MiB peak
RSS. The existing full native portal MP4 independently decoded 72/72
frames. This demonstrates the importance of testing actual scenes: reducing
the output dimensions did not reduce the native composition working-set
peak on that tested source. No readiness or RAM guarantee is made for
another machine, and no artistic or human review result is asserted.

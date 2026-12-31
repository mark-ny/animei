# Measure an actual preview on local Linux

`doctor` checks the installed toolchain, `preflight` inventories decoded artwork/cache budgets, and `profile` measures composition in the Python process. This additional **render diagnostic** runs an actual bounded project preview through native composition, scaling, H.264/AAC encoding and independent full decode verification while observing its worker and encoder/decoder processes. It answers a different practical question: what did one real preview actually do on the currently running Linux machine?

First run the local doctor's dependency check and preflight; then try a short representative range. Select frames where the heaviest art, transition or dialogue occurs, not only a still opening:

```sh
python -m anime_engine.doctor --check-only
python -m anime_engine.preflight project.json --scope project --cache-mib 0
python -m anime_engine.render_diagnostic project.json \
  --range 40 52 --divisor 2 --cache-mib 0 \
  --timeout 120 --max-sampled-mib 1024 --out diagnostic-half
```

Change the example frame range to valid project frames. All intervals are half-open. Divisor 1 is native-size encoding, 2 or 4 reduces encoded dimensions; even a reduced preview first composites the native scene, so source artwork memory remains. Choose a fresh output directory for another run, and compare identical source revisions/ranges and explicit cache/flag settings; shared machine load can materially change timing. The optional 1,024 MiB example threshold is a user-selected sampled stop condition, not a recommended universal memory budget. On a 4 GB machine, leave room for the OS and other applications and start with a short range. No tool here can guarantee a particular machine will avoid OOM.

A successful output contains:

- `preview.mp4`: actual verified frame-range video, including the exact project audio interval if present. The existing encoder independently decodes all frames and verifies presentation timing and audio sample count. The report separates timeline PCM sample count from AAC decoder padding.
- `diagnostic.json`: local source closure hashes and revision identity, output SHA-256 and bytes, frame/range/shot/audio metadata, cache and opt-in environment flags, render time and entire monitored elapsed time, 0.2 second RSS observations, worker and descendant sampled peaks and maximum observed processes. The canonical report hash excludes its own hash field. No source file is changed.
- OS CPU accounting: the Python worker's user and system CPU seconds, waited child process user and system CPU seconds (including encoder/decoder), their aggregate sum. The OS Python RSS high-water mark is not the aggregate worker + encoder peak. Largest waited-child kernel RSS is not the sum of child peaks and may include inherited fork/exec pages.

**RSS is observed, not exact peak:** the monitor sums resident set size for visible members of the new worker session/process group at each scan. Shared memory can be counted in multiple processes; brief peaks or very short-lived processes can be missed. Individual process peak samples may occur at different times; the aggregate is the maximum of sampled group sums, not the sum of individual maxima. Procfs traversal is not an atomic snapshot; files can disappear during scans. Parent monitor, other jobs, OS memory and unsampled transients are excluded. CPU seconds are cumulative process accounting, not wall time; parallel execution can consume more CPU seconds than elapsed time. These results cannot predict total physical RAM usage, another device's speed, or artistic quality.

Safety: local Linux with readable procfs and ordinary trusted Python/FFmpeg/ffprobe on PATH is required. No executable/command is accepted from source content, no URLs, no shell, uploads, installs or external services. Source is an explicit validated Project JSON and local dependencies, fingerprinted before and after the render. The one fixed worker starts in a separate process group, the controller retains its PID until cleanup, and a timeout, observed RSS threshold exceedance, sampling failure or abnormal result fails closed by terminating its group. The report exits 2 in blocked runs (JSON stdout), with no partial destination directory or published movie. This stop limit **cannot prevent OOM or guarantee immediate stopping**, especially between samples. For success, a fresh atomic output folder contains the two files only.

Bounds: maximum 120 preview frames, 15s existing preview cap, 250 million native evaluated pixels, timeout 1–300s, 0–128 MiB cache, 128 MiB maximum single output file (also respects existing lower OS limits), 2 MiB diagnostic JSON, bounded 3,000 observations and 32,768 visible procfs entries per scan. Existing project source/dependency/canvas/audio limits apply. The wall timeout covers the worker from launch, including validation and source hashing; it is not a runtime guarantee for the parent cleanup. Ordinary lower-level preview/render behavior remains unchanged.

The report now explicitly records all eight supported renderer optimization environment flags. The worker inherits the exact validated 0/1 values reported by the parent; malformed values fail before the worker starts. This avoids an incomplete identity when comparing newer compact-assets, vector-dissolve, mesh-tiles, or opaque-affine runs.

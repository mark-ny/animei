# Resumable native render batches

For a full timeline, one command now creates the immutable plan and all native
checkpoint job directories. The operator no longer has to calculate every
job range, manually create it, remember which subset is complete, or pass
all job directories to the delivery tool. The existing single-range
`frame_job` and explicitly ordered multi-range `frame_delivery` commands
remain available and unchanged at their public entrypoints.

The render batch is a local, trusted cache of the exact input project and
engine revision. It is not an editable project, cloud queue, render farm,
artist approval, or backup. All work is offline on the local computer.

## CLI from a source project

```sh
# Plan a fresh batch, render zero frames. All paths are explicit.
python -m anime_engine.render_batch create project.json native-batch \
  --frames-per-job 160 --cache-mib 64 --total-mib 512

# Prepare up to 70 *new* native frames across the entire batch.
python -m anime_engine.render_batch prepare project.json native-batch --max-new 70

# Inspect exactly verified committed progress, not a mutable counter.
python -m anime_engine.render_batch status project.json native-batch

# Resume with a new time/work budget. Skip completed ranges and continue
# across range boundaries whenever there is remaining work in this invocation.
python -m anime_engine.render_batch prepare project.json native-batch --max-new 150
python -m anime_engine.render_batch prepare project.json native-batch --max-new 300

# Optional independent source-pixel recomposition of committed frames.
python -m anime_engine.render_batch status project.json native-batch --recompute

# After complete:true, publish one independently decoded full-project MP4.
python -m anime_engine.render_batch export project.json native-batch --out final.mp4
python -m anime_engine verify-project project.json final.mp4
```

`prepare` defaults to at most 300 newly committed frames per call. The
operator may choose 1–900, subject to the actual batch/project size. The
bound is global across jobs, not multiplied by the number of jobs. This
is a work count, not a time limit; rendering expensive artwork may take
longer per frame. If a process is interrupted or hard-killed, use `status`
then `prepare` again with the exact same source and renderer context. A
successful `prepare` after completion adds zero frames. A hard-killed
process can leave a private temporary sibling working directory. It is
not a checkpoint and is never silently adopted, deleted, or repaired by
the tool. Make a fresh batch for a changed source or engine.

`create` computes balanced contiguous half-open ranges within the
existing 300-frame, 15-second and 650-million-native-pixel *per range*
bounds, using the requested `--frames-per-job` (default 150) as an upper
bound. For example, 320 frames at the requested 160 will yield two ranges
`[0,160)` and `[160,320)`. For 11 frames at the requested 6, ranges are
`[0,5)` and `[5,11)`, with balanced lengths; no gaps, duplicate frames or timeline retiming. A batch
can contain 1–6 jobs, 900 frames, 45 seconds and at most two billion
native evaluated pixels. The existing whole-project source validation
and source asset limits still apply. If more than six jobs are needed,
choose a larger valid `--frames-per-job` or reduce the project outside
this command. There is no automatic quality or resolution reduction.

## Storage, recovery and exact delivery

`--total-mib` is an aggregate logical per-job-file budget (default 512 MiB,
maximum 3072). The planner divides it among the balanced ranges in whole
MiB, with a 1–1024 MiB cap per job. If the requested aggregate is larger
than all jobs can consume under the individual caps, the actual declared
budget is smaller and reported. It is not a disk reservation, a prediction
of image compressibility, or the maximum whole-machine disk usage. `status`
reports job bytes (headers, records, and native PNGs) separately from an
observed local free-space count. The immutable outer batch manifest,
filesystem allocation overhead, temporary source snapshot (bounded by
existing project source limits), one staged frame, and final encoder/MP4
space are additional. Dense artwork can exceed a chosen job cap before all
frames are prepared. Existing committed frames are preserved; inspect
status and choose a **fresh** larger-budget or differently partitioned
batch if required, never edit job headers to make them fit.

`create` builds a private sibling stage, writes and fsyncs all zero-frame
job headers, their locks and the immutable canonical batch manifest,
then performs one Linux exclusive no-replace directory rename. It does
not overwrite an existing directory. The manifest stores deterministic
job names, source closure/revision hashes, current renderer/runtime flags
and module inventory hash, exact per-job header hashes, ranges and budgets.
No source media are copied into the published batch. The existing per-job
headers still contain exact source declarations and dependency hashes.
During status and preparation, **one** private validated source snapshot
is reused across all jobs, with a bounded patch cache for each active job.
Every job and the outer batch lock remain held. Each native RGBA PNG and
receipt is atomically published together by the existing frame job code.
The global next frame is derived from verified contiguous committed
records, including the exact PNG hash and decoded straight RGBA, not
from progress reported by a terminated worker. Stale source bytes (even
only changed manifest whitespace), runtime/module changes, changed flags,
wrong job headers, lock contention, symlink aliases, unexpected directory
members and out-of-order commits are refused. There is no metadata-driven
path traversal or automatic cleanup.

`status --recompute` additionally rerenders every already committed frame
from the validated source and compares its exact native RGBA digest. It
is potentially expensive. Status and preparation validate source bytes,
job/manifest locks, and committed receipts and recheck them before reporting.
`export` holds the outer batch lock and all job locks, independently
regenerates the current expected batch and each frame header from the
fresh source snapshot, confirms every range is complete, and streams the
validated cache in order into **one** normal project encoder, even when
there is only one range. The full original project audio clock/mix runs
once; no compressed clip concatenation or period-by-period audio padding.
Before linking a fresh MP4 the renderer independently checks full decode,
frame and audio timing, source/context and cache receipts, and the batch
manifest/lock again. Previously verified cache files are never changed by
export. An interrupted encode can be rerun from the intact frame caches
with a fresh output filename. A completed MP4 is linked atomically; it
is never overwritten.

This protects integrity of trusted cooperating local processes, not
against a malicious same-user process deliberately racing or fabricating
matching source/cache/receipt data. `--recompute` is the stronger optional
pixel proof, not creative approval. The commands read/decode native PNGs
for verification and perform additional I/O to preserve recovery and
exactness. They are not promised to be faster than a normal one-pass render
or to fit every low-end machine. Encoder, source scene assets, native
RGBA frame and per-frame patch cache memory still matter. No model or
external service is required. No music or protected footage is fetched.

## Tests and reproducible native calibration

`python -m unittest discover -s tests -p test_render_batch.py -v` uses actual
native PNG and actual FFmpeg exports. It covers balanced plans and bounds,
cross-job global frame caps, exact old bytes on resume, an actual killed
worker while holding locks, complete source recomputation, one- and
multi-job exact video and fractional audio, source-byte/engine identity
changes (including running copies of modified modules), checksum-valid but
changed plan, symlinks and unexpected members, out-of-order caches, corrupt
receipts, exhausted logical cap preserving the committed prefix, and
manifest mutation during encode refusing publication.

Reproduce the original 320-frame 1080×1920, 29fps geometric calibration
from [FRAME_DELIVERY.md](FRAME_DELIVERY.md), now through the automatic
batch command:

```sh
python -m examples.checkpoint_delivery_demo fixture
export ANIMEI_AFFINE_WINDOW=1 ANIMEI_CACHE_SCAN_RESISTANT=1
export ANIMEI_MESH_TEXTURE_WINDOW=1 ANIMEI_FRAME_REUSE=0
export ANIMEI_COMPACT_RENDER_ASSETS=0 ANIMEI_VECTOR_DISSOLVE=1
export ANIMEI_MESH_RASTER_TILES=1 ANIMEI_OPAQUE_AFFINE_RGB=1
python -m anime_engine render-project fixture/project.json --cache-mib 64 --out baseline.mp4
python -m anime_engine.render_batch create fixture/project.json batch \
  --frames-per-job 160 --cache-mib 64 --total-mib 512
python -m anime_engine.render_batch prepare fixture/project.json batch --max-new 70
python -m anime_engine.render_batch prepare fixture/project.json batch --max-new 100
python -m anime_engine.render_batch prepare fixture/project.json batch --max-new 150
python -m anime_engine.render_batch status fixture/project.json batch --recompute
python -m anime_engine.render_batch export fixture/project.json batch --out delivered.mp4
python -m anime_engine.render_equivalence fixture/project.json \
  --baseline baseline.mp4 --candidate delivered.mp4 --out comparison.json
```

The fixture has a ten-frame premultiplied dissolve crossing absolute frame
160 and original nonmusical diagnostic impulses around that seam. This
checks render integrity, not professional character quality. The ordinary
sequence above completes in planned work slices; the dedicated interruption
test kills only its own worker process after observing a committed frame,
then resumes from the verified prefix rather than salvaging a partial MP4.

For the optimized final exact-byte recheck, why it is safe within the existing
locked local-cache model, measurable decode counts, and reproducible benchmark
procedure, see [Exact-byte final checkpoint rechecks](CHECKPOINT_RECHECK.md).

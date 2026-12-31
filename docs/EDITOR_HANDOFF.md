# Portable editor cue sheet and lossless media

A baked MOV has exactly rendered pixels and mixed PCM, but an editing collaborator still needs to know which shots, trims and dissolve contributors it contains. Export an already generated lossless master **together with a deterministic local cue sheet**. The new package can be moved to a different folder without changing links.

```sh
python -m anime_engine.lossless_master export project.json \
  --range 52 60 --pixel-format rgb --out native-master

python -m anime_engine.editor_handoff export project.json native-master \
  --out edit-handoff

python -m anime_engine.editor_handoff verify project.json edit-handoff
```

This is a documented Animei JSON + CSV interchange package, **not** OpenTimelineIO, an EDL, Premiere XML, Resolve/FCPX project, or a tested editor plug-in. No OTIO or editor-specific software is required. Import the actual MOV in software that supports QuickTime Animation (qtrle RGB24/ARGB, optional PCM16); read the CSV beside it to navigate or manually place markers. Test import/alpha/color handling in the selected editor first. No source files, editing commands, external URLs, automatic editor operation, or generated editor plug-ins are included. The separately supplied original Animei project is required to independently verify source parity or revise the shots. This is not an editable per-shot video track export: dissolves and PCM are already baked.

## What is in the folder

- `master/master.mov`: an exact, verified copy of the selected original native lossless MOV.
- `master/master.json`: an exact copy of its pixel, PCM, timing and source-closure receipt.
- `cue-sheet.json`: complete structured frame/source mapping with source project revision and exact file hashes; selected shot trims and source-scene relative references; derived timeline boundary markers; PCM clip source and selection intervals, gain/fade offsets, and tail rounding. All media links are fixed paths relative to the package.
- `frame-map.csv`: one row per actual contributor of each output frame; dissolve frames have two rows with exact rational weights. Project and movie times are exact seconds in separate numerator/denominator columns; source frames use the same FPS. Pixel hash corresponds to the complete baked frame, not an isolated contributor. No arbitrary path or user-supplied label is written to CSV; shot/clip IDs use the validated alphanumeric ID contract.
- `markers.csv`: sorted derived shot starts/ends, hard cuts, dissolve starts/ends and clip starts/ends in the selected range, plus range-start/end. Boundary at the half-open end is intentional and not a playable frame. It is not a claim that a user created those markers.

Every frame and sample interval is half-open, indexed from zero. For example, movie frame 0 corresponds to project frame 52 in range `[52,60)`. JSON rational time is `[numerator,denominator]` seconds; this is not a SMPTE or drop-frame timecode track. The report includes both absolute timeline boundaries at 48kHz and frame-relative nearest-sample coordinates, even when the project has no audio. These conceptual boundaries can differ by one sample at FPS that do not evenly divide 48kHz. **Do not blindly use the relative frame-clock boundary as a PCM seek offset**: the actual audio copy starts at the independently rounded absolute source boundary, with at most one relative tail sample trimmed or zero-padded. The audio section specifies the actual copied timeline span, movie sample span, and adjusted tail. Marker sample fields are theoretical, not clipped to the actual retained audio range.

For clip mixing, the selected clip interval is intersected with the actual copied audio span, excluding any dropped final sample. Source sample offsets are relative to the clip's original 48kHz WAV and preserve elapsed fade position; zero-fill at the clip tail is explicitly counted. A gain of zero or samples that are already silent need not produce audible sound; the cue sheet describes scheduled source availability, not speech or sound detection. For a single master WAV, reported source boundaries are **normalized 48kHz timeline samples**, not the original pre-resample WAV sample positions. The MOV's mixed audio is not separate editable stems. Nothing is implicitly re-timed, re-mixed, or authored by the cue-sheet tool.

## Integrity and limits

Export first takes a contained source snapshot and bounded byte-copy of the selected canonical local master directory. The existing lossless verifier independently re-renders actual native source pixels and normalizes audio, decodes the private copy of the MOV, and confirms exact decoded pixel/PCM hashes, codec and rational timestamps. Then the package computes metadata from the validated project and verified report. The tool checks source/selected master bytes again and publishes atomically into a **fresh** folder only. Verification again uses an independently rendered source snapshot and private decode, recomputes the exact metadata/CSV, and rejects changed files, extra members, stale revision, forged metadata or symlink inputs. Checksums are content integrity, not signatures or artistic approval.

Bounded by the existing lossless master limits: 120 frames, 15 seconds, 64 million native input pixels, 256 MiB MOV and 2 MiB each JSON/CSV. Private verification copies and source snapshots need extra temporary local storage. The cue sheet is not a memory-performance guarantee; use short selections on low-memory machines. No source mutation, downloads, installations, private-media upload or network. The ordinary renderer, project history/bundle, MP4 and existing lossless master APIs are unchanged.

A native proof uses an existing original 1080×1920, 24fps project revision with a four-frame premultiplied dissolve and two local calibration PCM clips. Range `[52,60)` produces eight exact qtrle RGB frames, 16,000 stereo PCM samples (no AAC padding), with frame contributors reflecting the four-frame overlap. The selected MOV is byte-identical to the existing verified lossless master and the package can be verified from a relocated folder. This demonstrates actual native source/media timing, not tested import into a particular video editor.

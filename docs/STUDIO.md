# Guided local studio workflow

Animei's optional `studio` CLI groups existing local tools into a review-and-export
workflow. It does not replace the lower-level CLI, renderer, authoring, timeline,
storyboard, backup or speech tools; those remain independently usable. It does
not install software, use remote models or provide a GUI. Work in a directory of
authorized source scenes with matching canvas/FPS. All output files and folders
must be fresh; source files are never edited in place.

## Reproduce with the original native-HD benchmark

From the repository root on Linux with Pillow and FFmpeg available:

```sh
# Generate original local artwork and nonmusical diagnostic PCM WAVs.
PYTHONPATH=. python examples/project_hd_benchmark.py renders/studio

# Create a project from existing source scene JSON files. Each shot has ID,
# project-relative scene filename, and explicit half-open source frame range.
python -m anime_engine.studio create --out renders/studio/studio-project.json \
  --shot establish wide/scene.json 2 6 \
  --shot close detail/scene.json 3 7 \
  --shot return wide/scene.json 16 20 --audio mono.wav

# Read timeline, revision and preflight resource ledger.
python -m anime_engine.studio open renders/studio/studio-project.json \
  --max-tracked-mib 256

# Save immutable checkpoint; produce a separate revised manifest.
python -m anime_engine.studio checkpoint renders/studio/studio-project.json \
  --out renders/studio/initial-checkpoint.json
python -m anime_engine.studio revise renders/studio/studio-project.json \
  --out renders/studio/revised.json --trim establish 2 5 \
  --order return close establish --dissolve close 1
python -m anime_engine.studio checkpoint renders/studio/revised.json \
  --out renders/studio/revised-checkpoint.json
python -m anime_engine.studio compare renders/studio/initial-checkpoint.json \
  renders/studio/revised-checkpoint.json

# Review package: representative story beats, true range preview with audio,
# preflight resource report and a technical verification report.
python -m anime_engine.studio review renders/studio/revised.json \
  --out renders/studio/review --start 2 --end 7 --divisor 2 \
  --mode beats --max-tracked-mib 256

# View review/storyboard/sheet.png and review/preview.mp4; inspect
# review/storyboard/plan.json to locate source frames and transitions.
# If there are multiple storyboard pages, repeat review with --page
# and a separate fresh output directory. Correct any visual/audio issues.

# Back up the exact current project with its validated local dependencies.
python -m anime_engine.studio backup renders/studio/revised.json \
  --out renders/studio/backup.zip
python -m anime_engine.studio restore renders/studio/backup.zip \
  --out renders/studio/restored

# Same revision and identical dependencies means the restored copy can use
# the original review package. Export final full-resolution video and verify.
python -m anime_engine.studio export renders/studio/restored/revised.json \
  --review-dir renders/studio/review --out renders/studio/export \
  --max-tracked-mib 256
python -m anime_engine verify-project renders/studio/restored/revised.json \
  renders/studio/export/final.mp4
```

To recover only an earlier manifest (without rolling back changed artwork):

```sh
python -m anime_engine.studio recover renders/studio/initial-checkpoint.json \
  --out renders/studio/recovered-in-place.json
```

Checkpoint recovery refuses missing or changed original dependencies; use a
portable ZIP backup to recover the actual source files. The guided creator
supports a local master WAV; advanced existing `audio_clips` projects are
supported by open/review/export/backup without changing their audio semantics.

## Status and acceptance

- `created` / `opened`: validated scene/project and resource inventory.
- `new_revision_requires_review`: the old manifest remains intact; review
  the new edit instead of reusing a stale review.
- `technical_review_ready`: one storyboard page and one bounded real range
  preview were rendered; the range is independently decoded and timing checked.
  This status does not mean a human watched it or that the entire story passes.
- `technical_export_verified`: full MP4 encoded and independently decoded
  against the exact timeline and audio presentation samples. The final video
  must still be watched and its audio listened to before delivery.

The revision identifier is the SHA-256 of a canonical, normalized validated
project manifest plus the SHA-256 and length of each discovered scene, art,
cue and audio dependency. Whitespace-only project manifest changes do not
alter this identifier. Byte changes in dependency files do. The review package
also records SHA-256 and length of the four fixed local review artifacts.
A changed project or changed artifact requires a new review. Ordinary edits
during multi-stage rendering are rejected, and a final hash comparison checks
the source revision again. This is local consistency checking, not signed
authentication or a defense against an attacker who can rewrite both the
artifacts and the report.

Review and export stage everything in a temporary sibling folder and use
atomic no-replace publication on Linux. Failure leaves no partially published
folder. Existing outputs are never overwritten. The optional resource
threshold is the preflight tracked pixel/cache ledger, not a guaranteed total
RAM ceiling; see [PERFORMANCE.md](PERFORMANCE.md). Preview retains the
existing 300-frame/15-second cap and storyboard page bounds. Output artifact
hashing is limited to 512 MiB per file and source fingerprinting to the
existing checkpoint dependency budget. The wrapper performs repeated local
validation and hashing; it is deliberately not a performance shortcut.

The reproducible benchmark above was exercised end to end: initial 12-frame
project, trim/reorder plus a one-frame dissolve yielding 10 frames, checkpoint
recovery to 12 frames, 10-card real storyboard, and a five-frame 540×960 range
preview with 20,000 audio presentation samples (20,480 decoded AAC samples).
The ZIP contained 14 files; every restored payload was independently compared
byte-for-byte with the corresponding original and verified against its index
SHA-256. Final full-resolution 1080×1920 output contained all 10 frames at 12 fps
and exactly 40,000 audio presentation samples (40,960 decoded AAC samples,
including codec padding). Two guarded/unmodified workflow exports produced
identical MP4 bytes and independent verification passed. This short original
robot benchmark validates operational mechanics, not artistic quality or
human approval of a completed production.

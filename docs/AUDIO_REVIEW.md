# Timeline audio and mouth review

Use this optional local review before approving a dialogue edit. It is a
separate tool from the lip-cue compiler, artist-authored correction/silence
review, storyboard, and video preview. It does not generate speech, infer
phrases or mouth shapes, align words automatically, identify a speaker,
score phonetic accuracy, modify project assets or render video frames.

```sh
# Exact pre-AAC waveform, PCM and shot/clip context for a selected range.
python -m anime_engine.audio_review project.json \
  --start 24 --end 72 --out audio-review

# Explicitly review the baked mouth cel layers in two shots.
python -m anime_engine.audio_review project.json \
  --start 24 --end 72 --out mouth-review \
  --mouth-layer attentive mouth-art --mouth-layer front mouth-art \
  --phrases dialogue-grid.json
```

The source must be a validated local Project with either a registered
master WAV or explicit audio clips. Output is a fresh directory containing:

- `audio.wav`: signed 16-bit 48 kHz mono/stereo review PCM for the exact
  absolute project sample interval. Listen to the selected dialogue
  without rendering video.
- `waveform.png`: per-frame mint min/max peaks, amber RMS, visible hard
  cuts and dissolve context, clip/phrase bars, and optionally grouped
  authored mouth cue states or held artwork filenames. Narrow labels are
  clipped in the diagram; JSON is authoritative.
- `review.json`: exact half-open frame/sample intervals, channel min/max,
  integer floor RMS and nonzero sample counts; the actual contributing
  source shots, source frames and rational visual dissolve weights;
  clip trims/gains/fades, audio source SHA-256 and length, project
  revision, explicit phrase and mouth metadata, WAV hash and separate
  preview-tail adjustment fields.

A frame marked `all_zero_pcm` contains all-zero normalized PCM values.
That is a numerical observation, not detection of spoken silence. Audio
and video dissolve clocks are independent: the visual contributors and
their exact weights are reported, but are not newly applied to audio.
The already-authored clip mix is unchanged. No missing speech, music,
mouth shapes or words are reconstructed.

## Sample clock and audio precision

Start/end are absolute project frames, not source-scene frames. The WAV
sample range is `[sample_at(start,fps), sample_at(end,fps))` on the
existing exact nearest-sample 48 kHz clock:

- For an audio-clip project, the existing PCM mixer writes the selected
  absolute interval, preserving clip source trims, gains, overlapping
  mixing and fades without restarting an envelope at the review start.
- For a master WAV, the same local 48 kHz resample/zero-time/pad/trim
  order as the existing preview is used from source time zero. The review
  is normalized signed 16-bit PCM, not a promise of preserving higher
  precision master samples, and not decoded lossy AAC bytes.

At a frame rate that does not divide 48 kHz, independently rounded
absolute boundaries can differ by one sample from the rounded duration
of a relative encoded preview. The report explicitly records
`pcm_samples`, `preview_relative_samples`, and the signed
`preview_tail_adjustment_samples` (+1 means the existing preview pads
one last sample; -1 means it trims one). The review WAV intentionally
retains the exact absolute interval and never silently restarts or
adjusts the source clock. In the 29 fps test, project range [5,8)
has 4,965 actual absolute samples while the verified three-frame preview
has 4,966 presentation samples; the JSON records +1.

For a real visual timing review, use the existing bounded preview of the
same range, watch and listen, then revise the appropriate source cues or
timeline:

```sh
python -m anime_engine.preview render project.json --start 24 --end 72 \
  --divisor 2 --out range.mp4 --cache-mib 0
python -m anime_engine.preview verify project.json --start 24 --end 72 \
  --divisor 2 --out range.mp4
```

## Authored mouth and phrase context

By default, review includes actual scene layers containing `mouths` and
Rhubarb-compatible cues in the selected shots, sampled at the exact source
frame/time/offset used by the renderer. A baked mouth schedule in ordinary
`cels` cannot be distinguished from other cel schedules, so select it
explicitly using repeatable `--mouth-layer SHOT LAYER`. The report gives
the actual held cel asset and cel start, with no inferred viseme label
from its filename. The picture groups consecutive filenames (or actual
authored cue shapes) but exact rows are in JSON.

Optional phrase annotations are authored, not discovered. Two schemas
are supported, supplied as a canonical project-relative JSON path:

1. Existing dialogue-grid JSON (`sample_rate`, `samples`,
   `audio_sha256`, `phrases`) is directly reusable if it describes the
   unchanged 48 kHz project master at timeline zero. The existing
   dialogue-grid validator and actual WAV/sample hash verifier check
   its identity. Clip mixes, resampled masters and grids whose recording
   extends past the project clock require the second schema instead.
2. For any project audio mode, annotate the normalized absolute 48 kHz
   project sample clock and bind to the canonical project revision
   (shown by `python -m anime_engine.studio open project.json` or the
   review report):

```json
{
  "version": 1,
  "project_revision": "REPLACE_WITH_THE_ACTUAL_64_CHARACTER_REVISION",
  "phrases": [
    {"id": "artist label", "start_sample": 24000, "end_sample": 48000}
  ]
}
```

Phrase intervals must be ordered, nonempty, nonoverlapping and within the
project sample clock. The review keeps their original exact boundaries
if they intersect the selected range. It records the annotation file
SHA-256/length and binding type; stale project-revision annotations or
mismatched master WAVs fail closed. No label is created automatically.

## Bounds and source integrity

The selected range is at most 300 frames or 15 seconds (whichever is
smaller), with at most eight mouth tracks, eight existing mixer clips,
500 phrases, a 256 KiB annotation file, and a 16 MiB JSON report.
At 48 kHz the largest stereo PCM range is 2.88 MB plus its WAV header.
The master normalization command uses the local WAV demuxer with file-only
protocol and a 60-second timeout. The mixer follows its existing strict
local source checks and bounded block implementation. The existing
Project validation still decodes relevant artwork and verifies
dependencies: no video frame is rendered by this command, but it is not
a total-RAM or lightweight-render guarantee.

The export stages a new private directory and atomically publishes it
without overwriting existing paths on Linux. Project/dependency stamps
and canonical revision hashes are checked again before publication,
as is the optional annotation identity; failed validation, source edit
or export leaves no partial published directory. Source/annotation/PCM
hashes are local consistency aids, not signed authentication against an
attacker able to rewrite both sources and report.

## Measured original proof

The exact final two-shot native explorer dialogue project (1080×1920,
24 fps, 108 frames, 4.5 seconds) uses locally generated diagnostic speech
and a verified authored phrase grid. Its full review contained all
216,000 mono 48 kHz sample positions, both pose-specific baked mouth
cel tracks and exactly the artist's two source annotation intervals:
[26400,76800) and [108000,150720). Full normalized PCM sample bytes
matched the unchanged original 48 kHz master exactly (SHA-256
`3659b7907493a420468d574369e256a32d3034b12d91cd7682ef6d2a342f1359`).
The selected cut review [42,58) contained exactly the original 32,000
samples at [84000,116000), PCM payload SHA-256
`c65def8b365dfa85ba7e8d915995091375d93074f5b5d3f8ec2adf83949c24bc`.
The same native full-resolution cut preview independently verified all
16 decoded frames, exact 32,000 audio presentation samples (32,768
decoded AAC samples including codec padding), and the hard cut at local
preview frame 4. The waveform review diagram records the cut and the
actual authored held-cel filenames; it is not claimed as human phonetic
approval.

A separate original diagnostic clip-mix test at 29 fps verifies
overlapping clip gains/fades and visual dissolve source weights, direct
PCM byte equality against the existing mixer, precise channel stats,
and the one-sample relative-preview adjustment above. For another
public-safe local clip-mix example, generate the existing original
`examples/project_hd_benchmark.py` fixture and review its project without
adding any private media.

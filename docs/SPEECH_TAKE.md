# Local speech take intake and review

Use this bounded workflow when an artist already has a **silent shot Scene**
and one registered mouth drawing layer, and explicitly chooses a local,
authorized recorded take. It connects existing Rhubarb recognition, maximum
overlap cue quantization, editable cel baking, exact project clip timing and
the actual PCM/waveform review tools. No network, downloads, recording,
voice cloning, automatic voice generation or phonetic accuracy claim.

## 1. Prepare a candidate

Requirements:

- Local FFmpeg and its regular WAV decoder, plus the already installed official
  Rhubarb 1.14.0 executable with SHA-256
  `d9aefa0627f843cd306333cc761368c4750ceddfa43236f0e607fa074249390c`.
  Pass its path explicitly; no installation is attempted.
- An explicit ordinary PCM16 WAV, mono or stereo, 48 kHz, no longer than
  15 seconds and aligned to an exact integer frame interval at shot FPS.
  The chosen `--start` is an integer shot frame. At fractional sample clocks,
  a source interval and destination interval must have the same sample count.
  The workflow never silently trims, pads, resamples or changes the original
  take; prepare a suitable source WAV separately if needed. Recognition
  uses its own temporary normalized 16 kHz copy, not the project audio.
- A silent source scene of at most 300 frames and 15 seconds. Existing scene
  audio is rejected rather than replaced. This is a standalone shot workflow,
  not an automatic edit of a multi-shot project, dissolves or adjacent audio.
- One existing drawable mouth layer. For an already authored `mouths` rig,
  its exact A–H/X bank is reused. For a static drawing or held-cel layer,
  supply a local JSON object with all nine distinct, visible, same-dimension
  registered PNG paths **relative to the source scene**. Its existing
  drawable(s) must belong to this bank. The tool does not infer artwork
  labels/registration or invent missing poses; mixed pose banks are rejected.

Example bank format (actual artist filenames vary):

```json
{
  "A": "mouth-A.png", "B": "mouth-B.png", "C": "mouth-C.png",
  "D": "mouth-D.png", "E": "mouth-E.png", "F": "mouth-F.png",
  "G": "mouth-G.png", "H": "mouth-H.png", "X": "mouth-X.png"
}
```

```sh
python -m anime_engine.speech_take prepare scene.json authorized-take.wav \
  --layer mouth-art --bank bank.json --start 12 \
  --rhubarb /path/to/trusted/rhubarb --recognizer phonetic \
  --dialog optional-text.txt --out fresh-prepared
```

Omit `--bank` for an existing cue rig and `--dialog` if no known transcript
is supplied. Recognizer defaults to PocketSphinx; phonetic is an explicit
alternative. The fresh prepared folder contains:

- `project.json` with a single silent source-shot copy and one exact WAV
  clip placed at the requested frame, and `scene/speech-cue-scene.json`
  with the recognized cues and selected bank.
- `scene/speech-baseline-scene.json`, with actual editable held cels using
  the existing quantizer, not an unbaked approximate mouth schedule.
- `baseline-review/waveform.png`, `audio.wav` and `review.json`: actual
  pre-AAC stereo PCM, frame/sample boundaries, waveform and evaluated cels.
- `speech-report.json`, the baseline shape grid, source cue counts, exact
  clip PCM check and full-frame zero-PCM intervals.
- `artist-review-template.json` and a hash-bound `take-plan.json`.

Preparation does not mark recognition as artist-reviewed. Its output may be
previewed with the normal bounded native project preview tool. Review the
actual waveform, original recording and visible artwork, not just a shape
label. A fully zero PCM frame is not evidence of a particular phoneme.

## 2. Review and apply to a separate fresh project

Copy the template to a separate file (do **not** edit prepared files in place).
Keep its version, FPS, frame count, baseline hash and verified silence intervals.
Add explicit half-open frame correction spans, or leave corrections empty if
the artist approves the baseline. Example for one artist-selected shape:

```json
{"start_frame": 27, "end_frame": 28, "shape": "B"}
```

This is an example of the existing review format, not an instruction to alter
that frame on every recording. The reviewed mouth must be X outside the
selected clip and on verified wholly zero-PCM frames. If a baseline incorrectly
moves the mouth during those frames, explicitly review and correct it to X
instead of treating recognition as accurate. Do not manufacture speech cues
or use an unrelated template.

```sh
cp fresh-prepared/artist-review-template.json artist-reviewed.json
# Artist edits the separate file after reviewing actual waveform/art.
python -m anime_engine.speech_take apply fresh-prepared artist-reviewed.json \
  --out fresh-reviewed
python -m anime_engine.preview render fresh-reviewed/project.json \
  --start 8 --end 64 --divisor 1 --out reviewed-take.mp4
python -m anime_engine.preview verify fresh-reviewed/project.json \
  --start 8 --end 64 --divisor 1 --out reviewed-take.mp4
```

Select preview bounds appropriate to the actual shot. Apply verifies the
prepared file inventory, baseline hash, exact clip PCM and review invariants.
It writes a new ordinary `speech-reviewed-scene.json`, preserves every
unrelated scene field and drawable, and reuses the unchanged take bytes
and original source frame clock. `reviewed-review/` includes a new waveform
and cels report; its PCM must be byte-identical to baseline review.
`reviewed-report.json` binds the actual reviewed shape grid and explicit
artist file to the prepared plan. The original scene, original WAV and
prepared package are unchanged. Both steps use atomic fresh-directory
publication, reject existing destinations and clean incomplete staging on
failure. The hash guard protects against stale or changed inputs; it is not
a cryptographic signature of artist identity or phonetic approval.

This bounded single-bank workflow can be used on separate shots and then
assembled with the existing project tools. It does not automatically align
word/phoneme timing, change body acting, or swap a moving multi-pose face
bank. The integration proof uses an original local synthetic FLITE diagnostic
only; the recognizer is real and local, but a synthetic recording and visual
cel timing do not establish human speech or professional lip-sync quality.

# Guarded audio clip edits and audition

Animei's existing project mixer accepts 1–8 explicit local 48 kHz PCM16 WAV clips, frame-aligned source trims, timeline positions, gain and fades. This tool edits timing/gain of **existing clip rows only**, without requiring you to rewrite a manifest or overwrite an earlier project. It uses the same validated mixer, not a second mixer or new audio-generation service. A single project master WAV can be reviewed with existing `audio_review`, but is not changed by this tool.

Start with a JSON request such as:

```json
{
  "version": 1,
  "edits": [
    {
      "id": "voice",
      "set": {
        "timeline_start": 50,
        "start": 12,
        "end": 46,
        "gain": 0.4,
        "fade_in": 2,
        "fade_out": 4
      }
    }
  ],
  "review_range": [46, 66]
}
```

Choose valid existing IDs and your project's actual frame positions. Only explicitly chosen fields appear in the request; unselected fields, rows, IDs, file names, original PCM bytes and all visual scene/shots/trim/dissolve data remain unchanged. Supported fields are `start`, `end`, `timeline_start`, `gain`, `fade_in` and `fade_out`. All timing is integer project frames, intervals half-open. At most one edit per existing clip; no-op edits are refused. The existing mixer validates source availability, range, gain and fade lengths, conservative summed overlapping gain ≤1, exact nearest-sample rounding and tail pad/trim semantics at frame rates that do not divide 48 kHz. Invalid combinations fail; no automatic retiming, source conversion, normalization, clipping or guessed defaults.

## Plan, listen, apply

```sh
python -m anime_engine.audio_edit plan project.json \
  --request audio-request.json --out audio-plan

# Listen to the two actual local PCM WAV files and review plan.json:
# audio-plan/before.wav   audio-plan/after.wav

python -m anime_engine.audio_edit apply project.json \
  --request audio-request.json --plan audio-plan/plan.json \
  --out project-audio-revision

python -m anime_engine.audio_edit verify project-audio-revision
```

Plan makes a fresh audition directory with `plan.json`, `before.wav`, `after.wav`. WAVs are the actual selected timeline windows of the old and candidate mix, stereo 48 kHz PCM16, including intervening silence, correct absolute timeline offsets and partial fade envelopes; no AAC encoding has occurred. Report includes original and edited clip summaries with actual normalized sample ranges, affected frame-range union, native visual timeline facts, exact source dependency fingerprints and request SHA-256, per-frame PCM minima/maxima/RMS floor/nonzero counts, changed channel samples, changed stereo sample pairs and maximum absolute difference. Difference outside the declared affected clip range is rejected. A selected audition can be silent or fail to include all changed audio; use a relevant range and listen yourself. The plan provides structural affected ranges for the whole timeline but only **measures** the selected audition range.

Apply explicitly re-reads the original project and request, recomputes the exact plan and actual PCM hashes, verifies the provided original audition files, and publishes a portable new independently copied project folder. An edited source, request, stale plan or altered audition fails closed. It copies only the original declared dependency closure and preserves exact bytes of all scene and source WAV files. The only changed project file is its manifest. The new `audio-edit-review/` directory holds the bound plan and exact before/after audition WAVs outside the project render dependency closure. If that namespace already belongs to an original dependency, choose a different source project layout explicitly; it will not overwrite it.

Verify checks the revised project file hashes and semantic revision, reconstructs original clip semantics from the plan within a contained temporary copy, independently replays both actual PCM auditions and confirms hashes, metrics and the explicit requested edit. It does not access the original project path. JSON checksum binds consistency, not identity, signed authorization or proof of creative approval. The original project file's exact byte SHA is recorded during planning; verification after relocation confirms the reconstructed original semantic revision, not the original formatting bytes.

Use normal Animei export on the new project and `audio_review` for waveform/mouth/phrase analysis. Audition uses exact lossless pre-AAC PCM; final MP4's AAC decoded waveform may differ due to compression and codec padding. Audio retiming can desynchronize authored mouth or performance animation, even though all visual frames are unchanged; inspect lip-sync and final continuous playback as separate artistic tasks. Do not use the tool to ingest unauthorized recordings or add music.

Bounds and safety: local files only, the same portable contained project snapshot used by guarded shot replacement, no URL/escape/symlink aliases, normalized file paths, 32 KiB request, 2 MiB plan, at most 8 edited clips, 1–300 review frames and at most 15 seconds, ordinary source byte/asset/project/mixer limits. Auditions are processed using the existing bounded block mixer and per-frame comparisons. Both plan and apply require new directories and atomically publish after verification; failures remove temporary files without touching originals. Existing renderer/mixer behavior is unchanged.

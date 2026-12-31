# Guarded existing-shot timeline revisions

The normal timeline commands already trim/reorder shots and edit dissolves in a new same-directory manifest. This optional workflow serves a different need: explicitly plan several existing-shot edits together, inspect actual native before/after frame anchors, apply only the exact reviewed plan to a new independently copied project, and verify it later. The source project and original artwork/audio are not edited.

A request is a bounded local JSON document:

```json
{
  "version": 1,
  "edits": [
    {"id": "attentive", "set": {"end": 58}},
    {"id": "front", "set": {"dissolve": 4, "dissolve_alpha": "premultiplied"}}
  ],
  "review_frames": [52, 54, 55, 57, 58],
  "acknowledge_audio_timeline": true
}
```

Replace shot IDs and frame indices with those in your actual project. Allowed fields are `start`, `end`, `dissolve` and `dissolve_alpha`. Start/end are source-frame half-open trim points. Dissolve is the incoming shot overlap in project frames; its alpha mode is `straight` (legacy) or `premultiplied`. Zero overlap removes the alpha mode. One edit per existing shot. An optional `"order": ["front","attentive"]` must include **every** existing shot ID in the desired sequence. Use `"edits": []` for a reorder only. Invalid source trims, dissolve overlaps, first-shot dissolve, audio clip overflow, no-op edits and anything adding/removing/replacing a shot, scene or audio file are refused by the existing project validator and workflow guards. No automatic fallback changes.

The `review_frames` are **absolute project frame indices**, not source shot frames. Choose endpoints and the changed motion/cut, ideally one unchanged sample on either side. Up to eight unique anchors; if project length differs, an anchor may be present on only one side and is marked absent on the other. At least one mapping change is required.

Audio stays at its original **absolute project timeline**; exact existing master and clip source bytes/rows are preserved, not shifted or stretched. When project mapping changes and audio is present, you must explicitly acknowledge possible audio/visual desynchronization. The audio output duration follows the new frame count. A master may be trimmed or padded, and existing clip overlap/gains/fades remain as originally declared; an overflowing clip aborts the edit rather than being silently shortened. For intentional clip retiming, use the separate guarded `audio_edit` tool; for lip sync, check the dialogue/visual timing separately. For a silent project set acknowledgement false if desired.

## Plan, inspect, apply and verify

```sh
python -m anime_engine.timeline_edit plan project.json \
  --request timeline-request.json --out timeline-plan

# Open timeline-plan/timeline.png and inspect exact mapping in plan.json.
# The actual review is anchored by checksums; it is not automatic artistic approval.

python -m anime_engine.timeline_edit apply project.json \
  --request timeline-request.json --plan timeline-plan/plan.json \
  --out project-timeline-revision

python -m anime_engine.timeline_edit verify project-timeline-revision
```

Plan folder contains `plan.json` and `timeline.png`. Report records original and revised project summaries, source/manifest/request SHA-256, audio sample lengths and unchanged audio policy, exact normalized source contributors for each selected anchor (shot, scene, source frame, rational weight and alpha mode), actual native RGBA hashes on both sides, and a compact contact sheet from rendered frames. An unchanged contributor mapping must have identical sampled RGBA. Changed contributors can still yield the same pixels. Report compresses per-frame contributor comparisons across the entire project into half-open ranges: `unchanged_mapping`, `changed_mapping`, `before_only`, `after_only`. This compares exact shot/source/frame/weight/mode identity, not exhaustive pixel comparisons for every unselected frame. Same-looking scenes with different mappings can conservatively count as changed. Lossy encoded pixel differences can extend beyond a raw-frame change because H.264 redistributes coding errors across interframes.

Apply rechecks the original complete dependency closure, explicit request, exact plan and supplied contact sheet. It renders the actual native anchor frames again and only then publishes a fresh portable project folder. The revised manifest is the only changed project source file. The copied review is in `timeline-edit-review/`, outside the project render dependency closure. It never overwrites originals or substitutes media; any collision with an original dependency's review namespace aborts. Verify uses the copied closure and recorded old raw shot rows to reconstruct the original semantic timeline and independently re-render/recheck the anchored review without reading from the original project path. The plan hash verifies consistency, not signed authorization; original manifest formatting bytes are recorded at plan time, while verification after relocation replays semantic shot values. Re-running across a different render/Pillow/font environment can require replanning if actual PNG or pixels differ.

Limits: 32 KiB request, 2 MiB plan, existing bounded local Project/Scene/PCM validator, up to 100 edited IDs, max eight native anchors and 64 million combined native evaluated pixels, contained local byte-verified file snapshot, no URL, traversal or symlink aliases. Only one project's decoded scene pool is active during anchor review (two scenes during a valid dissolve); thumbnail storage is bounded. All outputs require a fresh directory, failures remove temporary output and preserve originals. Existing timeline/render behavior remains unchanged. Before creative delivery, export and fully decode a representative actual video using the existing preview/render commands, inspect continuous motion, and listen to the audio: this plan alone cannot certify artistic quality or dialogue sync.

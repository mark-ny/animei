# Replace one shot with an independent scene revision

Once an artist has revised a scene (for example using `keyframe_edit`, `asset_intake`, registered artwork tools or a manual authorized edit), substitute it into exactly one shot of a project without overwriting the original project or changing the timeline. This is a local project assembly operation, not a browser edit, a renderer modification, or a creative approval.

## Plan, inspect, apply

The operator must explicitly choose the project, the existing shot ID and the replacement scene JSON on both steps. The replacement scene is a complete local scene revision with its own referenced assets; its lineage and visual quality are assessed by the artist and the scene's review tools.

```sh
python -m anime_engine.shot_replace plan project.json \
  --shot insert --scene path/to/revised/insert-scene.json --out replacement-plan.json

# Inspect replacement-plan.json before applying. Then explicitly repeat the
# same project, shot and replacement inputs, producing an independent folder.
python -m anime_engine.shot_replace apply project.json \
  --shot insert --scene path/to/revised/insert-scene.json \
  --plan replacement-plan.json --out revised-project

python -m anime_engine.shot_replace verify revised-project
python -m anime_engine.studio open revised-project/project.json
# Generate a workbench for a range of the revised timeline, for example:
python -m anime_engine.workbench revised-project/project.json --range 36 80 --out revised-review
# Render and verify using the existing full exporter, choosing a fresh output.
python -m anime_engine render-project revised-project/project.json --out revised-final.mp4
python -m anime_engine verify-project revised-project/project.json revised-final.mp4
```

The manifest keeps its original filename (the example assumes `project.json`). The plan and result record that filename, the exact original and proposed project revision fingerprints, the original and replacement dependency hashes/lengths, before/after normalized project summaries, impacted project frame range, untouched ranges, retained original dependencies, removed unused dependencies, and explicitly preserved project audio dependencies. The plan records the intended output manifest bytes/hash and exact expected dependency closure. `apply` recomputes the plan and fully validates the candidate from the explicit source inputs before publication. A stale or manually changed plan (even with a recomputed checksum) cannot silently redirect source paths or bypass revalidation. Replan when input bytes change.

## What stays the same

- Project canvas and fps, shot IDs/order, selected **resolved source trim**, every shot's timeline start/end, incoming/outgoing dissolve widths and alpha modes, total frames/duration, and all existing project master/clip audio declarations and actual bytes.
- Existing metadata fields and other shot rows are preserved semantically as supplied in the original manifest. JSON formatting is canonicalized, not preserved byte-for-byte. Only the selected shot's `scene` field changes; if its original `end` was omitted (implicitly the full source length) and the replacement has a different duration, the original resolved `end` is stored explicitly to keep the exact trim. A replacement shorter than that endpoint, mismatched canvas/fps, scene audio, invalid assets or invalid combined overlap resources fails closed.
- Original scene/assets may be shared by other shots; those unchanged paths and bytes are retained. The replacement scene and its declared drawing/cel/cue dependencies are copied exactly beneath a fresh collision-free `animei-shot-revision[-N]` directory, preventing same-name revised art from corrupting another shot. Original target-only dependencies not used by any other shot or project audio are omitted from the new folder, never deleted from the original. Unreferenced files and private sidecar artifacts in either input directory are not copied.
- All validated retained dependency bytes and timeline mappings outside the substituted shot's range are unchanged structurally. The affected range includes that shot's incoming/outgoing overlaps; changed content may legitimately appear there. Raw pixel identity of unaltered project frames should be checked in representative motion review; source/metadata integrity alone does not authenticate decoded visual parity. Encoder temporal prediction can alter compressed video bytes even outside an edited range, so compare raw evaluated frames rather than assuming unchanged compressed frame bytes.

A successful result contains the independently validated project closure and `shot-replacement.json` (the exact applied plan). `verify` checks that declared local project and all referenced files match the recorded output manifest and revision fingerprints. It rehashes source bytes before returning. It verifies integrity, not a cryptographic signature or human sign-off; arbitrary extra files are not opened. Use the existing `project_bundle pack` and `restore` to archive just the validated project and its referenced files (the extra report is separate documentation). Checkpoints and workbench review revisions should be recreated for the new project.

## Local, bounded and no overwrite

- Explicit local project and scene paths, normalized contained ordinary files and no symlink components in referenced dependencies (including scene-relative artwork, cels, cues and WAV files). No URLs or arbitrary paths from a saved plan are opened. Case-insensitive file and directory collisions, file-as-directory conflicts and malformed dependencies are rejected. Project/replacement manifests are parsed with duplicate-key rejection. Validation runs inside independently copied snapshots, not against aliased live source drawings.
- Existing engine/project bundle limits apply: 1 MiB project manifest, 2 MiB plan, 4,096 project dependencies and 256 MiB total referenced dependency bytes; per-file limits and existing scene/project decoded pixel, audio and timeline budgets also apply. Replacement uses the existing scene snapshot bounds (up to 1,024 files/256 MiB, 32 MiB/file). Planning and applying can temporarily hold three bounded on-disk closures (original, replacement and candidate) in a private staging directory, not all decoded images in memory. Render memory and speed depend on scene complexity and the actual cache settings.
- Original and replacement files, plan and generated output are hash checked while streamed. Input fingerprints are rechecked immediately before publication; stale input fails and private staging is cleaned. Fresh plan file and fresh output folder only, Linux atomic no-replace publication. Nothing in either source directory is edited, no implicit software installation or network operation.

## Native proof in the candidate release

The original three-shot lockbox project (`setup`, `insert`, `reaction`) and the actual guarded revised insert from the keyframe editing workflow were used. The revised scene from the newer offline keyframe request was byte-identical to the prior guarded insert JSON, SHA-256 `af04731415ba5411c248bc02a675a1d80843ad873a0df47a8a74baafac7d6f24`. Recomputing plan/apply with the independently created revised scene produced a byte-identical replacement plan and identical output folder, verified in both independent locations. The before revision was `1e9a46d8e7e7e5d5ffe5d6ae21268fdc280487c4c647458796ad4733c8c9d812`, revised `d68a5dfabf9ebe1e2db278b5763eb1442fedf05482f9505339801b507beec588`, applied plan `38e1fcf5d1b0c187edbc9f133317bdbc5b85f146af05769a2f1be3a37b422a28`.

The exact original source trim and affected project range were `[40,80)` of the 1080×1920/24 fps/120-frame project. Frames `[0,40)` and `[80,120)` remain outside the selected shot. The result contains 57 referenced files including the manifest (2,485,716 bytes), comprising 44 byte-identical retained original dependencies and 12 isolated revised files. The 12 old target-only dependencies remain in the original project, and are not copied into the new closure. This actual project is silent. The automated smaller audio-bearing fixture separately verifies actual overlapping before/after frames, identical decoded AAC PCM of an original diagnostic master, audio clip timeline/trim invariants, and fail-closed stale/collision/mutation behavior.

The revised project additionally packed/restored through the existing `project_bundle` workflow into another fresh directory. Its 57 referenced files independently matched the plan's byte lengths and SHA-256 values; no source directory dependency was needed. A real full-project MP4 export from the revised closure, followed by independent `verify-project`, decoded all 120 H.264 frames at native 1080×1920, 24fps, five seconds (silent), with preserved source and timeline frame boundaries. MP4 SHA-256 `4049d31edb58a8d7ed1bc7f05e023153ebea5e6a6220f0a3a47a06305a80275c`. The measured render used the existing optional windowed/scan-resistant 64 MiB cache and took 129.68 seconds with observed Python peak RSS 414.086 MiB under shared workload (not a performance guarantee).

The actual revised copy and verified full MP4 also generated an independent offline workbench with the guarded replacement plan and evaluated insert comparison, fingerprint `f34d68a3173c4d7bdc22cdd5de9b9014266e672c4b4e45a47f138bc8e3e7ebd4`. Workbench inventory and the existing Node 18+ DOM/media-stub smoke check passed; actual browser layout/playback acceptance remains pending, as documented in `WORKBENCH.md`.

Finally, all 240 original and revised native RGBA frames were evaluated in separate processes using the same verified cache settings and individually hashed. All 80 frames outside the selected timeline shot were exactly identical. Within the 40-frame insert, precisely frames 56–74 inclusive changed (19 frames); the other 21 frames, including reference frames 54 and 78, remained exact. This establishes evaluated visual isolation for the actual guarded lighting edit, rather than relying only on filenames, metadata or compressed frame equality. Independently decoded comparison panels at frames 39, 54, 62, 68, 78 and 80 were also inspected; the intended seam/dial illumination is the visible change. That is a technical review, not a claim that the film has received human creative acceptance or that every future replacement behaves identically.

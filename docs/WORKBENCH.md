# Local visual workbench

Animei remains a local, agent-first engine. The workbench adds a **read-only review workspace** for an existing project: a local video, timeline, shot navigator, source-frame contributors, per-frame notes, and selected artist reports. It is not a browser-based animation editor or render server. Keep the original project and source artwork separately.

## Build and open

Run these commands in the existing Animei environment. Choose a fresh output directory, then open its `index.html` in an ordinary local browser with MP4/H.264 support. Keep all generated sibling files together; do not upload or publish the folder to use it.

```sh
# Generate and verify a short actual project range; project indices are half-open.
python -m anime_engine.workbench project.json --range 24 96 --divisor 2 --out motion-review
# Or use the existing revision-bound studio review (video, storyboard and resource report).
python -m anime_engine.workbench project.json --review-dir studio-review --out studio-workbench
# Or use a full, explicitly selected local MP4 (structural verification, not pixel authentication).
python -m anime_engine.workbench project.json --video final.mp4 --out full-workbench
# Open the resulting index.html from the file manager. Verify the bundle later:
python -m anime_engine.workbench verify full-workbench
```

Without a video source argument the workbench renders the opening (up to 10 seconds, 300 frames) using the existing preview engine. A selected `--range` obeys the same 300-frame/15-second limits; divisor 1, 2 or 4 is used for freshly generated previews only. `--cache-mib` is optional and retains existing renderer semantics. The whole preview is decoded and its frame timing/audio is checked. With `--review-dir`, the current project revision, the earlier studio artifact hashes and the copied preview are rechecked. With `--video`, the selected MP4 must match the full project's H.264 stream, size, frame count, frame rate, timing and audio structure; only the operator establishes that the video is actually the desired content. The workbench explicitly labels this limitation.

## Review motion and frames

- Play/pause with the native player or the workbench button. Use previous/next frame and shot, the range slider, or the shot navigator. Native browser controls handle volume and playback. Space and left/right arrows work when focus is on the page rather than another control; Home/End selects the first/last available frame. Slider arrows also step frames.
- The timeline shows the whole project, highlights the available preview region and disables shots outside the chosen half-open range. Shot indices, their source trims and frame contributors are displayed in project coordinates. During a dissolve the panel lists the outgoing and incoming source frame with exact reduced rational weights, and both contributing bars are highlighted.
- Browser seeking targets the interior timestamp of the requested frame. The requested project/frame mapping is exact; actual displayed seeking, playback smoothness and native control support depend on the browser's decoder. Use the engine's exact frame render/PNG tools for pixel-level review.
- Mark a frame and add a note (up to 500 characters; up to 100 notes). Notes remain only in the open page. Download notes as JSON containing the source revision, project frame and active shot IDs. Nothing is applied automatically. Closing the page without downloading discards its notes.
- The revise/export section shows examples for the existing local `studio`, `render-project` and `verify-project` commands. It does not execute any command, publish media, or modify the original manifest. `verify-project` checks technical timing/decode, not creative approval. Watch the full final video and hear its audio before delivery.

## Bring artist and acting review together

Select each report explicitly, using a descriptive label:

```sh
python -m anime_engine.workbench project.json --video final.mp4 --out review-with-assets \
  --artifact "Layer inspector image" inspection/inspector.png \
  --artifact "Layer inspector report" inspection/inspector.json \
  --artifact "Keyframe edit proposal" edit-plan.json \
  --artifact "Before / after evaluated frames" revision/before-after/comparison.png
```

The workbench accepts up to eight explicit PNG/JPEG or JSON artifacts (plus up to three built-in studio review reports). Each image is decoded and re-encoded as a static PNG with no original metadata; its full RGBA pixels are retained. JSON is parsed and serialized as data only. An input label is escaped in embedded JSON and displayed with `textContent`, never interpreted as HTML. Arbitrary HTML, scripts, remote URLs, executables, ORA archives and videos as optional artifacts are rejected. The optional plan/inspector reports are read-only copies, **not certified as matching the workbench revision**; inspect their own source hashes, and use their dedicated CLI before applying a proposed change. The browser has no automatic edit, file picker, upload, fetch or code execution path from artifacts.

`workbench.json` records the source revision fingerprint (canonical project + dependency fingerprints), project ranges, verified media facts, exact source artifact hashes and generated copy hashes. It also includes a bundle fingerprint and generated file inventory. `verify` rehashes exactly those bounded, normalized output files without reopening arbitrary input paths. This detects ordinary tampering; it is not authentication or proof that the source project still matches. Regenerate the bundle from the actual updated project after edits.

## Boundaries and requirements

- Local ordinary files only, no video or optional artifact symlinks. The selected source project uses the existing project validation and revision-fingerprint rules. The workbench uses contained reads for the studio review's fixed artifact paths. Fresh output only, Linux atomic no-replace publication. Source manifest/dependency checks are repeated before publication; a failed build cleans its temporary stage.
- 256 MiB maximum video file; each optional artifact must be at most 8 MiB before and after normalization, with static images up to four million pixels. Maximum 320 MiB generated inventory, 2 MiB manifest and HTML. Existing engine preview/resource/file limits also apply. These are not promises about total host memory or live rendering speed.
- Fully local static HTML, inline hashed trusted script and CSS, no external fonts or network resources, restrictive CSP (`connect-src 'none'`), only generated relative artifact/media links. The one local download created from note text is inert JSON. No server or new package installation required by the workbench itself.
- This is an offline review copy, not a substitute for the existing actual renderer, revision tools, asset inspector, backup or scene quality judgment.

## Verified proof and limits

A local candidate workbench used the already verified original native three-shot lockbox film (1080×1920, 24 fps, 120 frames, five seconds; setup, close insert, reaction at project frames 0/40/80), its exact selected MP4 and eight frozen artist/acting artifacts (inspector image/report; lighting keyframe proposal; keyframe timeline; evaluated before/after image/report; semantic proof; actual decoded comparison image). All 120 frames were independently decoded and timing-verified by the existing media verifier. The local video copy remained byte-identical (`4830f3f0a149edebe121ce9f4d7ff9f949631df104a7deaa22841f3354f802ba`), all four copied images matched source native RGBA pixels, all four JSON copies matched parsed values and all eight input SHA-256 hashes, and the ten generated file hashes verified. The source revision was `1e9a46d8e7e7e5d5ffe5d6ae21268fdc280487c4c647458796ad4733c8c9d812`; the bundle fingerprint was `c9bab67f942eccfb0b1ce90bc84481368678161ec92986218c9bf1761376a96c` (2,443,067 total bytes, including the manifest). No original art, video or generated bundle is committed.

The seven focused tests include actual fresh range rendering with AAC and dissolve, a full-MP4 selection, a revision-bound studio review, stale revision rejection, hostile label escaping, artifact bounds/symlinks, late source mutation cleanup, manifest tampering, CSP script hash and static accessibility structure. When Node 18+ is installed, `tests/workbench_ui_smoke.js` additionally exercises the trusted generated page's JS against a **simulated DOM/media timing model**: exact shot/cut/dissolve mapping, seeking coordinates, play/pause state, keyboard handling, note creation/download/removal and normalized local media/asset links. This harness is a development-only optional regression; Node is not required to open a workbench.

**Actual browser acceptance remains pending.** The available Chromium launcher pointed to a missing local executable and the separated cloud browser's security policy disallowed `file://`. No network server, download or policy bypass was attempted. Responsive CSS, semantic controls, focus styles and local-only paths were checked statically; actual browser layout, H.264 playback, seeking, keyboard interaction, accessibility and note download must be smoke-tested in a real local browser before claiming GUI production acceptance. This is not a claim about any particular user's machine.

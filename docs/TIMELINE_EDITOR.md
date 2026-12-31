# Offline timeline request editor

This optional self-contained local HTML page builds requests for the existing guarded timeline_edit workflow. It is not a renderer, browser-based video editor, source writer, nor a substitute for the actual project plan. It lets an artist propose existing-shot trim/order/dissolve choices without hand-writing JSON.

```sh
python -m anime_engine.timeline_editor project.json --out timeline-editor.html
```

Open the generated HTML locally in a browser. The following workflow assumes a local browser that supports modern JavaScript and Blob download. Nothing is sent to a server; no network access, third-party code or service is needed.

1. Set source-frame starts/end (exclusive), reorder with Up/Down and edit incoming dissolve length and straight/premultiplied alpha mode on the shot cards. Shot IDs and scene paths are read-only. The original arrangement can be restored with one button.
2. Inspect the timeline bars, proposed frame count/duration and exact projected contributor ranges. Select up to eight native review anchors in absolute project frames. The before/after table reports the source shot, source frame and exact rational dissolve weight. Amber bars indicate incoming overlap, not actual pixels.
3. If audio exists, acknowledge the explicit warning that audio remains at absolute project time and may become desynchronized. The page checks existing clip end positions against proposed project length and does not retime clips. Read the inert request JSON, then choose **Download request JSON** (or select the JSON text). No download is attempted before an explicit valid click.
4. Keep the original project and assets. Use the downloaded request with the authoritative guarded CLI:

```sh
python -m anime_engine.timeline_edit plan project.json \
  --request timeline-edit-request.json --out timeline-plan
# Inspect the actual native frame contact sheet and plan.json.
python -m anime_engine.timeline_edit apply project.json \
  --request timeline-edit-request.json --plan timeline-plan/plan.json \
  --out project-timeline-revision
python -m anime_engine.timeline_edit verify project-timeline-revision
```

The generated page is bound to the source revision SHA-256 printed at the top. It is a snapshot, not a live model of a changing folder. If you edit the original project later, regenerate the page and review again. The downloaded JSON deliberately uses the existing version-1 timeline_edit request contract, not a new executable or a write instruction. The CLI is authoritative for exact source revision, actual scene validation, combined decoded source asset budgets, source drift detection, native before/after pixel review and new-only atomic project publication. The generator embeds the selected source's hashed revision, relative source-scene names, existing shot bounds, canvas/FPS, and clip IDs/start/end only; it does not include artwork, audio bytes, absolute disk paths, arbitrary instructions or secrets. It does not automatically launch the CLI.

The structural preview models the existing frame-domain rules: existing shot ID permutation, valid source trims, first-shot/no-triple dissolve constraints, integer project clock and reduced rational weights, exact half-open mapping comparisons (including shot/source identity and alpha mode), frame-duration/audio sample counts (nearest sample with ties-to-even), existing clip overflow, and native review frame/pixel budget. It warns before downloading a no-op or structurally invalid request. It does not decode scene artwork in the browser or measure renderer memory. A correct projected timeline is not proof of attractive motion, actual source-frame agreement, or audio sync; inspect the native anchors and full video whenever needed.

Safety: generated fresh HTML ≤1 MiB, validated contained project snapshot and final source fingerprints, no overwriting or symlink aliases, CSP permits only exact hash-bound static script/style and denies connections/remote subresources/forms; inert JSON escapes script delimiters, metadata uses literal textContent, and the only object URL is the explicit local JSON download. Mobile layouts and focus states are defined in the stylesheet. Node 18+ is optional for development regression tests, not needed by the editor itself. Tests exercise trusted exact generated JavaScript and events in an in-memory simulated DOM, including hostile metadata, clip overflow, invalid/duplicate anchors, ordering, alpha-only changes, removing a dissolve, explicit acknowledgement, and actual JSON through the Python guard. They do **not** constitute actual browser layout, accessibility, download or playback acceptance. No browser installation/bypass is required for toolchain tests.

The actual previous native 1080×1920, 24 fps, 120-frame two-shot fixture with two rights-cleared nonmusical calibration PCM clips was exercised via the simulated DOM: extending the first shot from source end54 to58, adding a four-frame premultiplied incoming overlap, and selecting anchors 52/54/55/57/58. The guarded Python plan independently confirmed all mapping ranges and exact selected contributors, unchanged total 120 frames/240,000 audio timeline samples, and reproduced the previously verified revised native project and contact-sheet bytes. The visual double-exposure between differently posed drawings is intentional diagnostic evidence, not an automatic creative quality improvement.

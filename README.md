# Animei

**An agent-first, local 2D ink, rig, animation and lip-sync engine.**

Animei is an independent, compact implementation of the core workflow found in professional digital animation tools. Instead of asking an agent to click a large desktop application, describe artwork and animation as JSON, render individual frames, inspect the motion, and export an MP4.

**Version 0.1.0 — working alpha, not a full replacement for Krita or a studio animation pipeline.** Animei renders art and animation that an artist or an agent supplies. It does not invent production-quality character drawings automatically, and does not yet have deformable meshes, a brush GUI, generative AI, or its own speech recognizer.

## Features

- Headless antialiased vector-like ink and paint: paths (line and cubic), polygon, ellipse, rounded rectangle, layered transparency, visible/hidden layers.
- Export PNG sprites, merged PNG and **editable OpenRaster (.ora)** for use in Krita and compatible software.
- Deterministic scene JSON, sparse keyframes, easing, parent transforms and pivots, opacity, depth/layer order, camera pan/zoom/rotation.
- Cel switching, blink/pose alternatives, nine mouth-shape cels, Rhubarb-compatible timed cues. Closed mouth in gaps.
- Local, optional Rhubarb adapter converts an existing recording into editable mouth cues; no voice generation or cloud API.
- Onion-skin diagnostic for a chosen layer and a frame preview.
- Streaming frame-by-frame H.264 video export with optional source narration, exact frame count and full decode verification.
- Asset paths restricted to the scene directory; bounded document, image, frame and layer budgets.

## Get started (Linux, macOS, Windows with compatible binaries)

Python 3.10+, Pillow, FFmpeg/ffprobe with libx264. Install the optional official [Rhubarb Lip Sync](https://github.com/DanielSWolf/rhubarb-lip-sync/releases) release separately if you need to analyze voice recordings.

```bash
git clone https://github.com/mark-ny/animei.git
cd animei
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# On Windows use .venv\Scripts\activate
python -m pip install -e .
python -m unittest discover -s tests -v
python examples/make_demo.py renders/demo
macro-anime validate renders/demo/scene.json
macro-anime preview renders/demo/scene.json --frame 30 --out renders/demo/preview.png
macro-anime onion renders/demo/scene.json --layer face --frame 32 --out renders/demo/onion.png
macro-anime render renders/demo/scene.json --out renders/demo/proof.mp4
```

The demo paints an original simple vector-style fictional character and renders a four-second silent rig demonstration with synthetic *visual cue data* for the mouth. This is not a recording or a claim of speech recognition. The ORA artwork can be opened and drawn on in an external art editor. No external images, soundtracks or model weights are needed.

For real lip sync, provide your own authorized voice recording and optional verbatim dialogue. Generate a cue file next to your project, create A–H/X sprite variants, reference them in scene JSON and add the recording as a relative audio asset:

```bash
macro-anime lipsync project/voice.wav --rhubarb /path/to/rhubarb --dialog project/dialog.txt --out project/cues.json
macro-anime render project/scene.json --out project/proof.mp4
```

Read [scene and ink document format](docs/SCENE.md) and the [architecture study and roadmap](docs/ARCHITECTURE.md). See [NOTICES.md](NOTICES.md) for provenance and third-party licensing. No upstream code, executables, artwork, private narration or model weights are bundled here.

## Design philosophy

Separate the drawing, rig, timing and renderer. Use a canonical character sheet, articulated parts, head/eye/hand poses, real mouth shapes and clear staging. Never confuse a moving image with good animation. Design an opening, purposeful acting beat, and actual-speed proof before rendering the entire film.

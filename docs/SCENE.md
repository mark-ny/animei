# Authoring and scene specification v1

All files are local to the scene directory, with relative paths. Each frame is rendered at timestamp `frame / fps`. Duration is quantized to the nearest integer number of frames.

```json
{
  "version": 1,
  "canvas": {"width": 720, "height": 1280, "fps": 30, "duration": 3, "background": "#10131c"},
  "audio": "voice.wav",
  "camera": {"keyframes": [{"t": 3, "scale": 1.07, "ease": "smooth"}]},
  "layers": [
    {"id": "actor", "pivot": [0, 0], "transform": {"x": 360, "y": 700}},
    {"id": "body", "parent": "actor", "asset": "body.png", "pivot": [250, 500], "z": 0},
    {"id": "eyes", "parent": "actor", "z": 1, "transform": {"x": -250, "y": -500},
      "cels": [{"t": 0, "asset": "eyes-open.png"}, {"t": 1.1, "asset": "eyes-closed.png"}, {"t": 1.25, "asset": "eyes-open.png"}]},
    {"id": "mouth", "parent": "actor", "z": 2, "transform": {"x": -250, "y": -500},
      "mouths": {"A": "mouth-A.png", "B": "mouth-B.png", "C": "mouth-C.png", "D": "mouth-D.png", "E": "mouth-E.png", "F": "mouth-F.png", "G": "mouth-G.png", "H": "mouth-H.png", "X": "mouth-X.png"},
      "cues": "cues.json", "cue_offset": 0}
  ]
}
```

- Coordinate origin is upper-left, x right, y down. A pivot is the point in the source sprite that maps to transform x/y in its parent. Rotation is degrees clockwise on screen. Parent layers may have no image and serve as joint transforms; parent cycles are rejected.
- Numeric channels are x, y, scale (uniform positive), rotation, opacity. Base transform defaults to identity. Keyframes specify time t in seconds and any subset of channels; duplicate times per channel are rejected. The destination key's easing governs interpolation to that key. Available: linear, smooth (smoothstep), ease-in, ease-out, hold.
- Draw order is ascending z (default list position), then list order. Parent and child opacities multiply. Group compositing is per-layer alpha, not Photoshop group effects.
- A layer may contain one raster asset, a held-cel array starting at zero, a complete mouth-variant map or no image (pivot). All mouth cels must have the same image dimensions and origin. Use transparent PNGs for separate sprite/body/eyes/mouth layers.
- Camera is a transform around the canvas center, plus translation in screen pixels. Keep it small for smooth staging.
- Mouth cues follow the Rhubarb JSON convention: `{"mouthCues":[{"start":0,"end":0.2,"value":"X"},{"start":0.2,"end":0.36,"value":"B"}]}`. Intervals are half-open, non-overlapping, sorted. Gaps select X; offset delays the entire track.
- For mouth artwork, use references to create A-H and X with consistent lip position, dimensions and lighting; use real phoneme timing for actual audio rather than volume-only opening. At 24 or 30 fps visually inspect short closures and gestures. The video proof must reflect actual audio; an arbitrary cue sequence is only a silent rig test.

## Ink documents

```json
{
  "name": "Original character",
  "width": 540,
  "height": 960,
  "supersampling": 2,
  "layers": [
    {"name": "head", "shapes": [
      {"type": "ellipse", "box": [100,100,440,500], "fill": "#efbfa4", "stroke": "#182237", "width": 3}
    ]},
    {"name": "alternate-expression", "visible": false, "shapes": [
      {"type": "path", "commands": [["M",220,350],["C",240,370,280,370,300,350]], "stroke": "#182237", "width": 3}
    ]}
  ]
}
```

Shapes: ellipse, rect (optional radius), polygon/line (points), path (one subpath with M, L, C, Z); fill/stroke HTML color, width in pixels. Layers are bottom-to-top; visible false retains the sprite and ORA layer but removes it from the merged preview. PNGs include full transparent coordinates to keep alternatives aligned. Draw commands are limited to a single shape list, not yet brushes or general SVG semantics.

`macro-anime paint art.json --out ink` produces individual PNGs, `layers.json`, merged PNG and standard OpenRaster in a directory. Use a new output directory for a new artwork version. Render/preview output won't overwrite existing files.

## Version 0.2

See [RIG.md](RIG.md) for IK, bind pose, skin weights, morph targets, diagnostic commands, and OpenRaster import. Existing version-1 scenes remain supported.

## Quality checks

Inspect at actual screen aspect and mobile size. Work with three key poses and a real-speed 2–3 second motion proof. Correct contact, silhouettes, expression changes and hand/eye direction first. Have someone assess acting and timing, not just decode success. Ensure legal artwork/audio rights and verify the final audio/video with the human viewer. Never claim a demo is a full scene generation model.

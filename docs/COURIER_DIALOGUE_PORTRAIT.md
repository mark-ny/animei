# Registered courier dialogue portrait

Native, original adult courier from the capsule-retrieval example. This
medium portrait independently inks the character at two angles rather than
enlarging the previous full-body raster: warm complexion, asymmetrical short
swept hair, brass stud, ochre scarf, weathered teal jacket, leather strap and
the recovered brass/teal capsule. This is an editable 2D cel/mesh example,
not a claim of automatic studio-quality anime or speech recognition.

Generate into a new local directory:

    python -m examples.courier_dialogue_portrait /path/to/new-portrait
    python -m anime_engine validate /path/to/new-portrait/courier-dialogue-scene.json

The directory is created atomically and must not exist. Original native path
recipes and optional 2× antialiasing rasterize directly; no downloads, source
asset uploads, inherited private characters or enlarged existing PNGs.

- Two independent head shape keys (attentive three-quarter, front near
  frontal) are registered at [540,950], with visible neck overlap through
  the ochre scarf. Separate head, eye, brow and mouth layers switch as a bank;
  do not mix facial assets from different head orientations.
- Five eye directions/lids plus closed, four brow expressions, and nine
  deliberately drawn Rhubarb-compatible mouth categories A–H/X per pose.
  A is a closed speaking shape, X resting, B/C/D varying openings, E rounded,
  F pursed, G incisors/lower lip, H tongue. These are art shapes, not generated
  phoneme recognition. Bake real cue times from authorized speech separately.
- All pose-specific eye/brow/mouth PNGs share explicit registered crop
  coordinates. The editable model sheet JSON lists pin/crop positions,
  complete banks, unique per-cel RGBA fingerprints, alpha bounds, actual
  source alpha anchor checks and the prop grip.
- Both bent sleeves are native weighted strip artwork, with exact shoulder,
  elbow and wrist control pinning. Sampled ±8° shoulder and ±10° elbow tests
  check actual raster bind alpha, triangle foldovers and pinned joints. The
  rig is intentionally in a partially bent object-hold pose. Larger artistic
  moves need actual dense rig validation; sample poses are not universal limits.
- Capsule art uses the original geometric silhouette and material motif in
  vector-path similarity registration, sharing [625,1350] with the right
  hand's solid pinch. The capsule control [585,1426] is attached to
  right-hand; the separate diamond glow can be animated in opacity.
  The open/rest hand variants are not holding poses; do not change to them
  while the prop remains attached unless resolving the contact in motion.
- The pose previews and mesh report are real evaluated scene outputs. The
  two registered pose scene JSONs are safe original fixture starting points;
  use the model-sheet metadata, existing pose/cel and lip tools to animate.

For creative review compare the face/capsule identity after the medium pose
switch, actual decoded mouth shape on speech, eyelid direction, and contact
during motion. This stylized path illustration has limited organic linework
and no automatic jaw deformation; a hand-drawn animator's revised head/mouth
library can be registered and used in the same workflow.

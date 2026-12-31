# Courier's silent head turn

This extends the original native courier dialogue portrait with two
independently drawn intermediate head orientations. The original endpoint
scene, asset bank, model sheet, sleeve meshes, capsule, stage and previews
remain unchanged. This is an authored pose-bank workflow; it neither
rotates a flat sprite in place to mimic yaw nor uses pixel crossfades.

Generate a fresh atomic fixture:

    python -m examples.courier_turn_portrait /path/to/new-turn
    python -m anime_engine validate /path/to/new-turn/courier-turn-1-scene.json
    python -m anime_engine validate /path/to/new-turn/courier-turn-2-scene.json

The unchanged previous source recipe generates all 58 published files.
The extension adds actual head-turn drawings, closed/half/open eyelids,
neutral/resolve brows and X/rest mouth cels for each intermediate. No
existing files are overwritten. A separate turn model sheet JSON preserves
the original metadata and explicitly links each intermediate head, eye,
brow and mouth bank, with the same [540,950] head pivot and fixed original
crop coordinates.

## Artist workflow

1. Select a silent portion of the authorized dialogue or other deliberate
   pause. Intermediates have only X/rest, not a full speech bank. Never use
   an intermediate during speech unless the artist has drawn and registered
   the missing mouth states.
2. Enter the sequence attentive → turn-1 → turn-2 → front.
   Keep all four facial art layers on the same pose identity at each frame.
   The independently drawn near/far cheek contours, nose/ear visibility,
   pupil sockets, mouth corners and jawline change across the turn. Do not
   swap a frontal mouth or eyebrow onto the profile head.
3. Deliberately time the blink and hold lengths for the action, rather than
   flash-swapping all four banks in one frame. The eye states and expression
   rows support explicit cel selection. Keep the neck pivot and body/hand
   controls intact.
4. Review the actual evaluated poses and contiguous decoded frames, not only
   the source PNGs. The generated courier-turn-review.png compares four
   rendered poses with matching closed eyes and rest mouths.

The model sheet records real source alpha pin checks, crop bounds/fingerprints,
preserved prior file hashes, explicit artist landmarks, and thresholded
silhouette changes in a fixed head crop. These pixel counts are diagnostic
only; they cannot certify visual quality or anatomical continuity. The
static comparison scenes deliberately isolate facial changes from movement
of the capsule/hand/torso; actual animation is separately compiled and
rendered by the existing engine. This is still stylized procedural vector
ink with discrete cel exposures, not continuous 3D head rotation, a hand-
drawn professional character, automatic facial acting, or phonetic scoring.

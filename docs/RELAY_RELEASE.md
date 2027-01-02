# Relay Release — visible grip/release, eyelid acting and a native hand insert

This six-second silent example builds on the original fictional engineer and
mechanism in [Relaylight](RELAYLIGHT.md) and the body mechanics in
[Brace Step](BRACE_STEP.md). It is an editable animation exercise, not an
automatically generated new character, full anatomical finger rig, or
studio-quality certification. No additional generated illustration, music,
model call, downloaded media or external assets are used.

The character approaches and opens her hand, curls the fingers around the
handle, closes the grip, pulls the lever, releases it, recovers into the
settled stance and blinks as the lamp illuminates. The same source-derived
body and mechanism retain the earlier authored foot, lever and hand timing.
This example improves expressions, staging and visible hand action rather
than introducing new full-body choreography.

## Editable source controls

- Four independently registered hand cels: open, partial curl, grip and
  relaxed. The open hand is derived from the source's opposite painted
  hand (mirrored orientation for the front hand, resampled once). Explicit
  smooth source-coordinate fields shape the distal fingers, leaving the
  early palm region fixed. The original closed fist is placed without
  altering its source pixels. The common wrist is registered at (37,76)
  in each cel; the original forearm cutout is tapered only past the wrist
  and contoured to remove the old fist's pointed upper highlight beneath alternate cels. The source
  WebP files remain intact. This is painted raster exposure animation, not
  independent finger articulation or full 3D hand geometry.
- Individually painted closed and half-closed eyelid poses are registered
  on the original focus and smile heads. Small face-local masks sample
  nearby source skin texture; authored tapered contours replace the
  visible eye opening. Original head alpha and all pixels outside the
  small eye region remain unchanged. Expression cels are separate files
  and hold precisely timed native-frame exposures. The far eye is
  partially concealed by hair in the original source; its closure is a
  restrained localized edit.
- New native camera choreography: tighter wide, a hand/lever insert,
  wide body return, then close reaction. The insert is an authored
  camera framing in the scene, not cropping or scaling a previous video
  export. The original shot arrangement's support and lever positions are
  unchanged. Transitions intentionally use direct cuts, preserving the
  timeline and physical action without dissolving the character.

| Frames (inclusive) | Performance |
| --- | --- |
| 0–13 | Relaxed hand, anticipatory stance. |
| 14–25 | Hand opens during approach; brief half/closed/half blink. |
| 23–43 | Native insert frames grip action; curl is visible at 26–28; grip at 29. |
| 44–84 | Wide returns for lever travel, recoil and lamp light; eye narrows/blinks on load. |
| 85–88 | Curl drawing opens the grip as the hand begins to withdraw. |
| 89–104 | Open hand releases; recovery step. |
| 105–118 | Reserved relaxed hand while stance recovers; smile begins. |
| 119–143 | Close reaction, half/closed/half blink and return to smile. |

## Validation

The build retains the full body audit using the uncut wide audit camera
to inspect joints and feet that are intentionally outside the grip insert.
All actual displayed-frame rig and lever coordinates are the same as
the final scene. A separate actual-camera audit measures crop coverage
and every contact frame's registered grip location, eight native rendered
hand and lever alpha samples, and each new hand exposure's native wrist
pixel. These checks supplement, rather than substitute for, visual inspection.
Tests assert connected hand alpha, independently distinct silhouettes,
original head silhouette preservation, localized eye edits, exact grip
registration and camera bounds.

The body still originates in a partly crouched source illustration, the
hands use 2D held drawings, and the facial artwork edits only the original
eye and smile regions; anatomy and real actor balance remain unverified.
The image-derived hand can show small texture transitions near wrist
overlap. The new insert exposes the physical grip more clearly but does
not establish professional production quality. No speech or sound is
present in this example.

## Reproduce

From the repository root with Python, Pillow, optional NumPy mesh support
and FFmpeg:

```sh
python -m examples.relay_release build NEW_RELAY_RELEASE
python -m anime_engine validate NEW_RELAY_RELEASE/scene.json
python -m anime_engine rigcheck NEW_RELAY_RELEASE/scene.json
python -m anime_engine render-project NEW_RELAY_RELEASE/project.json --out RELAY_RELEASE.mp4 --cache-mib 0
python -m anime_engine verify-project NEW_RELAY_RELEASE/project.json RELAY_RELEASE.mp4
python -m unittest discover -s tests -p test_relay_release.py -v
```

The example's ordinary editable PNG derivatives and JSON scene/project
are produced locally. The audit report records exact native source-frame
hashes, measured existing stance and mesh invariants, source exposure
registration and final-camera contact pixel coverage.

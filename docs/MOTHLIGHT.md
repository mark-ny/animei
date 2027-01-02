# Mothlight — an upright, full-body reaction and close-up

Mothlight is a six-second original, silent performance study. An engineer at a
mountain station notices a small moth, braces and recoils, extends a hand as
it hovers, follows its climb with her gaze, then relaxes and smiles. This is
not a repeat of the lever or side-approach action. The shot uses a new upright
source pose of the existing fictional Relaylight character, a new authored
four-chain rig, a moving independent moth with four wing drawings and two
purposeful camera cuts, rather than moving an exported portrait around.

## Authored content and source provenance

The upright character is the original neutral development illustration made
with the built-in image generation tool for the Relaylight example. It had
not previously been shipped. It is fictional, not the user's likeness or
a recognizable character from any existing production. No new model
generation, external asset download, paid provider, speech or music is
required by this example. The published Relaylight station is reused
unchanged. The upright source's full 1024×1536 dimensions are retained.
Alpha is byte-identical to the original RGBA artwork; the encoded RGB is
visually checked WebP quality 90.

| Source | SHA-256 |
| --- | --- |
| Original upright PNG (development artwork) | `4d58b110318d0f09d7da55628eeb99bac8f9ade852229b00acb66342ca920a94` |
| Bundled `examples/mothlight_assets/engineer-upright.webp` (179,110 bytes) | `1377b63384883960b4ea720e3a11d05cef4807a4b457d93578d2759a4ef9ed9f` |
| Published station source, `examples/relaylight_assets/station.webp` | `f20e4947325a8bc63da856ce621c1deb2dfef46b1848207cd466270966768df6` |

The animator's asset generator (`examples/mothlight.py`) manually defines
overlapping anatomical cutouts and source-coordinate registrations for
torso, head, upper/lower limbs, both hands and both boots. Each articulated
limb uses a three-weight skinning band across its original cutout and
a two-bone IK chain, with feet planted throughout. The hands are separate
source-derived sprites whose rotation follows the actual solved distal
bone. No fingers are synthesized from approximate anatomy. Seven held head
expressions preserve a common alpha silhouette: base watch, surprise
(brow raise), half-lid, blink, smile, half-lid smile and closed-eye smile.
Localized texture-based masks and the separate source-texture mouth-corner
warp alter only the eye/brow and mouth region. Four hand-drawn, supersampled
moth wing exposures use curved silhouettes, veins and pigment variation;
the moth's flight, body action, lighting from the station artwork, floor
shadows, camera, and cels remain independently editable in ordinary scene
JSON and registered PNG assets.

## Timing (24 native frames/s)

| Frames | Acting and composition |
| --- | --- |
| 0–24 | Wide established pose, a small moving moth enters the right of frame. Tiny held blink; gaze notices it. |
| 25–41 | Faster change: brow raise, bent knees and 41 source-pixel hip drop, opposite arm counterbalance, head tucks toward the flutter. |
| 42–74 | Recovery into a cautious open hand, head still follows the low moving target; moth loops above/farther from fingertips. |
| 75–113 | Native medium cut (not crop of video), head and hand together; moth climbs across the eye line, brows soften, smile begins, arm lowers. |
| 114–143 | Native closer reaction cut after the moth rises out of frame; a full brief blink and smile, the forearm settles. |

The flight path is continuous in scene coordinates across both cuts; the
moth's four-cel cycle changes silhouette every two native frames. The
artist controls include a restrained recoil, counterbalance, small
delayed head movement, recovery and an expression payoff. There is no
one-frame pose discontinuity hidden between the shots.

## Reproduction and validation

From the repository root (Python, Pillow, optional NumPy mesh support,
FFmpeg):

```sh
python -m examples.mothlight build NEW_MOTHLIGHT
python -m anime_engine validate NEW_MOTHLIGHT/scene.json
python -m anime_engine rigcheck NEW_MOTHLIGHT/scene.json
python -m anime_engine render-project NEW_MOTHLIGHT/project.json --out MOTHLIGHT.mp4 --cache-mib 0
python -m anime_engine verify-project NEW_MOTHLIGHT/project.json MOTHLIGHT.mp4
python -m unittest discover -s tests -p test_mothlight.py -v
```

The native scene is 1080×1920, 24 fps, 144 frames, 29 layers and 22 unique
drawable assets (3,782,381 decoded source pixels). The build writes
`mothlight-report.json` with native specimen RGBA hashes and measured
invariants. Every frame's four actual IK endpoints and retained
64,224 mesh triangles are checked: no foldovers, minimum signed area
ratio 0.12247, max actual endpoint gap 3.22e-13 px, max planted ankle drift
0 px. Source alpha coverage tests report no uncovered solid mesh pixels.
Both entire source hand silhouettes are connected to their respective
wrist (8,011 and 8,061 solid pixels), with zero disconnected solid pixels.
Actual native renderer samples check each visible joint and eight
heel-to-toe sets (joint alpha ≥252, sole alpha ≥248). The 75 wide frames
include 24,525 conservative body bounds checks, minimum margin 74.07 px.
All 144 frames also examine 78,624 solid head-boundary points; the minimum
screen margin is 25.83 px. This separate check catches inadvertent hair
clipping during the medium camera move even when face landmarks stay
in frame. The two closer shots intentionally crop lower body / distal arm.

These are measurable continuity and registration checks, not a claim of
professional-quality anatomy, acting or studio certification. This remains
a limited 2D articulated original illustration with planted feet, no
locomotion, individual finger articulation, full head turn, true eye
tracking or volumetric lighting. The eye and mouth edits are constrained
texture changes rather than new fully drawn anatomical expressions. The
moth hovers nearby; no physical hand-to-insect contact is claimed. The
final motion and source scale remain subject to artist review; no external
model or paid rendering service is required for reproduction.

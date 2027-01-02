# Sunbridge — upright arrival and greeting

A 4.5-second original acting exercise built on the local Skylatch character
art. The courier walks across a continuous sandstone terrace, recognizes a
friend off-screen, raises an open palm in greeting and settles. This is not
another lever, crouch or lifting shot. Background, costume, face drawings,
limbs, hands, and camera remain separate editable layers.

| Frames | Authored action |
| --- | --- |
| 0–23 | A planted rear foot supports the leading step; arms counter-swing. |
| 24–43 | The leading sole holds while the other boot steps forward. |
| 44–55 | Body settles upright; head and expression lead the greeting. |
| 56–86 | The open hand rises, then a small bounded wrist flexion and arm motion produce the wave. |
| 88–107 | Hand lowers, wide planted boots and near-straight knees form an upright finish; the gaze holds. |

The 108-frame timeline is rendered at 1080×1920, 24 fps. 52 individually
registered drawing exposures on twos and threes retain actual native
coordinates, using the published original Skylatch artwork and a new
locally authored continuous terrace illustration. A separate distal sleeve
layer preserves the foreground forearm across the coat. The scarf settles after the step. Wrist flexion
changes the drawing at the actual anatomical pivot without moving its
registered joint. No network, model, voice or audio is needed; the clip is
intentionally silent.

## Reproduce

From the repository root with Pillow and FFmpeg installed, choose fresh
output paths:

```sh
python -m examples.sunbridge build NEW_SUNBRIDGE
python -m anime_engine validate NEW_SUNBRIDGE/scene.json
python -m anime_engine render-project NEW_SUNBRIDGE/project.json --out SUNBRIDGE.mp4 --cache-mib 0
python -m anime_engine verify-project NEW_SUNBRIDGE/project.json SUNBRIDGE.mp4
python -m unittest discover -s tests -p test_sunbridge.py -v
```

The build audits every frame for limb-length drift, at least one fixed sole,
52 heel-to-toe alpha samples per planted foot, sleeve/hand/torso joins,
and selected projected wrist alpha at native resolution. The three focused
tests check the two-step geometry, upright raise/settle, distinct wrist
motion and connected palm silhouette. In the reference build the 182
planted-foot frame checks passed, with minimum sampled alpha 254 and
maximum link-length error below 1e-6 design pixels.

This is a stylized, side-three-quarter, limited-animation study, not a new
automatic model or fully hand-drawn studio feature. The profile remains
fixed, fingers are drawn as a held open/closed shape rather than separate
articulated bones, and motion/weight transfer is authored rather than
physically simulated. The camera, costume texture and facial character art
are mostly reused from Skylatch; the terrace, steps and greeting are new.
Geometric checks do not prove professional aesthetics or audience approval.

# Relaylight — painted original character, a grounded lever pull, and warm payoff

The fictional repair engineer is **not** Mak's brand character or a
portrait of a real person. She holds an old station's handle, lowers her
weight into the resistance, drives the lever through its arc, and recovers
slightly when it latches. An overhead lamp comes alive. The camera first
shows the entire body and planted boots, then cuts purposefully closer to
the actual hand and mechanism, then to the relieved face.

Unlike the previous exclusively path-drawn character studies, this
example uses three original built-in ImageGen illustrations generated in
this project specifically for the fictional scene. They are not extracted
from a protected work, downloaded media, or the user's private assets.
The source art is a painterly original character in a working stance, an
identity-preserving expression variant, and a separate empty station.
No model or external service is called by the example program. No music
or audio has been supplied.

| Frames | Acting |
| --- | --- |
| 0–15 | Full-body grounded stance and slight preparatory compression. |
| 16–48 | Load transfers through bent knees/torso; grip follows the continuously turning lever. |
| 49–64 | Terminal detent, small recovery and lamp/room light fades up. |
| 65–79 | Matched-action closer view of the actual grip and mechanism. |
| 80–119 | Motivated face/upper-body close-up; separate registered smile cel, continued warm reflection. |

## Editable source and provenance

`examples/relaylight_assets/` contains the compressed local illustration
sources, at **original pixel dimensions**. The committed encoding is WebP
quality 90, alpha quality 100, method 6; both character source alpha
channels were independently compared to raw originals and matched every
pixel. Raw original PNGs were kept privately. The measured visible-RGB
PSNR values (8-bit RGB, alpha ≥128 for cutouts) were 37.06 dB focus,
37.155 dB smile, and 38.843 dB station. This is **visually reviewed lossy
RGB**, not an assertion of byte-identical or mathematically lossless RGB.
Total compressed source asset size is 764,262 bytes.

| Source | Original dimensions | Raw generation SHA-256 | Bundled WebP SHA-256 |
| --- | --- | --- | --- |
| engineer-focus | 1024×1536 RGBA | ecf285b958ae928f5c33a595201cfb93446781f77a42c84b68a90f1951b54604 | 50eb7f6cf7d3d98c174b698f5e7db651a51ece4d3d37f677757da1bbff784f8a |
| engineer-smile | 1024×1536 RGBA | 85e0a5483385606b51107d844aff3023e1961a1a7d47d5399ea279588a3f939d | ae6bd71dac2cc9b95f51c430c5313baf60226792900db8ed43763f2b71200bbd |
| station | 1051×1496 RGB | 9ebbffc055e90e8fea0036ce3cc574e82b706150bddeb21aec0cbc716308bf07 | f20e4947325a8bc63da856ce621c1deb2dfef46b1848207cd466270966768df6 |

The generation brief selected an original adult repair engineer with
warm dark brown skin, tied black curls and copper clasp, moss-blue
work jacket, beige undershirt, russet cargo trousers and leather boots.
A standalone transparent original neutral standing drawing (not required
for the executable build) provided fictional identity reference for a
grounded bent-knee working stance with the forward hand closed around
an imaginary handle. A tightly constrained edit changed only the facial
expression to slight relief. The separately generated empty mountain
hydroelectric room has a circular window, copper socket housing and lamp.
No external person's likeness or protected scene was supplied.

The example **does not replay or crossfade two full stills as fake
animation**. Hand-authored source-region masks derive separate native
source PNG crops from the original RGBA. Actual crop coordinates, two
bone lengths and signed bend choices are explicitly authored. Four
continuous weighted limb meshes use three-bone proximal/blend regions;
empty source triangles are removed only if the entire conservatively
expanded source rectangle has zero alpha. Torso, head/expression cels,
hands, boots, background, shadows, lever and light overlays remain
independent visible layers. The two boots' world points stay fixed.
The generated grip silhouette is rigidly registered to the solved wrist;
its local measured grip offset tracks the circular lever endpoint.

The native **output** is 1080×1920, 24 fps, five seconds. The source
illustrations have the original generation dimensions; the background is
aspect-preserving fitted to the native canvas, and close camera shots
resample the source artwork. The two source facial drawings share one
registered crop. Lamp, room, socket and face-light overlay opacities are
independent, using ordinary screen blending (not a physical HDR solver).

## Reproduce

Use local Python/Pillow, optional NumPy mesh support and FFmpeg. From a
repository root, use new output paths:

```sh
python -m examples.relaylight build NEW_RELAYLIGHT
python -m anime_engine validate NEW_RELAYLIGHT/scene.json
python -m anime_engine rigcheck NEW_RELAYLIGHT/scene.json
python -m anime_engine render-project NEW_RELAYLIGHT/project.json --out RELAYLIGHT.mp4 --cache-mib 0
python -m anime_engine verify-project NEW_RELAYLIGHT/project.json RELAYLIGHT.mp4
python -m unittest discover -s tests -p test_relaylight.py -v
```

The ordinary scene and project JSON, local PNG part crops and
`relaylight-report.json` are created in a fresh folder. The build
checks every frame's real IK chain endpoint, grip/lever alignment,
weighted triangle orientation, planted ankle positions, source coverage,
hand connectivity and independently composited grip, limb seam and
heel-to-toe sole alpha in representative wide/close frames. It hashes
native composited sample frames. Full encoded decode and visual review
are also necessary, not substitutes for artistic approval.

The limits remain important: this is a painted, manually registered
2D puppet/weighted-mesh acting study, not physically simulated fingers,
volumetric perspective, true three-dimensional light transport or a
hand-drawn feature film. The closed hand begins already engaged; it does
not demonstrate individually animated fingers opening/closing or a new
camera-angle redraw. Extreme joint deformation can compress texture;
positive triangle areas alone do not establish anatomical perfection.
Human professional artist and Darren's acceptance remain unverified.

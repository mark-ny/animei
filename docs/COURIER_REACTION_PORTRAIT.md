# Original courier: silent reaction after placing the capsule

A local original 4-second reaction portrait designed as a separate shot
following the earlier original wide placement action. The recovered capsule
is still seated on its plinth **offscreen down-right**; the new shot is a
close reaction, not a scene in which the courier mysteriously has the
capsule back in his hand. There is no generated dialogue or soundtrack.

The same published original courier identity supplies the short swept hair,
warm skin, brass ear stud, ochre scarf, teal jacket and leather cross-body
strap. Existing front/near/quarter head geometry is directly re-inked from
the published vector path recipes without raster enlargement. A new
lower-looking quarter profile uses independent skin, jaw, nose, forehead,
ear and swept-hair paths and the same registered neck. All eyes, eyebrows
and mouth states are new authored expression drawings with actual
pose-specific sockets and crops. The new lower angle and subsequent turn
do not come from spinning a finished head bitmap, interpolation between
old pixel drawings, or changing character identity.

## Reproduce the native original shot

    python -m examples.courier_reaction_portrait NEW_REACTION
    python -m anime_engine render-project NEW_REACTION/project.json --out NEW_REACTION.mp4
    python -m anime_engine verify-project NEW_REACTION/project.json NEW_REACTION.mp4

Output target must be fresh. The generation is local original source only;
no external/private images, new services, paid models or network access.
The source artwork is drawn at 1080×1920; the original registered head
pivot is [540,950]. The unchanged source wide identity relationship is
wide = 0.315 × portrait + [249.9,380.75]. The existing original observatory
atmosphere and arch path recipes are regenerated and reframed using this
relationship for the close background. Only the distant stage raster is
reframed and slightly softened as a background plate. The face and
character artwork remain directly native path ink. The independent relaxed
sleeves behind the native portrait torso do not introduce a held prop or
invent a hand action.

## Authored reaction and registered cels

The new scene is a continuous 1080×1920 portrait, 24 fps, 96 frames.
The linked pose schedule in reaction-model.json explicitly associates
the correct head/eyes/brows/mouth source with every state:

- f0–11 front checking down-right;
- f12–17 near-front head orientation, f18–22 quarter orientation;
- f23–36 independent lowered head checking the offscreen capsule;
- f37–38 lowered half lid, f39–40 closed eyes and small silent exhale;
- f41–43 softer half lid, f44–56 subtle asymmetric relaxed mouth/eye
  relief;
- f57–60 quarter orientation rising, f61–73 near-front rising;
- f74–86 settled forward relieved gaze;
- f87–88 matching horizontal eye-gaze half lid, f89–91 blink closed,
  f92–95 settled relief again.

The original character's short restrained motions are artist-directed
head/torso keyframes and continuous mild camera push. They are not
simulated breathing or manufactured lip-sync. All mouth variations are
silent reaction expressions, not phoneme cues.

The model reports each native head pivot alpha, distinct thresholded
head contours, actual source pupil centroid within the socket (from
visible dark pupil pixels), explicit closed pupil absence, each pose
bank and actual sampled native frame hash. Measured pupil movement
shows the initial down-right check and later higher/more centered
relieved gaze, rather than merely promising an offscreen eyeline.
The actual review sheet displays both scene framing and face detail;
the rendered motion is the final timing evidence.

## Editable original key faces

The output contains the actual native head cels and independently
editable cropped eye, brow, and lip layer assets, with a shared explicit
crop/pivot registration. It also generates a guarded existing
registered-pose-batch handoff for three artist-selected key states
(front check, lowered relief, front relief). In the separate
artist-pose-source directory, each compact facial drawing is placed
back on its exact registered full canvas, and the selected head, eyes,
brows and mouth are exposed as standard layered OpenRaster with
explicit neck pin. The actual visible ORA preserves original layer
order; the existing batch protection/fingerprinting and revision
workflow can be used for independent artwork revision. This is a
local editable pose library, not an arbitrary auto-retargeter. The
timeline continues using compact sprite crops for efficiency.

The output is published atomically to a fresh directory on Linux.
No published source recipe or previous generated fixture is modified.
The original prior mouth/face/hand assets are not overwritten.

Scope and limitation: the new shot is original stylized 2D cel artwork.
The expressions, silhouette and gaze are authored rather than generic
face replacements, but the inherited illustration and discrete pose
exposures do not establish photorealistic human anatomy, automated
acting realism, or professional studio quality.

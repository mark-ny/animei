# Animei

**An agent-first, local 2D ink, rig, animation and lip-sync engine.**

Animei is an independent, compact implementation of the core workflow found in professional digital animation tools. Instead of asking an agent to click a large desktop application, describe artwork and animation as JSON, render individual frames, inspect the motion, and export an MP4.

**Version 0.67.0 — working alpha, not a full replacement for Krita or a studio animation pipeline.** Animei renders art and animation that an artist or an agent supplies. It supports 2D mesh deformation, joint control and a small offline registered-cel brush editor. It does not automatically invent production-quality character drawings or provide a complete frame-by-frame studio pipeline, generative AI, or its own speech recognizer.

## Version 0.67: Threshold acting, portable artist palettes and guarded scene export

- Threshold is an original six-second 1080×1920/24fps silent limited-animation study with an opening doorway, authored body-facing change, three grounded steps and a small final gesture. All 144 native decoded frames were reviewed; brief boot overlap and stylized stiffness remain. This is editable 2D animation, not generated studio-grade artwork. See `docs/THRESHOLD.md`.
- The registered-cel painter adds a bounded 12-color local RGB palette with capture, use, removal and explicit portable JSON import/export. Both actual desktop and narrow Chromium workflows preserve registered source pixels, history and the guarded candidate-plan workflow; imported files are validated before changes. See `docs/ARTIST_PAINTER.md`.
- Direct scene rendering now snapshots local source identity and refuses publication if an observed referenced file changes during validation/render. Previously verified output is preserved. Two paired native HD renders retained exact MP4, decoded RGB and PCM parity for unchanged sources. Metadata-based checks are not cryptographic filesystem locking, and no general speed claim is made. See `docs/SCENE_RENDER_IDENTITY.md`.

## Version 0.66: Firstlight frontal acting, selection reflection and bounded opaque blending

- Firstlight is an original 5.5-second native 1080×1920/24fps silent limited-animation study, with four independently drawn head angles, 16 face/gaze drawings, a frontal planted weight shift and a hand-to-chest reaction leading to a closer expression. Actual all 132 decoded frames were reviewed. This is stylized authored 2D, not automatic studio-grade art or continuous 3D head rotation. See `docs/FIRSTLIGHT.md`.
- The registered-cel painter supports exact native horizontal and vertical hard-selection reflections, with geometry preview, explicit apply/cancel, exact RGBA preservation, collision/registration/alpha guards, reversible history and actual desktop/narrow Chromium workflows. No automatic resampling, arbitrary rotation, or physical stylus guarantee. See `docs/ARTIST_PAINTER.md`.
- Optional NumPy opaque-source/opaque-backdrop multiply and screen blends use a bounded uint16 specialization with exact integer parity. In one synthetic native HD grading fixture the measured median render improved 19.14s to 16.19s, with byte-identical decoded RGB/PCM and MP4; mixed-alpha paths unchanged. This does not promise a general speed or memory improvement. See `docs/OPAQUE_SOURCE_BLEND.md`.

## Version 0.65: Mothlight reaction acting, selection movement and fade-block mixing

- Mothlight is a six-second original staged reaction with braced posture, hand extension, a rising moth and a close expression change. The native 1080×1920/24fps silent study preserves the registered source, bounded camera and planted ankles. It is limited rigged animation, not automatic studio-grade character animation. See `docs/MOTHLIGHT.md`.
- The registered-cel painter adds reversible native-pixel movement and duplication of hard selections with a candidate preview, boundary/collision/pin guards, exact RGBA preservation and single-action history. See `docs/ARTIST_PAINTER.md`.
- The PCM mixer batches variable fade coefficients in bounded blocks without changing operation order. A fade-heavy seven-second fixture improved median wall time from 1.712s to 0.735s, with approximately 2.8% higher peak RSS and exact WAV/MP4 decoded parity in the tested project. No general performance claim. See `docs/AUDIO_MIX_FADE_BLOCKS.md`.

## Version 0.64: upright character acting, canvas rotation and faster bounded audio mixing

- Sunbridge is an original 4.5-second courier arrival and greeting with two planted steps, an upright recognition beat, a raised palm wrist wave, and a settled stance. It uses independently authored reusable layers and local Skylatch art; native 1080×1920, 24 fps, intentionally silent. Still limited animation rather than studio-quality automatic art. See `docs/SUNBRIDGE.md`.
- The registered-cel painter adds display-only 15-degree canvas rotation with mirror, zoom, native pointer mapping and panning. Rotation does not resample the exported native pixels or create history edits. See `docs/ARTIST_PAINTER.md`.
- A bounded constant-gain PCM block path reduces redundant per-sample calls without changing scalar mixing order, fade boundaries, or source guards. The eight-clip 45-second fixture lowered median mixing wall time from 20.204s to 11.575s; Python peak RSS increased about 2.5%. Actual native RGB/PCM and MP4 parity were verified for the test project. No universal speed or memory claim. See `docs/AUDIO_MIX_BLOCKS.md`.

## Version 0.63: visible grip/release acting and mirrored artist view

- Relay Release extends the original six-second Brace Step scene with registered open, curled, gripping and relaxed hand cels, localized half/closed eyelid poses, and a native close hand insert followed by a reaction shot. Original artwork source files and body timing remain intact; this is an editable limited-animation study, not full finger articulation or studio-grade character generation. See `docs/RELAY_RELEASE.md`.
- The offline registered-cel painter adds a horizontal Mirror view for checking proportions. Art, guides and native pointer coordinates remain aligned; toggling orientation does not change pixels, history or export. Real desktop and narrow Chromium mouse workflows verified; physical stylus/touch unverified. See `docs/ARTIST_PAINTER.md`. Renderer unchanged.

## Version 0.62: guarded project and audio source identity

- Ordinary local project and range-preview exports now check the validated manifest, referenced shots, artwork and audio sources before rendering and before publication. Shared file identity checks include filesystem change time to reject observed same-size edits with restored modification time. Native video and PCM parity verified for unchanged sources; these metadata guards are not filesystem locks or cryptographic authentication. See `docs/RENDER_SOURCE_IDENTITY.md`. Acting and artist tools are unchanged.

## Version 0.61: guarded straight-stroke drawing

- The offline registered-cel painter adds optional precision straight brush and eraser strokes. A display-only guide leaves the candidate pixels and history unchanged until release; a single native segment uses the locked starting pressure and existing opacity, selection, silhouette and glaze protections. Cancel keeps redo. Actual desktop and narrow Chromium workflows verified; physical stylus and touch remain unverified. See `docs/ARTIST_PAINTER.md`. Acting and rendering are unchanged.

## Version 0.60: precision artist navigation

- The offline registered-cel painter adds a Hand tool for pointer-captured pan, a true 1:1 native-pixel-to-CSS-pixel display mode, and center-preserving fit zoom where scroll bounds allow. Navigation is display-only: brush coordinates, selection gates, history, registered artwork and guarded export remain native. Actual desktop and narrow Chromium mouse workflows verified; physical touch/stylus unverified. See `docs/ARTIST_PAINTER.md`. The renderer and acting examples are unchanged in this release.

## Version 0.59: planted-foot acting, stroke stabilizer and bounded cached export

- Brace Step is a six-second native-HD acting study, using unchanged original Relaylight painted sources. The character shifts weight, takes two independently planted/released steps, grips and releases a lever, and recovers before the camera cuts closer. It is editable rigged 2D animation, not automatically generated studio-quality artwork; see `docs/BRACE_STEP.md`.
- The guarded registered-cel painter adds an optional 0–48 native-pixel trailing-brush stabilizer for brush and eraser, with a display-only guide and direct-input default. Frozen selection, material and alpha guards remain in force. Actual browser mouse workflows and synthetic pressure can be tested; physical stylus acceptance remains unverified. See `docs/ARTIST_PAINTER.md`.
- Prepared native frame exports use bounded encoded PNG snapshots and eliminate an unnecessary full-frame copy. Exact receipts, native decoded pixels/audio and encoded output are verified, including post-decode file replacement checks. In one large PNG fixture the median Python process peak RSS was 22.2% lower, with slower median wall time; FFmpeg memory is excluded and there is no general speed guarantee. See `docs/PREPARED_PNG_TRANSPORT.md`.

## Version 0.58: Relaylight painted acting, feathered material masks, and bounded review transport

- Relaylight is an original five-second, native-HD articulated lever-pull scene using independently generated original painted source illustrations, registered character parts, weighted limb meshes, planted boots, mechanism/hand contact, lamp payoff and matched close framing. All bundled illustration source assets are compressed WebP; the executable example is local and requires no model API. It demonstrates more detailed artwork supplied to the engine, not automatic studio-quality art generation. See `docs/RELAYLIGHT.md`.
- Optional feathered material masks soften color/tonal edit boundaries in the registered cel painter. The captured material weights remain frozen for edits, multiply with existing selections, and preserve guarded alpha when silhouette-locked. Desktop and narrow-viewport Chromium mouse interactions verified; physical stylus/touch remains unverified. See `docs/ARTIST_PAINTER.md`.
- Native scene revision, motion review and render comparison use bounded strip calculations and native hashes, and reject unexpected temporary-spool corruption. Baseline/candidate review results and actual native encoded/decoded media match. Scene revision peak Python memory decreased in the tested fixture; elapsed times vary, and there is no universal speed or RAM claim. See `docs/REVIEW_TRANSPORT.md`.

## Version 0.57: Skylatch full-body acting, material selection, and bounded lossless transport

- Skylatch is an original five-second native-HD full-body leap study with anticipation, separated airborne lead/trailing silhouettes, grounded landing compression and recovery. Edit registered cel artwork and camera individually; see `docs/SKYLATCH.md`. It is stylized limited animation, not automated studio-quality drawing.
- The registered cel painter supports selecting multiple disconnected similar-color material areas from the actual native source cel, optionally intersecting existing selections, for guarded localized color and lighting edits. See `docs/ARTIST_PAINTER.md`. Actual Chromium mouse workflows passed on desktop and narrow viewport; physical stylus/touch is unverified.
- Bounded strips carry RGB/RGBA lossless export bytes and independently decoded frame hashes without changing verified encoded/decoded media. See `docs/LOSSLESS_TRANSPORT.md`. Native test outputs matched the previous version exactly; memory improvements vary by workload and RGB export RSS was slightly higher in the tested example.

## Version 0.56: Paperlight acting, ink-preserving glazing, and consistent PNG receipts

- Paperlight is an original six-second native-HD study of a character opening a pressed-flower letter, with coordinated two-handed action, gentle torso and head movement, a matched close-up and a facial reaction. See `docs/PAPERLIGHT.md`. The original artwork and timing are editable; it remains stylized limited animation, not studio-grade automated art.
- The registered cel painter adds optional dark-ink protection during silhouette-locked brush and region-fill glazing. An adjustable value cutoff and smooth transition preserve dark linework and dark fills while retaining editable lighting and exact alpha/selection. See `docs/ARTIST_PAINTER.md`. Actual browser/stylus acceptance remains unverified.
- Native PNG verification now hashes and decodes one bounded private encoded-byte snapshot, detects observed source/path changes and cleans up temporary streams. A reproducible former mixed-revision receipt is rejected; full decoded RGBA and encoded hashes remain enforced. See `docs/PNG_SNAPSHOT.md`. This is correctness hardening, not a universal speed or memory improvement.

## Version 0.55: Emberstep full-body acting, tonal glazes, and alpha-only verification

- Emberstep extends the original Rainlight character into a 6.5-second native HD full-body lantern retrieval, weighted crouch, grounded recovery step and closer expression payoff. Editable authored layers, registered grip and sole contacts, and exact native reproduction are documented in `docs/EMBERSTEP.md`. This is stylized limited animation, not studio-grade automated character art.
- The native registered cel painter supports Normal, Multiply and Screen tonal glazes with a silhouette-locked brush or connected-region fill, retaining exact alpha, selection and guarded review. See `docs/ARTIST_PAINTER.md`. Actual browser/stylus acceptance remains unverified.
- Native PNG/checkpoint receipt verification, lossless export and immutable-source opacity checks scan only the alpha band for extrema while preserving full RGBA and encoded-byte verification. See `docs/ALPHA_SCAN.md`. Performance gains depend on workload and hardware; no universal speed or memory claim.

## Version 0.54: original Rainlight acting, soft cel finishing, and direct RGB packing

- Rainlight is a new 5.5-second native HD character-led study, with original three-quarter portrait drawings, separately inked eye and expression changes, articulated hand and sleeve, hair and scarf exposures, and a moth relighting a lantern. See `docs/RAINLIGHT.md`. This is stylized limited animation, not automatic studio-quality art.
- Optional graduated soft brush and eraser tips in the registered cel painter support restrained reflected light and shading with maximum per-stroke coverage, preserving selection, silhouette and guarded revision checks. See `docs/ARTIST_PAINTER.md`. Real browser and stylus acceptance remain unverified.
- Direct public Pillow RGB24 packing avoids an intermediate RGB raster per bounded strip when supported, preserving exact color and hidden RGB with a compatibility fallback. Isolated transport improved in tests; whole-project export did not show a consistent speed increase. See `docs/RASTER_STRIPS.md`.

## Version 0.53: Signalglass acting, native freehand selection, and bounded frame transport

- An original four-second Signalglass acting study raises an optical prop through separately rendered clothing and hand poses, aligns it to the eye, and settles into a sighting posture. See `docs/COURIER_SIGNALGLASS.md`. This is editable stylized animation, not production-grade automatic character art.
- Native-pixel freehand lasso selection constrains brush, eraser and connected recoloring to irregular shapes while protecting the exact guarded artist revision workflow. See `docs/ARTIST_PAINTER.md`. Browser/stylus acceptance remains unverified.
- Bound packed RGBA hashing and raw RGB encoder transport to full-width row bands, retaining exact pixel bytes and frame-clock verification. See `docs/RASTER_STRIPS.md`. The smaller transient buffers do not guarantee faster rendering or overall memory on every project.

## Version 0.52: windcatch acting, precision selection, and single-decode delivery

- The original four-second Windcatch sequence links independent airborne motion to registered hand contact, a weighted recoil and a grounded recovery in one native shot. See `docs/COURIER_WINDCATCH.md`. This remains stylized limited animation, not an automatic studio-quality generator.
- The offline registered cel painter gains a native-pixel rectangular marquee to constrain brush, eraser and connected fill; isolated guides, exact guarded candidate review and explicit application remain intact. See `docs/ARTIST_PAINTER.md`. Actual browser/stylus acceptance remains unverified.
- Cached export binds bounded, exact encoded frame bytes and strict receipt metadata, then decodes and verifies each frame exactly once at encoder input before complete guarded publication. Ordinary verification and independent recomposition still decode actual pixels. See `docs/EXPORT_DECODE.md`. No universal speed or memory guarantee.

## Version 0.51: silhouette-safe recoloring and faster verified checkpoint checks

- In the offline native cel painter, lock a silhouette to recolor existing visible ink or fill a connected visible region with a bounded color tolerance. The original alpha, disconnected regions, candidate review and explicit guarded application remain protected. See `docs/ARTIST_PAINTER.md` and `docs/ARTIST_PASS.md`. Native Canvas operations are tested; real browser/stylus acceptance remains unverified.
- Verify each committed native PNG through actual decoding and use an exact bounded encoded-byte SHA-256 recheck during the final guard of the same locked operation. This avoids a redundant full decode without trusting timestamps alone, preserving source identity, byte caps, independent recomposition and exact audio/video export. See `docs/CHECKPOINT_RECHECK.md`. No universal speed or memory guarantee.

## Version 0.50: gatehouse acting, cohesive artist passes and resumable render batches

- An original six-second three-shot gatehouse action study links a grounded lever pull, mechanically coordinated cutaway, warm gate opening and two deliberate steps. It is editable stylized animation, not automatically generated studio-quality character art. See `docs/COURIER_GATEHOUSE.md`.
- The native artist pass combines source-bound workspace requests, painter preparation, frozen numbered candidate PNGs, composed native frame review and explicit exact-plan acceptance into a three-command workflow. Translucent brush and eraser strokes maintain interior opacity across overlapping pointer samples. See `docs/ARTIST_PASS.md`. Actual browser and stylus acceptance remain unverified.
- A single immutable render-batch manifest creates balanced contiguous native jobs, resumes across range boundaries with a global new-frame cap, and assembles verified cached frames into one full-project audiovisual output. See `docs/RENDER_BATCH.md`. No universal RAM or speed guarantee.

## Version 0.49: original Watchtower scene, native cel painting and complete multi-job delivery

- An original four-second three-shot scene links a concentrated gaze, carefully registered button press and changing light to a small expression payoff. Native vertical HD output is reproducible from editable original assets; see `docs/COURIER_WATCHTOWER.md`.
- Draw or refine native transparent held cels in a small offline brush/eraser editor with onion skins, registration guides, bounded undo/redo and lossless candidate export; review and explicitly approve changes through the existing guarded project workflow. See `docs/ARTIST_PAINTER.md`. Real browser and stylus acceptance remain unverified.
- Assemble two to six verified contiguous native checkpoint jobs into a single full-project MP4 and exact whole-timeline audio clock, without concatenating compressed chunks. See `docs/FRAME_DELIVERY.md`. Actual 320-frame native proof matched a normal full render byte-for-byte; no universal speed or memory claim.

## Version 0.48: original profile performance, offline artist workspace and longer resumable rendering

- An original side-on portrait cut-in with separately authored face contours, linked expressions and warm reflected light replaces 24 frames of the frontal finale, preserving the original surrounding cuts and timing. See `docs/COURIER_BEACON_PROFILE.md`.
- Select held drawings and exact project time in a source-bound local artist workspace; prepare editable ORA passes and compare the actual before/after native project frames before separately approving the revision. See `docs/ARTIST_WORKSPACE.md`.
- Prepare up to 300 native vertical HD frames with an explicit bounded checkpoint budget, and bind all eight renderer options to resume verification and profiling. No default rendering arithmetic changes. See `docs/FRAME_JOB.md`.

## Version 0.47: expressive planted reaction, timeline-native artist passes and optional opaque affine rendering

- Replace the previously held finale with a motivated grounded recoil, reach and settle in the original native seven-shot story. Earlier source and timing remain intact. See `docs/COURIER_BEACON_GESTURE.md`.
- Author one to four registered cels using project timeline coordinates, inspect actual before/after composed frames and explicitly approve a portable isolated shot revision. See `docs/PROJECT_CELS.md`.
- Opt into conservative opaque-source RGB bicubic affine transforms only where exact opacity and interior coordinate guards hold. Default unchanged and other mappings retain the established path. See `docs/OPAQUE_AFFINE_RGB.md`.

## Version 0.46: complete original story, project-wide artist map and bounded mesh rasterization

- Complete the original courier's signal story with a registered wide beacon payoff and held ending. See `docs/COURIER_BEACON_FINALE.md`.
- Find the exact artwork selected across trimmed shots, inspect reused source drawings and native visual context, and choose the existing guarded artist edit workflow. See `docs/ARTIST_MAP.md`.
- Opt into bounded mesh rasterization tiles to reduce temporary allocation on large native triangles while preserving exact rendering arithmetic. Default unchanged. See `docs/MESH_RASTER_TILES.md`.

## Version 0.45: motivated reaction cutaway, coordinated cel authoring and faster dissolves

- An alternate original native 10.25-second courier story gives the reaction an explicit eye-line cutaway and editable reflected light on the return shot; original held artwork and body timing remain registered. See `docs/COURIER_SIGNAL_CUTAWAY.md`.
- Prepare 2–4 coordinated registered artist drawings for one held interval, review actual native scene context, then apply all accepted cels atomically without overwriting original artwork or unrelated tracks. See `docs/CEL_BATCH.md`.
- Optional bounded integer vectorization of premultiplied dissolves preserves exact RGBA arithmetic; a native 36-frame project rendered with identical video and PCM, approximately 33% sooner in the measured benchmark. Default unchanged; results vary with workload, no memory-reduction guarantee. See `docs/VECTOR_DISSOLVE.md`.

## Version 0.44: continuous original acting, new cel authoring and compact render assets

- Combine original native placement and reaction shots into a continuous 9.25-second silent film with a resolved terminal stance and matched checking face, preserving previous hand timing; see `docs/COURIER_PLACEMENT_REACTION_STORY.md`.
- Prepare layered local onion-skin guides and insert a newly drawn registered cel into an explicit held interval after independently rendered review. See `docs/CEL_INBETWEEN.md`.
- Opt into conservative transparent-tail source compaction for project rendering, preserving original source validation budgets, registration and mesh sampling. See `docs/COMPACT_RENDER_ASSETS.md`.

## Version 0.43: registered cel revisions, original reaction portrait and longer render verification

- Edit explicit integer-frame holds in one existing registered cel layer of an articulated scene without replacing the rig, camera or unrelated tracks. Plans fingerprint the contained source and preserve untouched frames. See `docs/HELD_CEL_EDIT.md`.
- A distinct original native four-second courier reaction portrait uses artist-authored head, gaze, blink and restrained silent facial states with separate editable registered key-pose artwork. This is stylized animation, not automatic anatomy or speech. See `docs/COURIER_REACTION_PORTRAIT.md`.
- Complete decoded render comparison supports bounded sequences up to 360 frames, 15 seconds and 768 million native pixels. The tested four-shot 238-frame original dialogue sequence matched every decoded RGB frame and PCM sample across two renderer configurations; no universal speed or memory guarantee. See `docs/RENDER_EQUIVALENCE.md`.

## Version 0.42: authored hand-release in-betweens and complete render equivalence

- Refine the native 5× placement insert with five independently authored hand cels rather than an abrupt pinch/open swap. Held finger contact, release timing, original wrist/sleeve movement, prop seat and cuts remain registered. Editable art includes distinct fingers and lighting masks; a stylized limited-animation example, not automatic anatomy. See `docs/COURIER_RELEASE_EXPOSURES.md` and `docs/COURIER_PLACEMENT_HAND_BANK.md`.
- Compare two complete bounded local project MP4s using independent full RGB24/PCM16 decoding, exact frame-clock verification and per-frame mismatch reports. All 120 frames of the native observatory baseline and two optional window-mode renders decode identically in the tested workload. Measured lower Python worker RSS does not establish a universal speed or system memory guarantee. See `docs/RENDER_EQUIVALENCE.md`.

## Version 0.41: match-on-action placement insert, detailed grip art and native cache profiling

- A new original three-shot edit of the balanced observatory action retains all five seconds of timing, replacing the central seating/release interval with a native re-inked 5× close insert. Exact mapped hand/prop, weighted-sleeve and light timing checks preserve action continuity before returning to the wide shot. See `docs/COURIER_PLACEMENT_INSERT.md`.
- An independently re-inked original macro grip adds more distinct finger, thumb, nail and forearm detail with explicit editable lighting masks. Original contact pins, source controls and unrelated assets remain unchanged; the hand silhouette is deliberately redrawn and still stylized. See `docs/COURIER_GRIP_REINK.md`.
- Compare bounded representative native ranges in fresh processes using existing renderer presets, with exact per-frame RGBA parity, timing and cache/RSS counters. On the tested native mesh scene, guarded window modes substantially reduce source conversion work and mesh windows reduce sampled process memory; timing varies, defaults are unchanged. See `docs/RENDER_COMPARE.md`.

## Version 0.40: refined courier body acting, composed observatory stage and one-command studio delivery

- Refine the original placement and retreat with a shallower crouch, tucked elbows, sustained gaze and three shorter steps while keeping the original registered artwork, camera, capsule seating/release and exact contact checks. Actual native before/after proof shows the intentional change; limited frontal puppet animation remains a limitation. See `docs/COURIER_BALANCED_PLACE.md`.
- Compose an original layered observatory environment around the existing courier and capsule scene, re-inking the published arch at native scale, adding atmospheric depth, perspective floor, a registered carved plinth and a restrained light response after contact. Source character rig and action are retained. The environment accepts the original and revised registered placement scenes. See `docs/COURIER_OBSERVATORY_STAGE.md`.
- Select a bounded local project range once to generate a real preview, verified lossless editor package, exact frame/sample cue sheets and optionally a complete referenced-source backup for restoration and independent verification. No GUI or editor-specific import claim. See `docs/STUDIO_DELIVERY.md`.

## Version 0.39: authored set-down action, registered cel lighting and portable editor cue sheets

- A new five-second native courier action places the capsule on a ledge, opens the grip and retreats with individually grounded feet. The authored trajectories, artwork, keyed pose exposures and explicit contact checks remain editable. This is a stylized limited-animation proof, not physical simulation or studio-quality certification. See `docs/COURIER_PLACE_RELEASE.md`.
- Apply explicit artist-defined shadow, key and rim masks to registered color layers while preserving original ink and exact source alpha. Edit hidden source masks in OpenRaster and explicitly re-bake the visible result. The example uses new original observatory artwork in two light treatments; not automatic or live relighting. See `docs/CEL_LIGHT.md`.
- Package a verified native lossless MOV with portable JSON/CSV cue sheets for shot trims, rational dissolve contributions and frame/sample boundaries. The baked media and cue sheets can be relocated and independently reverified with the source project. This is documented local interchange, not a tested editor-specific project format. See `docs/EDITOR_HANDOFF.md`.

## Version 0.38: local speech takes, editable ink-and-fill and editor-ready lossless masters

- Prepare an explicitly selected frame-aligned local WAV and an existing single registered A–H/X mouth bank on a silent shot. Use the pinned local Rhubarb recognizer, inspect the real waveform and held mouth cels, then apply explicit artist-reviewed corrections to a new project copy with the original PCM preserved. No recorded human-speech validation or automatic multi-pose lip-sync claim. See `docs/SPEECH_TAKE.md`.
- Fill explicitly seeded, bounded connected ink regions using an editable palette and optional artist-authored silhouette matte, retaining source ink, per-region masks and OpenRaster layers. Recolor without changing alpha or registered region geometry; reject leaks and stale inputs. See `docs/INK_FILL.md`.
- Export short native RGB or genuine RGBA ranges to a lossless QuickTime Animation MOV with exact normalized PCM, verified pixel/sample bytes and rational frame clock. Default MP4 unchanged; editor import support is not verified. See `docs/LOSSLESS_MASTER.md`.

## Version 0.37: clean-room story rebuild, multi-pose artwork handoff and resumable rendering

- Reproduce the original 238-frame matched signal story from published source and precisely pinned, locally installed dependencies using one command. Exact source and audio guards fail closed if the local toolchain changes the reference bytes; optional full native render and independent decode. See `docs/ACTING.md`.
- Export and non-destructively revise a batch of registered pose artwork via OpenRaster. Validate selected asset slots, transforms, source hashes, exact alpha and required pins without overwriting original drawings; reject conflicting edits to shared drawings. See `docs/REGISTERED_POSE_BATCH.md`.
- Prepare bounded lossless project preview frames into an explicit, verified local checkpoint cache. Resume only missing contiguous-tail frames, independently recompose on request, and export the complete cache through the normal video/audio encoder and verification. This improves recovery, not a guaranteed speed or RAM improvement. See `docs/FRAME_JOB.md`.

## Version 0.36: registered character continuity and offline timeline control

- Re-ink the original retrieval head and facial banks to align the courier’s identity with his existing close-up. An authored matching edit coordinates the initial gaze, head tilt and prop axis across the first cut while maintaining grip and original dialogue timing. Real native before/after comparisons demonstrate improvement but retain some pose differences; not an automatic anatomical or studio-quality guarantee. See `docs/COURIER_IDENTITY_REINK.md` and `docs/ACTING.md`.
- Generate a local, self-contained HTML request builder for the existing guarded timeline editor. Propose trims, reorder shots, choose dissolve modes and review anchors, inspect exact structural contributor mapping and acknowledge possible audio desynchronization. The page downloads inert JSON, never changes source files or applies edits automatically. Actual trusted generated event tests pass in a simulated DOM; real browser acceptance is pending. See `docs/TIMELINE_EDITOR.md`.

## Version 0.35: original multi-shot signal story and guarded timeline edits

- Compose an original four-shot narrative: retrieve the capsule, speak the existing sample-aligned diagnostic line, match into a detailed newly inked insert, and illuminate the matching stone arch and route. Explicit grips and cut-landmark registration are checked, and the original speech is preserved through a positioned PCM clip. This is a stylized limited-animation workflow example, not a claim of studio-quality art. See `docs/COURIER_SIGNAL_INSERT.md` and `docs/ACTING.md`.
- Plan explicit changes to existing shot trims, order and dissolves, inspect actual native before/after frames with exact contributor mapping, then apply to an independent project copy. Audio remains timeline-relative and changes that can affect sync require explicit acknowledgement; invalid clip overflow is refused. See `docs/TIMELINE_EDIT.md`.

## Version 0.34: continuous registered head turn and guarded audio edits

- Add two independently inked matched head orientations, with registered blink, brow and rest-mouth artwork. A single-shot synthetic dialogue example replaces the previous hard cut with a discrete cel head turn through the silent pause, preserving the exact original audio and recognized mouth timing. This is an authored limited-animation example, not automatic fluid 3D or production-quality animation. See `docs/COURIER_TURN_PORTRAIT.md` and `docs/ACTING.md`.
- Plan explicit edits to existing PCM clip timing, fades and gain. Audition before/after lossless PCM and sample changes, then apply a checksum-bound request to a fresh independently copied project; all visual shot data and source recordings remain unchanged. Verify the revised closure and replay both auditions. This does not automatically fix lip-sync after retiming. See `docs/AUDIO_EDIT.md`.

## Version 0.33: expressive courier dialogue and measured local preview resources

- Independently registered original courier portraits in two orientations, with expressive eye/brow banks, nine distinct mouth shapes per pose, native weighted sleeves and a pinned capsule. The five-second synthetic spoken diagnostic uses locally recognized Rhubarb cues, authored phrase-linked gestures and a blink-masked cut. This demonstrates a working lip-sync and acting workflow, not validated human-speech accuracy or studio-quality art. See `docs/COURIER_DIALOGUE_PORTRAIT.md` and `docs/ACTING.md`.
- Run a bounded actual local Linux project preview through native scene composition, encoding and independent full decode, while sampling worker and subprocess RSS and recording cumulative CPU usage. The exact source interval and audio alignment are verified; an optional sampled resource threshold and wall timeout stop the process group without publishing incomplete outputs. These are observed measurements, not a hard memory limit or another machine's performance guarantee. See `docs/RENDER_DIAGNOSTIC.md`.

## Version 0.32: refined retrieval posture and consecutive-frame motion review

- Revise the original courier’s shoulder, hand, boot and compressed-sleeve artwork with paired registered ink and unchanged mesh geometry. An authored tucked retrieval path narrows the stance and holds the prop closer to the torso, with grounded feet and grip alignment checked. Actual matched frames demonstrate the changes; the artwork remains stylized, not a studio-quality guarantee. See `docs/COURIER_REFINEMENT.md` and `docs/ACTING.md`.
- Inspect consecutive native frames in a bounded local report: exact adjacent visible/alpha changes, projected rigid-control displacement, speeds and accelerations, source exposure changes and user-selected advisory thresholds. Review actual frames and context; these measurements are not an aesthetic score or deformed-mesh tracking. See `docs/MOTION_REVIEW.md`.

## Version 0.31: original grounded courier animation and optional exact held-frame reuse

- Original registered adult courier with distinct head/torso/face poses, articulated sleeves and trousers, and a separate grasping hand. The 108-frame example performs an authored step, bend, capsule retrieval and recovery with verified grounded feet and grip continuity. This is a stylized limited-animation example, not a studio-quality artistic guarantee. See `docs/COURIER_PICKUP_ART.md` and `docs/ACTING.md`.
- Opt into `ANIMEI_FRAME_REUSE=1` to reuse only one exact prior evaluated RGBA result, subject to a fixed 16 MiB frame cap, immutable scene identity and strict state equality. Existing raster cache budget and default behavior are unchanged. Native held frames showed substantial render-work savings; continuously animated scenes may gain nothing and incur overhead. See `docs/PERFORMANCE.md`.

## Version 0.30: artist keyframe requests, registered asset intake and shot revision

- Generate an offline keyframe editor for selected existing numeric tracks. Queue explicit value/easing or move/copy operations, inspect before/after curves and download an inert request for the guarded plan/apply CLI. No automatic application. Actual lockbox light timing and preserved hand motion were independently verified; real browser acceptance remains pending. See `docs/KEYFRAME_EDITOR.md`.
- Import explicitly selected original PNG drawings and flat OpenRaster layers into a new aligned, registered scene and rig with declared offsets, pivots, held variants and validated contact pins, retaining exact source pixels. See `docs/ASSET_INTAKE.md`.
- Substitute a single revised shot into an independently copied project while preserving other shots, timeline trims, transitions and audio references. Inspect and verify a checksum-bound plan before applying; render and review the revised output independently. See `docs/SHOT_REPLACE.md`.

## Version 0.29: local review workbench, asset inspection and keyframe editing

- Inspect actual source alpha, cropped and posed layer passes, pivots and registered contact pins at a chosen scene frame. Selected artwork can be handed off as registered OpenRaster layers; advisory weak-pin flags require artist review. See `docs/ASSET_INSPECTOR.md`.
- Inspect existing explicit transform keys, create a checksum-bound edit plan, and apply it to a new independent scene with before/after curves and rendered frame comparison. The lockbox example retimes its light without modifying artwork or unrelated channels. See `docs/KEYFRAME_EDIT.md`.

- Build a self-contained, offline, read-only review workbench with a selected or freshly rendered video, shot timeline, frame-addressed playback controls and local review artifacts. Structural video checks and JS event tests pass; actual browser playback and layout were not verified in this release environment. See `docs/WORKBENCH.md`.

## Version 0.28: registered prop inserts and optional scan-resistant caching

- Original independent medium and close-up lockbox drawings with registered grips, wrist anchors and rotating dial. Both art sizes support non-destructive registered OpenRaster revision; a three-shot cause/effect example verifies explicit mapped cut landmarks and a continuous hand turn, with the box remaining closed. See `docs/LOCKBOX_INSERT.md` and `docs/ACTING.md`.
- Opt into `ANIMEI_CACHE_SCAN_RESISTANT=1` with an explicit positive cache budget to limit cyclical eviction of recently accessed immutable source buffers. Existing default is unchanged. Measured source conversion work was reduced on the tested native layered scene, with exact raw and encoded parity; timings and total process memory vary. See `docs/PERFORMANCE.md`.

## Version 0.27: editable face lighting layers and scene revision review

- New original registered portrait separates skin/base, shadow, highlight and clean linework into editable per-pose layers, removing the prior nose blur artifact. Existing OpenRaster handoff demonstrates non-destructive palette revision with unchanged alpha and source assets; a silent reaction example animates linked facial layers and motivated map lighting. See `docs/LAYERED_FACE_PORTRAIT.md` and `docs/ACTING.md`.
- Compare selected actual evaluated native frames of two preserved revisions of the same shot, with exact RGBA, alpha and neutral-matte change bounds, layer/source differences, and a before/after contact sheet. This is a technical comparison tool, not automated aesthetic approval. See `docs/SCENE_REVISION.md`.

## Version 0.26: refined portrait acting and opt-in affine source-cache windows

- New original native portrait drawings refine head proportions, hair and directional value, downward gaze and hand shapes while retaining explicitly registered rig and map contacts. The silent decision example uses authored gaze anticipation, a held map contact, blink-masked pose redraw and a resolving gesture. See `docs/REFINED_DIALOGUE_PORTRAIT.md` and `docs/ACTING.md`. This remains stylized illustration, not automatic professional anime.
- Existing opt-in `ANIMEI_AFFINE_WINDOW=1` now also applies bounded transparent-tail affine windows to eligible positive-budget cached source conversions. It preserves source coordinates, exact decoded pixels and cache accounting, with measured substantial reduction in repeated source conversions on tested portrait samples; total memory and throughput vary. Default cache behavior is unchanged. See `docs/PERFORMANCE.md`.

## Version 0.25: pose-specific dialogue, registered map gesture and audio review

- Original native medium-shot explorer portrait with independently authored attentive/front face drawings, registered pose-specific phoneme banks, a connected weighted sleeve and a map-pointing gesture. The two-shot dialogue example uses local synthetic speech, official Rhubarb mouth cues and an explicit artist mouth-cel correction; it does not establish real human phonetic accuracy. See `docs/DIALOGUE_PORTRAIT_ASSETS.md` and `docs/ACTING.md`.
- Review a bounded project range as exact pre-AAC PCM, a waveform image and frame/sample JSON with selected authored mouth tracks, shot and clip timing, and optional artist annotations. Explicitly distinguishes absolute audio ranges from preview-relative sample rounding. See `docs/AUDIO_REVIEW.md`.

## Version 0.24: heel-toe stride, authored turn drawings and local setup doctor

- Compile optional artist-registered heel and toe contacts with bounded foot pitch during stance transitions. The original portal stride uses independently authored intermediate torso/head drawings and tapered trouser silhouettes, with a more extended support leg and clearer toe-off and heel strike. See `docs/PORTAL_STRIDE.md` and `docs/ACTING.md`. This is authored, stylized motion, not automatic balance physics.
- Run the offline local dependency doctor (`python -m anime_engine.doctor`, optionally `--require-mesh`) for a small actual render, decode and audio check. See `docs/LINUX_SETUP.md`. It reports local dependencies and bounded smoke measurements without installing software or promising performance on another computer.

## Version 0.23: profile walking, portal depth and faster opaque lighting blends

- Original native full-body side and rear-side explorer artwork combines registered grounded feet, weighted trousers, linked turn drawings and a physically opening, matte-clipped portal with foreground occlusion. The authored six-second walking scene has visible body movement and a turn. See `docs/PORTAL_PROFILE.md` and `docs/ACTING.md`.
- Specialize the optional NumPy nonnormal blend path for wholly opaque backdrop blocks using exact integer math; transparent and mixed-backdrop handling retains the legacy general path. The measured lighting kernel is faster on the tested captured blocks, with exact native RGBA/MP4 parity; total render timing remains mixed. See `docs/PERFORMANCE.md`.

## Version 0.22: authored in-between drawings, motivated lighting and optional affine windows

- Original native explorer art adds an intermediate head drawing, an adjusted hand and sleeve pose, matched surface illumination, and a separately authored doorway reveal. A three-shot example uses existing linked drawings, camera and matte tools. See `docs/LIT_EXPLORER.md` and `docs/ACTING.md`.
- Optional `ANIMEI_AFFINE_WINDOW=1` reduces eligible source conversion input (uncached since 0.22, also explicitly cached since 0.26) without changing registered coordinates or decoded pixels; observed wall times are mixed and overall memory is unchanged. See `docs/PERFORMANCE.md`. The default renderer is unchanged.

## Version 0.21: linked expressions, three-quarter staging and optional low-memory meshes

- Compile linked, pose-specific head, eye, brow and mouth drawings atomically so mutually registered face variants switch together. An independently drawn native three-quarter explorer performs a two-shot lantern reaction. See `docs/THREE_QUARTER_EXPLORER.md` and `docs/ACTING.md`.
- Opt into bounded private mesh texture windows using `ANIMEI_MESH_TEXTURE_WINDOW=1`; original full-texture behavior remains default. Tested native full-body frames match exactly with lower sampled process memory, but throughput may be slower. See `docs/PERFORMANCE.md`.

## Version 0.20: grounded full-body acting, geometry revisions and guided studio

- Compile artist-authored grounded steps with independently locked sole position and pitch. A fresh original full-body explorer performs a step, crouch, lantern pickup and recovery with two connected trouser meshes and visible feet. See `docs/ACTING.md`.
- Review the changed silhouette of a registered drawing before applying a checksum-bound, independently saved artwork revision; preserve explicit pivot and mesh coverage. See `docs/GEOMETRY_REVISION.md`.
- Use the optional guided local studio CLI for validated project creation, resource checks, storyboard and actual range preview, revision comparison, portable recovery, and independently verified export. See `docs/STUDIO.md`. Human visual and audio approval remains necessary.

## Version 0.19: registered art revisions, bilateral grip and resource preflight

- Export selected registered artwork and drawing variants as editable OpenRaster layers, then import alpha-preserving revisions into a new independent scene with source checksums, stable drawing identities and untouched asset preservation. See `docs/REGISTERED_ORA.md`.
- Compile artist-directed secondary hand position and orientation to follow a moving prop using a compatible articulated chain and explicit local limits, complementing a primary grip mount. Original bilateral explorer proof verifies both hands on one compass. See `docs/ACTING.md`.
- Inspect scene/project decoded source memory and simultaneous overlap workload with a configurable tracked-resource budget, without modifying the source or claiming an exact process RSS guarantee. See `docs/PERFORMANCE.md`.

## Version 0.18: native-resolution ink, rigid held props and layer passes

- Re-rasterize trusted original path and ink recipe artwork at a chosen canvas resolution with consistently registered rig and mesh anchors. The native vertical explorer example is drawn directly at 1080×1920. See `docs/NATIVE_INK.md`.
- Bake a rigid artist-registered prop mount to follow a moving hand's world transform, with an optional held release and editable keys. The native explorer lift example verifies a mounted compass during an authored gesture. See `docs/ACTING.md`.
- Export and independently verify selected visible scene layers or a single explicitly selected hidden matte as lossless RGBA PNG sequences, retaining transforms, mattes and original depth evaluation. See `docs/TIMELINE.md` and `docs/PERFORMANCE.md`.

## Version 0.17: match-on-action editing and faster artist blending

- Verify authored hard-cut landmark position and velocity continuity using explicit scene registration, and review pairs of actual boundary images using artist-selected projected landmarks. An original three-shot compass discovery example includes an independently re-inked insert, activation and reaction. See `docs/ACTING.md` and `docs/SHOT_MATCH.md`.
- Accelerate nonnormal lighting blends using optional NumPy, with bounded scratch, exact integer alpha equations, pixel-identical output and a scalar fallback. Measured repeated native-HD frame-rendering benchmark is substantially faster with NumPy, with additional memory for the dependency. See `docs/PERFORMANCE.md`.

## Version 0.16: cinematic staging, camera framing and artist lighting

- Assemble independently editable background, prop, character and foreground depth groups and camera staging into a normal scene. The original twilight observatory example retains the explorer's registered rig. See `docs/STAGING.md`.
- Preserve specified screen composition when panning, zooming or rolling the camera using artist-authored scene-point framing knots and optional canvas-coverage checks. An original discovery scene demonstrates prop-directed acting and contact. See `docs/ACTING.md`.
- Opt into multiply, screen and additive blend modes with alpha-correct source-over compositing, including live mattes. Default normal rendering retains exact prior behavior. See `docs/SCENE.md` and `docs/PERFORMANCE.md`.

## Version 0.15: deformable sleeve rigging, dialogue motion and live mattes

- Author continuous weighted mesh strips with explicitly registered joint anchors, bounded skin weights, actual bind-raster and pose validation. The original explorer's sleeve bends as connected artwork instead of two rotating overlapping sprites. See `docs/MESH_STRIP.md`.
- Anchor artist-authored smooth motion knots to sample-verified dialogue phrases, coordinating gestures, gaze and facial timing without changing recognized lip cues. The original synthetic-dialogue demonstration uses the official local Rhubarb recognizer; no human phonetic-accuracy claim. See `docs/ACTING.md`.
- Clip independently animated artwork or lighting to another layer's evaluated alpha via bounded runtime mattes, including transformed cels and meshes. Existing scenes are unchanged; no nested masks or blend-mode simulation. See `docs/SCENE.md` and `docs/PERFORMANCE.md`.

## Version 0.14: articulated part authoring, controlled motion arcs and alpha-correct dissolves

- Author registered independently drawn limb/hand/face parts with explicit control pivots, adjacent joint anchors, editable depth and hand/expression variants. Compile a normal scene; the original explorer example is fully reproducible. See `docs/RIG_PARTS.md`.
- Compile artist-authored cubic Hermite motion curves to editable per-frame transform keys with continuous mathematical angle/speed constraints. An integrated original five-second gesture proof uses the registered explorer rig; it demonstrates connected articulated motion, not automatic anatomical deformation. See `docs/ACTING.md`.
- Opt into premultiplied-alpha cross-dissolves for transparent project frames, maintaining legacy output unless selected. Verify exact rational RGBA interpolation and transparent PNG source mapping; intentional overlapping-image dissolve remains. See `docs/TIMELINE.md` and `docs/PERFORMANCE.md`.

## Version 0.13: dialogue-anchored acting, pose libraries and transparent export

- Anchor authored gaze, expression and body performance beats to named sample-exact intervals of a verified local dialogue WAV. The local Rhubarb demonstration preserves existing mouth selections and synchronized audio; timing annotations are artist-provided, not inferred human-speech alignment. See `docs/ACTING.md`.
- Maintain a reusable registered pose atlas with stable character layer identities, locked art, declared landmarks and per-pose depth order. Review a model sheet and compile editable held poses as exposure tracks. See `docs/POSE_ATLAS.md`.
- Export and independently verify bounded frame ranges as lossless RGBA PNG sequences with source frame/shot timing and authored alpha. Opaque source artwork remains opaque. These are video-only compositor assets; use the range preview for audio. See `docs/TIMELINE.md` and `docs/PERFORMANCE.md`.

## Version 0.12: artist-reviewed lip sync, cel registration and range previews

- Use a trusted local Rhubarb installation, then correct specific quantized mouth frames non-destructively with baseline-bound artist reviews and explicit silence diagnostics. The optional real-runtime integration test verifies locally synthesized speech with official Rhubarb 1.14.0; it does not establish human-speech recognition accuracy. See `docs/ACTING.md`.
- Align independently cropped or rotated character drawings to a reference canvas using explicit artist-supplied landmarks, review the fit visually and publish a separate registered PNG, ready for exposure-sheet cels. See `docs/REGISTRATION.md`.
- Render selected timeline intervals at full, half or quarter resolution with original shot transitions and synchronized absolute audio windows. Review and verify the MP4 locally without exporting the entire project. See `docs/TIMELINE.md` and `docs/PERFORMANCE.md`.

## Version 0.11: editable exposure sheets and safer local lip sync

- Author frame-by-frame registered drawings, integer holds, independent expression tracks and animator notes. Retime, insert and duplicate exposures non-destructively; compile and preview real scene frames. See `docs/EXPOSURE_SHEET.md`.
- Validate local speech input, normalize to bounded verified PCM, time-limit a trusted locally installed Rhubarb executable and strictly validate emitted timed cue JSON before atomically saving. See `docs/ACTING.md`. Integration tests exercise a labeled fake recognizer; a real Rhubarb runtime and recorded-voice recognition test are still required.
- Profile a native-resolution layered HD multi-shot project and verify actual decoded timing. See `docs/PERFORMANCE.md`; no speedup is claimed where repeated tests disagree.

## Version 0.10: coordinated performance, visual storyboards and local audio clips

- Compile shared performance cues with anticipatory and delayed facial expressions synchronized to editable body poses, retaining independently authored blinks. See `docs/ACTING.md` and `examples/performance_cue_demo.py`.
- Review actual timeline frames as paginated contact sheets with source-frame references, dissolve weights and editable planning notes. See `docs/STORYBOARD.md` and `python -m anime_engine.storyboard --help`.
- Mix up to eight explicitly trimmed and positioned local PCM clips with bounded gains and fades, preserving exact project timing and portable backup closure. See `docs/TIMELINE.md` and `examples/project_audio_mix_demo.py`. Legacy single master audio remains supported.
- These are local artist-directed engineering features, not automatic visual generation, automatic acting or speech recognition.

## Version 0.9: grounded gait, portable project bundles and cross-shot dissolves

- Compile artist-authored bilateral touchdown and swing phrases into smooth contact-locked steps with preserved body and arm animation. Original 108-frame lateral walk diagnostic verifies planted feet remain fixed; not an automatic physics or terrain system. See `docs/ACTING.md`, `examples/gait_phrase_demo.py`.
- Package the exact validated project manifest and referenced local artwork, cues and master audio into bounded, digest-checked ZIP bundles. Recover to a new directory without replacing originals (atomic restore supported on Linux). See `docs/PROJECT_HISTORY.md` and `python -m anime_engine.project_bundle --help`.
- Add opt-in frame-aligned two-shot dissolves with overlap-aware project length, bounded decoding and continuous master audio; existing hard cuts unchanged. See `docs/TIMELINE.md`, `examples/project_dissolve_demo.py`.

## Version 0.8: project narration, moving grips and recovery checkpoints

- Project timelines accept one bounded, local master PCM WAV track starting at project time zero. Verified frame-authoritative AAC timing spans scene cuts with deterministic padding/trimming. Shot-level audio remains rejected rather than inconsistently mixed. See `docs/TIMELINE.md`, `docs/PERFORMANCE.md` and `examples/project_audio_demo.py`.
- Articulated two-link hands can follow moving prop-local contact anchors with optional joint-angle limits, preserving independently authored prop motion and release. See `docs/ACTING.md` and `examples/pinch_grip_demo.py`. No collision simulation or automatic anatomical rigging.
- Content-addressed project checkpoints compare shot ordering/trims and validated local scene/artwork/cue/audio dependencies, and restore to a new manifest without overwriting or silently ignoring changed assets. See `docs/PROJECT_HISTORY.md`. Checkpoints are manifest recovery, not full media backups.

## Version 0.7: editable mouth timing and multi-shot projects

- Bake authored Rhubarb-compatible mouth cues to editable frame-exact cels, with overlap-based quantization, bounded short-closure preservation and diagnostics for unrepresented cue intervals. Preserves independent blinks, poses and authorized local narration. See `docs/ACTING.md` and `examples/lip_bake_demo.py`. This does not provide speech recognition.
- Author a local multi-shot project manifest with matching dimensions/fps, half-open source ranges, explicit trim/reorder/save operations and one active decoded source scene. See `docs/TIMELINE.md` and `examples/timeline_demo.py`.
- `render-project` streams all silent project shots through one encoder; `verify-project` validates local MP4 timing and full decode. See `docs/PERFORMANCE.md` and `examples/project_export_demo.py`. Audio-bearing source scenes are rejected rather than silently dropped. Version 0.8 adds one project-level master audio track; v0.9 adds opt-in dissolves. Independent shot audio mixing remains future work.

## Version 0.6: expressive face authoring and frame-aligned audio

- Artist-named hidden alternative layers become editable held-cel tracks for eyelids, brows and expressions with preserved registration and parent controls. See `docs/AUTHORING.md` and `examples/make_face_cels_demo.py`.
- Reusable frame-exact blink and wink phrases are compiled from authored open/half/closed eye drawings, with independent eye control and no changes to unrelated pose channels. See `docs/ACTING.md` and `examples/blink_demo.py`. Use either explicit cel tracks or a blink recipe for each eye, not both on the same layer.
- Frame-authoritative audio alignment and MP4 verification make narration padding/trimming explicit and check the decoded timeline. See `docs/PERFORMANCE.md`.
- These are original neutral engineering proofs, not automatic face drawing, phoneme recognition, or a studio-quality animation claim.

## Version 0.5: pen contact and editable grip landmarks

- Timed scene-coordinate contact paths and target-local offsets support a pen nib tracing two strokes while preserving authored hand orientation. See `docs/ACTING.md` and the original neutral `examples/pen_contact_demo.py`.
- Editable grip landmarks and explicit artwork depth order preserve separate rear fingers, prop and foreground thumb. See `docs/AUTHORING.md` and `examples/hand_grip/`.
- Optional PatchCache uses exact integer translation/crop fast paths; contact benchmark and decoded-pixel parity documented in `docs/PERFORMANCE.md`.
- These are bounded 2D engineering features: no automatic finger articulation, collision solver, live deformation masks, production artwork or studio-quality guarantee.

## Version 0.4: contact-aware acting and artwork

- World-space IK endpoint locks with explicit/captured anchors and frame-aligned fades; visual calibration recorded in [acting recipes](docs/ACTING.md).
- Editable paint-time alpha clips and optional bounded brush smoothing: [authoring guide](docs/AUTHORING.md). Live deforming masks and automatic gait are not included.
- A two-touch cache avoids one-use camera-patch eviction churn. Exact full-HD pixel comparisons and measured memory/time tradeoffs are in the [performance guide](docs/PERFORMANCE.md). Caching defaults off; profile first.

## Version 0.3: production toolchain

- Reusable named pose phrases with holds, blends and additive secondary movement: [acting recipes](docs/ACTING.md).
- Pressure-sensitive tapered ink and validated named-layer rig templates: [authoring guide](docs/AUTHORING.md).
- Optional bounded raster caching, profiling, encoder stall protection and decoded-frame verification: [performance guide](docs/PERFORMANCE.md).

The three engineering workstreams are independently implemented and integrated with regression tests. A professional production still needs original art, deliberate character acting and review.

## Features

- Headless antialiased vector-like ink and paint: paths (line and cubic), polygon, ellipse, rounded rectangle, layered transparency, visible/hidden layers.
- Import and export **editable OpenRaster (.ora)** artwork; compatible normal-alpha layers and opaque groups, local bounded parsing. Export PNG sprites and merged preview.
- Deterministic scene JSON, sparse keyframes, easing, parent transforms and pivots, opacity, depth/layer order, camera pan/zoom/rotation.
- Cel switching, blink/pose alternatives, nine mouth-shape cels, Rhubarb-compatible timed cues. Closed mouth in gaps.
- Articulated two-joint reach constraints; weighted skeletal meshes and timed morphs for expressive artwork. Optional NumPy CPU rasterizer. Rigcheck verifies every frame for flipped triangles and reports target distances.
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

For articulation, install the optional mesh dependency and render the original non-brand calibration actor:

```bash
python -m pip install -e ".[mesh]"
python examples/make_rig_demo.py renders/rig
macro-anime rigcheck renders/rig/rig-scene.json
macro-anime render renders/rig/rig-scene.json --out renders/rig/proof.mp4
macro-anime ora-import renders/rig/ink/artwork.ora --out renders/import
```

Read [rig setup and deformation](docs/RIG.md). Read [scene and ink document format](docs/SCENE.md) and the [architecture study and roadmap](docs/ARCHITECTURE.md). See [NOTICES.md](NOTICES.md) for provenance and third-party licensing. No upstream code, executables, artwork, private narration or model weights are bundled here.

## Design philosophy

Separate the drawing, rig, timing and renderer. Use a canonical character sheet, articulated parts, head/eye/hand poses, real mouth shapes and clear staging. Never confuse a moving image with good animation. Design an opening, purposeful acting beat, and actual-speed proof before rendering the entire film.

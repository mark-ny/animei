# Refined original profile stride and registered boot/turn banks

```sh
python -m examples.portal_stride_demo native-stride
python -m anime_engine validate native-stride/portal-refined-scene.json
python -m anime_engine validate native-stride/portal-turn-scene.json
```

The original full-body native portal source is regenerated without changing the former example or identity. The new refined scene preserves native 1080×1920 dimensions, pelvis, neck, ankle, shoulder and lantern-grip geometry, door matte, stage and foreground jamb. New independently inked intermediate turn head, brows, expressive eyes, mouth and torso show a partial pack and narrowed cheek plane with a trailing hair lock. The intermediate pose uses distinct source paths rather than blending or shifting the old profile/rear head. It has the same fixed attachment points. `portal-refined-model-sheet.json` extends the original `pose_states` with a complete `mid` bank; use linked pose groups for profile → mid → away. Re-inked trouser contours narrow the knee slightly and replace broad banding with localized fabric folds, preserving the existing weighted mesh and exact joint anchors. The actual renderer checks bind alpha coverage of both changed trouser drawings.

Each foot now has four independently drawn boot states (flat, heel, toe-off, swing), not rotated PNGs. Flat is the original boot; heel raises the toe contour, toe-off raises the heel contour, swing has its own flexible sole. Explicit native registered landmarks in the model sheet:

| Foot | Ankle | Flat sole | Heel contact | Toe contact |
|---|---|---|---|---|
| Left | [275,1635] | [300,1666] | [239,1666] | [346,1666] |
| Right | [410,1635] | [435,1666] | [374,1666] | [481,1666] |

All boot states keep the same ankle attachment. The heel and toe drawings preserve their respective solid contact pixels; the opposite edge genuinely lifts. Swing has no contact. The flat boot also has solid heel/toe landmark support and can be rigidly rotated about those planted anchors in the grounded-gait planner. **Do not both pre-tilt the drawn boot and perform a second large heel/toe roll**: choose the registered rigid flat art with accurate FK rolling, or choose an appropriate artist-drawn phase state and solve its pose explicitly. This prevents double lift or apparent slipping. A short swing drawing can provide extra flex at a known airborne phase. Neither the source nor the artist operation changes feet on its own.

The refined sample saves actual native profile and mid-turn previews and all original/variant source art. Verify animated frame-by-frame support, knee bend, silhouette and foreground occlusion with the acting tools. For far-arm counter-swing, retain the existing sleeve and hand relative orientations and rotate the shoulder control together; don't bend a rigid authored sleeve independently. The original figure is deliberately stylized; the model sheet is editable, not an automatic anatomy generator.

The focused production tests check that independent profile/mid/away silhouettes differ, all intermediate facial cels fit their head, boot ankle/heel/toe registration physically exists in alpha, non-planted edge genuinely lifts, and new trousers retain hip/knee/ankle coverage. The native fixture independently checks the new mesh-bind alpha and sampled joint motion via the actual renderer.

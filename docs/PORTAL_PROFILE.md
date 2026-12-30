# Original full-body profile explorer and physical portal staging

```sh
python -m examples.portal_profile_demo native-portal
python -m anime_engine validate native-portal/portal-profile-scene.json
python -m anime_engine validate native-portal/portal-away-scene.json
```

This is independently drawn native 1080×1920 full-body profile artwork of the original fictional explorer. The key profile/rear-side head and torso shapes are drawn from explicit new paths, not rotated old frontal artwork. The rear-side bank shows the bob covering a cheek and an original travel pack behind the shoulder. The identity maintains navy bob, gold pins and hoop, copper complexion, teal eye, teal jacket, travel strap and boots. Both boots face right. The scene contains a physically opening two-leaf stone observatory door, warm interior with receding floor lines, a near foreground jamb that occludes the walker, and a separately tracked ground shadow. All images are original native rasterizations from editable path coordinates.

`portal-model-sheet.json` records exact source pivots, grade y1666, right sole [435,1666], left sole [300,1666], lantern grip [558,780], authored atomic pose-state layer filename mapping and door constraints. Both leg branches use continuously weighted trouser strips with independently pivoted boot art and exact ground contacts. The artist mesh verification tests hip rotations ±35° and positive relative knee bends 0–85° at sampled combinations, checks actual bind alpha coverage and joint anchors. These are sampled safe ranges, not proof for all combinations. Use the grounded gait planner and check every animated frame; near/far sleeve and hand are specific authored poses parented to the upper arm and maintain source grip, so do not change elbow/wrist relative rotations without a replacement articulated sleeve.

The door has independent `door-left` and `door-right` art layers, clipped to a hidden `portal-aperture` matte. They translate from x=0 toward −176/+176 to reveal the warm interior; the artist can animate `portal-reveal` opacity. The foreground `door-front` jamb occupies the right edge (x950+) and actually covers the character rather than faking a disappearance with opacity. Use a grounded step-and-pelvis trajectory, tracked ground shadow and a coherent hold as appropriate. For the rear-side turn, switch `head-art`, `torso-art`, `eyes-art`, `brows-art` and `mouth-art` together with the existing linked pose workflow. These native full-canvas pose banks are memory-bounded; load only the selected pose and face variants needed by each shot.

The source outputs actual front/profile closed-door and rear-side open-door preview frames. The sample is deliberately stylized original illustration; it is not a photoreal or automatic professional animation engine claim. Motion quality, exact foot plants and frame-by-frame continuity are verified in the separate acting proof.

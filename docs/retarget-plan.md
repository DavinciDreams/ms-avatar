# Retarget Plan

Source assets:

- `public/assets/ops.vrm`: VRoid/VRM source with expression presets.
- `public/assets/ops_generated_face.glb`: generated static 3D face mesh.
- `public/assets/opsaligned.glb`: user-aligned source scene with `ops.vrm` face and generated mesh at matching scale.
- `public/generated/ops_alignment_report.json`: mesh/material/shape-key report.

## Current Finding

`ops.vrm` has a clean `Face` mesh with shape keys and VRM expression presets:

- `aa` -> `Fcl_MTH_A`
- `ih` -> `Fcl_MTH_I`
- `ou` -> `Fcl_MTH_U`
- `ee` -> `Fcl_MTH_E`
- `oh` -> `Fcl_MTH_O`
- `blink` and emotion presets are present too.

`ops_generated_face.glb` is a dense static mesh:

- 220,600 vertices
- 289,481 polygons
- original had no shape keys
- no VRM metadata

Generated transfer output:

- `public/generated/ops_generated_face_visemes.glb`
- `public/generated/ops_aligned_face_visemes.glb`
- `public/generated/ops_jaw_wiggle.glb`
- `public/generated/ops_shape_transfer_report.json`
- `public/generated/ops_aligned_shape_transfer_report.json`
- `public/generated/ops_jaw_wiggle.report.json`

The transfer outputs now contain morph targets:

- `aa`
- `ih`
- `ou`
- `ee`
- `oh`

The procedural jaw output contains:

- `jaw_wiggle` morph target
- `jaw_wiggle_loop` animation clip
- parameter source: `public/generated/procedural_jaw_wiggle.json`
- tank copy: `/tank/3d/assets/animation-rigs/procedural/ops-jaw-wiggle.glb`

## Practical Path

1. Align `ops_generated_face.glb` to the `ops.vrm` head/face.
2. Decide whether it is a full head replacement or a face patch.
3. If it is a face patch, bind it to the VRM head and hide/keep selected original face materials.
4. Create or refine shape keys on the generated mesh for `aa`, `ih`, `ou`, `ee`, and `oh`.
5. Use the VRM `Face` shape keys as visual references. The current pass uses nearest-surface/barycentric transfer from `opsaligned.glb` because the topology differs.
6. Drive both the VRM expression manager and generated mesh shape keys from the same audio viseme signal. The browser prototype now does this.

Direct shape-key copying is not possible unless the meshes share topology. This generated mesh does not share topology with the VRM face, so the next step is deformation transfer or manual/procedural shape-key creation.

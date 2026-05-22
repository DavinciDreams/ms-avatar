import argparse
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


def import_gltf(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    return [obj for obj in bpy.data.objects if obj not in before]


def world_bbox(objects):
    points = []
    for obj in objects:
        if obj.type != "MESH":
            continue
        points.extend(obj.matrix_world @ Vector(corner) for corner in obj.bound_box)
    if not points:
        return None
    low = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    high = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    return low, high, high - low, (low + high) * 0.5


def object_summary(objects):
    rows = []
    for obj in objects:
        if obj.type != "MESH":
            continue
        rows.append(
            {
                "name": obj.name,
                "vertices": len(obj.data.vertices),
                "polygons": len(obj.data.polygons),
                "shape_keys": list(obj.data.shape_keys.key_blocks.keys()) if obj.data.shape_keys else [],
                "materials": [slot.material.name for slot in obj.material_slots if slot.material],
            }
        )
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--vrm", type=Path, required=True)
    parser.add_argument("--face", type=Path, required=True)
    parser.add_argument("--out-blend", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    args = parser.parse_args(argv)

    clear_scene()
    vrm_objects = import_gltf(args.vrm)
    ops_meshes = [obj for obj in vrm_objects if obj.type == "MESH"]
    face_vrm = next((obj for obj in ops_meshes if obj.name.startswith("Face")), None)
    head_bone = next((obj for obj in bpy.data.objects if obj.name == "J_Bip_C_Head"), None)

    generated_objects = import_gltf(args.face)
    generated_meshes = [obj for obj in generated_objects if obj.type == "MESH"]

    vrm_face_bbox = world_bbox([face_vrm] if face_vrm else ops_meshes)
    generated_bbox = world_bbox(generated_meshes)

    if vrm_face_bbox and generated_bbox:
        _, _, vrm_size, vrm_center = vrm_face_bbox
        _, _, generated_size, generated_center = generated_bbox
        target_height = vrm_size.z * 0.82
        current_height = max(generated_size.z, 0.0001)
        scale = target_height / current_height

        for obj in generated_meshes:
            obj.name = f"ops_generated_{obj.name}"
            obj.scale *= scale
            bpy.context.view_layer.objects.active = obj

        generated_bbox_scaled = world_bbox(generated_meshes)
        _, _, _, generated_center_scaled = generated_bbox_scaled

        offset = Vector((vrm_center.x, vrm_center.y - 0.035, vrm_center.z + 0.02)) - generated_center_scaled
        for obj in generated_meshes:
            obj.location += offset
            obj.display_type = "TEXTURED"

    for obj in ops_meshes:
        obj.hide_select = True

    report = {
        "vrm": str(args.vrm),
        "generated_face": str(args.face),
        "head_bone_found": bool(head_bone),
        "vrm_meshes": object_summary(ops_meshes),
        "generated_meshes": object_summary(generated_meshes),
        "vrm_face_bbox": [list(v) for v in vrm_face_bbox] if vrm_face_bbox else None,
        "generated_bbox_aligned": [list(v) for v in world_bbox(generated_meshes)] if generated_meshes else None,
        "retarget_notes": [
            "Generated mesh has no shape keys, so VRM expression targeting requires creating shape keys or binding it as a rigid/weighted face patch.",
            "ops.vrm has a Face mesh with VRM expression presets; use it as source for aa/ih/ou/ee/oh/blink reference shapes.",
        ],
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2))
    args.out_blend.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.out_blend))
    print(args.report)
    print(args.out_blend)


if __name__ == "__main__":
    main()

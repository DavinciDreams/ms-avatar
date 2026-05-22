import argparse
import json
import math
import shutil
import sys
from pathlib import Path

import bpy


def smoothstep(edge0, edge1, value):
    if edge0 == edge1:
        return 0.0
    t = max(0.0, min(1.0, (value - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def find_mesh(name):
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj.name == name:
            return obj
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj.name.startswith(name):
            return obj
    raise RuntimeError(f"Could not find mesh {name!r}")


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


def add_jaw_shape_key(obj, params):
    if obj.data.shape_keys is None:
        obj.shape_key_add(name="Basis")
    if params["shapeKey"] in obj.data.shape_keys.key_blocks:
        obj.shape_key_remove(obj.data.shape_keys.key_blocks[params["shapeKey"]])

    basis = obj.data.shape_keys.key_blocks["Basis"]
    jaw = obj.shape_key_add(name=params["shapeKey"])
    inv = obj.matrix_world.inverted()

    moved = 0
    max_weight = 0.0
    for index, basis_vertex in enumerate(basis.data):
        world = obj.matrix_world @ basis_vertex.co

        lower = 1.0 - smoothstep(params["lowerStartZ"], params["lowerEndZ"], world.z)
        width = 1.0 - smoothstep(0.0, params["halfWidthX"], abs(world.x - params["centerX"]))
        front = 1.0 - smoothstep(0.0, params["frontFalloff"], abs(world.y - params["frontY"]))
        weight = lower * width * max(0.22, front)

        if weight <= 0.0001:
            continue

        moved += 1
        max_weight = max(max_weight, weight)
        target_world = world.copy()
        target_world.z -= params["downAmount"] * weight
        target_world.y += params["forwardAmount"] * weight
        jaw.data[index].co = inv @ target_world

    return moved, max_weight


def add_looping_animation(obj, params):
    bpy.context.scene.frame_start = min(params["openFrames"])
    bpy.context.scene.frame_end = max(params["openFrames"])
    bpy.context.scene.render.fps = params["fps"]

    key = obj.data.shape_keys.key_blocks[params["shapeKey"]]
    for frame in params["openFrames"]:
        phase = (frame - params["openFrames"][0]) / max(1, params["openFrames"][-1] - params["openFrames"][0])
        key.value = 0.5 - 0.5 * math.cos(phase * math.tau * 2.0)
        key.keyframe_insert("value", frame=frame)

    if obj.data.shape_keys.animation_data and obj.data.shape_keys.animation_data.action:
        action = obj.data.shape_keys.animation_data.action
        action.name = "jaw_wiggle_loop"
        for fcurve in action.fcurves:
            for point in fcurve.keyframe_points:
                point.interpolation = "SINE"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--tank-out", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:])

    params = json.loads(args.config.read_text())
    source = Path(params["source"])
    output = args.out or Path(params["output"])
    tank_output = args.tank_out or Path(params["tankOutput"])

    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(source))
    obj = find_mesh(params["destinationMesh"])
    moved, max_weight = add_jaw_shape_key(obj, params)
    add_looping_animation(obj, params)

    for other in bpy.data.objects:
        other.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(output),
        export_format="GLB",
        use_selection=True,
        export_morph=True,
        export_animations=True,
        export_materials="EXPORT",
    )

    tank_output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(output, tank_output)

    report = {
        "output": str(output),
        "tankOutput": str(tank_output),
        "shapeKey": params["shapeKey"],
        "movedVertices": moved,
        "maxWeight": max_weight,
        "params": params,
    }
    report_path = output.with_suffix(".report.json")
    report_path.write_text(json.dumps(report, indent=2))
    print(output)
    print(tank_output)
    print(report_path)


if __name__ == "__main__":
    main()

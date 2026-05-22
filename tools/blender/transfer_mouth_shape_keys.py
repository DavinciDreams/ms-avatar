import argparse
import json
import sys
from pathlib import Path

import bmesh
import bpy
import mathutils
from mathutils import Vector
from mathutils.bvhtree import BVHTree


KEY_MAP = {
    "aa": "Fcl_MTH_A",
    "ih": "Fcl_MTH_I",
    "ou": "Fcl_MTH_U",
    "ee": "Fcl_MTH_E",
    "oh": "Fcl_MTH_O",
}


def world_bbox(obj):
    points = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    low = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    high = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    return low, high, high - low, (low + high) * 0.5


def find_mesh(name_prefix):
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj.name.startswith(name_prefix):
            return obj
    raise RuntimeError(f"Could not find mesh starting with {name_prefix!r}")


def ensure_basis(obj):
    if obj.data.shape_keys is None:
        obj.shape_key_add(name="Basis")
    return obj.data.shape_keys.key_blocks["Basis"]


def align_dest_to_source(source, dest):
    _, _, src_size, src_center = world_bbox(source)
    _, _, dst_size, dst_center = world_bbox(dest)
    scale = (src_size.z * 0.92) / max(dst_size.z, 0.0001)
    dest.scale *= scale
    bpy.context.view_layer.update()
    _, _, _, dst_center = world_bbox(dest)
    dest.location += Vector((src_center.x, src_center.y - 0.035, src_center.z)) - dst_center
    bpy.context.view_layer.update()


def build_source_bvh(source):
    bm = bmesh.new()
    bm.from_mesh(source.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    return bm, BVHTree.FromBMesh(bm)


def transfer_key(source, dest, bm, bvh, dest_key_name, source_key_name):
    source_basis = source.data.shape_keys.key_blocks["Basis"]
    source_key = source.data.shape_keys.key_blocks[source_key_name]
    dest_basis = dest.data.shape_keys.key_blocks["Basis"]
    dest_key = dest.shape_key_add(name=dest_key_name)

    src_inv = source.matrix_world.inverted()
    src_world = source.matrix_world
    dest_inv = dest.matrix_world.inverted()

    for index, basis_vertex in enumerate(dest_basis.data):
        dest_world = dest.matrix_world @ basis_vertex.co
        dest_in_source = src_inv @ dest_world
        close_location, _normal, tri_index, _distance = bvh.find_nearest(dest_in_source)
        if tri_index is None:
            dest_key.data[index].co = basis_vertex.co
            continue

        face = bm.faces[tri_index]
        verts = [vert.index for vert in face.verts[:3]]
        origin = [source_basis.data[i].co for i in verts]
        moved = [source_key.data[i].co for i in verts]
        moved_location = mathutils.geometry.barycentric_transform(close_location, *origin, *moved)
        delta_world = src_world.to_3x3() @ (moved_location - close_location)
        dest_key.data[index].co = dest_inv @ (dest_world + delta_world)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--blend", type=Path)
    parser.add_argument("--gltf", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--auto-align", action="store_true")
    parser.add_argument("--dest-prefix", default="ops_generated")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:])

    if args.blend:
        bpy.ops.wm.open_mainfile(filepath=str(args.blend))
    elif args.gltf:
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.object.delete()
        bpy.ops.import_scene.gltf(filepath=str(args.gltf))
    else:
        raise RuntimeError("Provide --blend or --gltf")

    source = find_mesh("Face")
    dest = find_mesh(args.dest_prefix)
    ensure_basis(source)
    ensure_basis(dest)

    if args.auto_align:
        align_dest_to_source(source, dest)
    bm, bvh = build_source_bvh(source)
    transferred = []
    try:
        for dest_key, source_key in KEY_MAP.items():
            if source_key in source.data.shape_keys.key_blocks:
                transfer_key(source, dest, bm, bvh, dest_key, source_key)
                transferred.append({"dest": dest_key, "source": source_key})
    finally:
        bm.free()

    for obj in bpy.data.objects:
        obj.select_set(False)
    dest.select_set(True)
    bpy.context.view_layer.objects.active = dest

    args.out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(args.out),
        export_format="GLB",
        use_selection=True,
        export_morph=True,
        export_materials="EXPORT",
    )
    args.report.write_text(
        json.dumps(
            {
                "source": source.name,
                "destination": dest.name,
                "transferred": transferred,
                "destination_vertices": len(dest.data.vertices),
                "destination_shape_keys": list(dest.data.shape_keys.key_blocks.keys()),
            },
            indent=2,
        )
    )
    print(args.out)
    print(args.report)


if __name__ == "__main__":
    main()

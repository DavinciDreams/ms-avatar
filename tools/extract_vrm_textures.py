#!/usr/bin/env python3
import argparse
import json
import struct
from pathlib import Path


def read_glb(path: Path):
    with path.open("rb") as file:
        if file.read(4) != b"glTF":
            raise ValueError(f"{path} is not a binary glTF/VRM file")
        version = struct.unpack("<I", file.read(4))[0]
        if version != 2:
            raise ValueError(f"Unsupported glTF version: {version}")
        file.read(4)

        json_length = struct.unpack("<I", file.read(4))[0]
        json_type = file.read(4)
        if json_type != b"JSON":
            raise ValueError("First GLB chunk is not JSON")
        gltf = json.loads(file.read(json_length).decode("utf-8"))

        bin_length = struct.unpack("<I", file.read(4))[0]
        bin_type = file.read(4)
        if bin_type != b"BIN\x00":
            raise ValueError("Second GLB chunk is not BIN")
        binary = file.read(bin_length)
        return gltf, binary


def safe_name(value: str, fallback: str) -> str:
    value = value or fallback
    return "".join(char if char.isalnum() or char in "._-" else "_" for char in value)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("vrm", type=Path)
    parser.add_argument("--out", type=Path, default=Path("public/generated/textures"))
    args = parser.parse_args()

    gltf, binary = read_glb(args.vrm)
    args.out.mkdir(parents=True, exist_ok=True)

    buffer_views = gltf.get("bufferViews", [])
    for index, image in enumerate(gltf.get("images", [])):
        view_index = image.get("bufferView")
        if view_index is None:
            continue
        view = buffer_views[view_index]
        start = view.get("byteOffset", 0)
        length = view["byteLength"]
        mime = image.get("mimeType", "image/png")
        ext = ".jpg" if mime == "image/jpeg" else ".png"
        name = safe_name(image.get("name"), f"image_{index}") + ext
        output = args.out / f"{index:02d}_{name}"
        output.write_bytes(binary[start : start + length])
        print(output)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
import argparse
import json
import struct
from pathlib import Path


def align4(data: bytes, pad: bytes = b"\x00") -> bytes:
    remainder = len(data) % 4
    if remainder == 0:
        return data
    return data + pad * (4 - remainder)


def read_glb(path: Path):
    with path.open("rb") as file:
        if file.read(4) != b"glTF":
            raise ValueError(f"{path} is not a GLB/VRM file")
        version = struct.unpack("<I", file.read(4))[0]
        if version != 2:
            raise ValueError(f"Unsupported GLB version {version}")
        file.read(4)

        json_length = struct.unpack("<I", file.read(4))[0]
        json_type = file.read(4)
        if json_type != b"JSON":
            raise ValueError("First chunk is not JSON")
        gltf = json.loads(file.read(json_length).decode("utf-8"))

        bin_length = struct.unpack("<I", file.read(4))[0]
        bin_type = file.read(4)
        if bin_type != b"BIN\x00":
            raise ValueError("Second chunk is not BIN")
        binary = file.read(bin_length)
        return gltf, binary


def write_glb(path: Path, gltf: dict, binary: bytes):
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_chunk = align4(json_bytes, b" ")
    bin_chunk = align4(binary, b"\x00")
    total_length = 12 + 8 + len(json_chunk) + 8 + len(bin_chunk)
    with path.open("wb") as file:
        file.write(b"glTF")
        file.write(struct.pack("<I", 2))
        file.write(struct.pack("<I", total_length))
        file.write(struct.pack("<I", len(json_chunk)))
        file.write(b"JSON")
        file.write(json_chunk)
        file.write(struct.pack("<I", len(bin_chunk)))
        file.write(b"BIN\x00")
        file.write(bin_chunk)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--image-index", type=int, required=True)
    parser.add_argument("--replacement", type=Path, required=True)
    parser.add_argument("--mime-type", default="image/png")
    args = parser.parse_args()

    gltf, binary = read_glb(args.input)
    image = gltf["images"][args.image_index]
    view_index = image["bufferView"]
    views = gltf["bufferViews"]
    view = views[view_index]
    old_start = view.get("byteOffset", 0)
    old_length = view["byteLength"]
    old_end = old_start + old_length

    replacement = align4(args.replacement.read_bytes(), b"\x00")
    delta = len(replacement) - old_length
    new_binary = binary[:old_start] + replacement + binary[old_end:]

    view["byteLength"] = len(replacement)
    image["mimeType"] = args.mime_type

    for other in views:
      offset = other.get("byteOffset", 0)
      if offset > old_start:
          other["byteOffset"] = offset + delta

    gltf["buffers"][0]["byteLength"] = len(new_binary)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_glb(args.output, gltf, new_binary)
    print(args.output)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
import argparse
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter


def ellipse_mask(size, feather=18):
    mask = Image.new("L", size, 0)
    px = mask.load()
    width, height = size
    cx, cy = width / 2, height / 2
    rx, ry = width * 0.48, height * 0.48
    for y in range(height):
        for x in range(width):
            value = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
            if value <= 1:
                px[x, y] = 255
    return mask.filter(ImageFilter.GaussianBlur(feather))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--face", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--x", type=float, default=0.50)
    parser.add_argument("--y", type=float, default=0.43)
    parser.add_argument("--w", type=float, default=0.34)
    parser.add_argument("--h", type=float, default=0.42)
    parser.add_argument("--opacity", type=float, default=0.62)
    args = parser.parse_args()

    base = Image.open(args.base).convert("RGBA")
    face = Image.open(args.face).convert("RGBA")
    width, height = base.size

    crop_side = min(face.size)
    left = (face.width - crop_side) // 2
    top = max(0, int((face.height - crop_side) * 0.42))
    face = face.crop((left, top, left + crop_side, top + crop_side))

    target_size = (int(width * args.w), int(height * args.h))
    face = face.resize(target_size, Image.Resampling.LANCZOS)
    face = ImageEnhance.Color(face).enhance(0.82)
    face = ImageEnhance.Contrast(face).enhance(0.92)
    face = ImageEnhance.Brightness(face).enhance(1.05)

    mask = ellipse_mask(target_size)
    mask = ImageEnhance.Brightness(mask).enhance(args.opacity)

    x = int(width * args.x - target_size[0] / 2)
    y = int(height * args.y - target_size[1] / 2)

    output = base.copy()
    output.alpha_composite(face, (x, y))
    blended = Image.composite(output, base, Image.new("L", base.size, 0))
    blended.paste(face, (x, y), mask)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    blended.save(args.out)
    print(args.out)


if __name__ == "__main__":
    main()

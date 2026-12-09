#!/usr/bin/env python3
"""Create an exact 9:16 RGB image reference without cropping the artwork."""
import argparse
from pathlib import Path
from PIL import Image


def main():
    p = argparse.ArgumentParser()
    p.add_argument("input")
    p.add_argument("output")
    p.add_argument("--width", type=int, default=768)
    p.add_argument("--height", type=int, default=1365)
    p.add_argument("--background", default="white", help="PIL color used for letterboxing")
    args = p.parse_args()

    src = Image.open(args.input).convert("RGB")
    target_ratio = args.width / args.height
    src_ratio = src.width / src.height
    # If the difference is negligible, resize directly. Otherwise preserve all artwork
    # with a centered letterbox rather than silently cropping or stretching it.
    if abs(src_ratio - target_ratio) <= 0.01:
        out = src.resize((args.width, args.height), Image.Resampling.LANCZOS)
        offset = (0, 0)
    else:
        scale = min(args.width / src.width, args.height / src.height)
        fitted = src.resize((round(src.width * scale), round(src.height * scale)), Image.Resampling.LANCZOS)
        out = Image.new("RGB", (args.width, args.height), args.background)
        offset = ((args.width - fitted.width) // 2, (args.height - fitted.height) // 2)
        out.paste(fitted, offset)

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    out.save(args.output, quality=95, subsampling=0)
    print(f"input={src.width}x{src.height} output={out.width}x{out.height} offset={offset} path={args.output}")


if __name__ == "__main__":
    main()

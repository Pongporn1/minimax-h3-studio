#!/usr/bin/env python3
"""Call a running MiniMax H3 Colab Studio Pro (Cell 5 Gradio bridge) to animate an image."""
import argparse
import json
import shutil
import sys
import time
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", required=True, help="Gradio public URL from Colab Cell 5 (https://xxxx.gradio.live)")
    p.add_argument("--token", required=True, help="H3 Studio bridge token from Colab Cell 5")
    p.add_argument("--image", required=True, help="Source or prepared image path")
    p.add_argument("--output", required=True, help="Destination MP4 path")
    p.add_argument("--duration", type=int, default=10, choices=[5, 6, 8, 10])
    p.add_argument("--steps", type=int, default=20, choices=[8, 12, 16, 20])
    p.add_argument("--fps", type=int, default=48, choices=[24, 30, 40, 48])
    p.add_argument("--motion", default="skill_motion", choices=["skill_motion", "cinematic_power"])
    p.add_argument("--extra", default="", help="Additional scene-specific direction")
    p.add_argument("--extra-file", default=None, help="File containing additional scene-specific direction")
    p.add_argument("--resolution", default="hd_576p", choices=["standard_512", "hd_576p", "hd_720p"])
    p.add_argument("--upscale", default="anime_2x", choices=["none", "anime_2x"])
    p.add_argument("--seed", type=int, default=42, help="Seed integer (-1 for random)")
    args = p.parse_args()

    extra = args.extra
    if args.extra_file:
        extra = Path(args.extra_file).read_text().strip()

    from gradio_client import Client, handle_file

    t0 = time.time()
    print(f"connecting to {args.url} ...", file=sys.stderr, flush=True)
    client = Client(args.url, verbose=False)
    print(
        f"submitting {args.motion} ({args.duration}s, {args.steps} steps, {args.fps} fps RIFE, res={args.resolution}, upscale={args.upscale}, seed={args.seed})...",
        file=sys.stderr,
        flush=True,
    )
    try:
        video_res, status_text = client.predict(
            handle_file(str(Path(args.image).resolve())),
            args.duration,
            args.steps,
            args.fps,
            args.motion,
            extra,
            args.token,
            args.resolution,
            args.upscale,
            args.seed,
            api_name="/generate_video",
        )
    except Exception as e:
        sys.exit(f"generation failed ({round(time.time() - t0, 1)}s): {type(e).__name__}: {e}")

    video_path = video_res.get("video") if isinstance(video_res, dict) else video_res
    if not video_path or not Path(video_path).is_file():
        sys.exit(f"unexpected video output: {video_res!r} (status={status_text!r})")

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(video_path, out)
    print(json.dumps({
        "output": str(out),
        "status": status_text,
        "requested": {
            "duration_s": args.duration,
            "steps": args.steps,
            "fps": args.fps,
            "motion": args.motion,
            "resolution": args.resolution,
            "upscale": args.upscale,
            "seed": args.seed,
        },
        "bytes": out.stat().st_size,
        "elapsed_s": round(time.time() - t0, 1),
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

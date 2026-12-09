#!/usr/bin/env python3
"""Normalize a generated MP4 to exact duration/fps, optionally silent, and review frames."""
import argparse
import json
import subprocess
from pathlib import Path


def run(cmd):
    return subprocess.run(cmd, check=True, text=True, capture_output=True).stdout


def main():
    p = argparse.ArgumentParser()
    p.add_argument("input")
    p.add_argument("output")
    p.add_argument("--duration", type=float, default=10.0)
    p.add_argument("--fps", type=int, default=40)
    p.add_argument("--keep-audio", action="store_true")
    p.add_argument("--frames-dir", default=None)
    p.add_argument("--crf", type=int, default=18)
    args = p.parse_args()
    if Path(args.input).resolve() == Path(args.output).resolve():
        raise SystemExit("input and output must differ")

    vf = f"fps={args.fps}"
    cmd = ["ffmpeg", "-y", "-i", args.input, "-vf", vf, "-t", str(args.duration)]
    if not args.keep_audio:
        cmd += ["-an"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", str(args.crf), args.output]
    subprocess.run(cmd, check=True)

    if args.frames_dir:
        d = Path(args.frames_dir)
        d.mkdir(parents=True, exist_ok=True)
        for name, t in (("start", "0"), ("middle", str(max(args.duration / 2, 0.01))), ("end", str(max(args.duration - 0.05, 0.01)))):
            subprocess.run(["ffmpeg", "-y", "-ss", t, "-i", args.output, "-frames:v", "1", str(d / f"{name}.png")], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    probe = subprocess.run([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=index,codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames",
        "-of", "json", args.output
    ], check=True, text=True, capture_output=True)
    data = json.loads(probe.stdout)
    print(json.dumps({"output": args.output, "duration_seconds": args.duration, "fps": args.fps, "silent": not args.keep_audio, "media": data}, indent=2))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Convert any MP4 into a true seamless forward crossfade loop (zero duplicate frame at wrap)."""
import argparse
import json
import subprocess
from pathlib import Path


def probe_video(path: Path) -> tuple[float, int]:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=r_frame_rate,nb_frames",
        "-of", "json", str(path),
    ], text=True)
    s = json.loads(out)["streams"][0]
    num, den = s["r_frame_rate"].split("/")
    fps = float(num) / float(den)
    nb_frames = int(s["nb_frames"])
    return fps, nb_frames


def main():
    p = argparse.ArgumentParser()
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--fade", type=float, default=1.25, help="Crossfade overlap in seconds (default 1.25)")
    p.add_argument("--crf", type=int, default=15)
    args = p.parse_args()

    fps, total_frames = probe_video(args.input)
    fade_frames = max(6, min(int(round(args.fade * fps)), total_frames // 3))
    body_frames = total_frames - fade_frames
    offset_frames = body_frames - fade_frames
    fade_sec = fade_frames / fps
    offset_sec = offset_frames / fps

    # Body starts at fade_frames..total_frames-1; tail overlaps with 0..fade_frames-1
    # so final frame lands smoothly on original[fade_frames-1] -> wraps cleanly to original[fade_frames]!
    fc = (
        f"[0:v]trim=start_frame={fade_frames}:end_frame={total_frames},setpts=PTS-STARTPTS[a];"
        f"[0:v]trim=start_frame=0:end_frame={fade_frames},setpts=PTS-STARTPTS[b];"
        f"[a][b]xfade=transition=fade:duration={fade_sec:.6f}:offset={offset_sec:.6f},format=yuv420p[v]"
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(args.input),
        "-filter_complex", fc, "-map", "[v]",
        "-r", str(round(fps)),
        "-c:v", "libx264", "-preset", "medium", "-crf", str(args.crf),
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an",
        str(args.output),
    ], check=True)

    out_fps, out_frames = probe_video(args.output)
    print(json.dumps({
        "input": str(args.input),
        "output": str(args.output),
        "fps": round(out_fps, 3),
        "frames": out_frames,
        "duration_s": round(out_frames / out_fps, 3),
        "fade_s": round(fade_sec, 3),
        "bytes": args.output.stat().st_size,
    }, indent=2))


if __name__ == "__main__":
    main()

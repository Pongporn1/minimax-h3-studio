#!/usr/bin/env python3
"""Validate/remux a generated MP4, optionally strip audio, and extract review frames."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path


def run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def probe(path: Path) -> dict:
    result = run([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_type,codec_name,width,height,r_frame_rate,duration,nb_frames:format=duration,size",
        "-of", "json", str(path),
    ])
    data = json.loads(result.stdout)
    if not any(s.get("codec_type") == "video" for s in data.get("streams", [])):
        raise ValueError(f"No video stream found in {path}")
    return data


def duration_seconds(data: dict) -> float:
    value = data.get("format", {}).get("duration")
    if value is None:
        for stream in data.get("streams", []):
            if stream.get("codec_type") == "video" and stream.get("duration"):
                value = stream["duration"]
                break
    if value is None:
        raise ValueError("Could not determine video duration")
    return float(value)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Generated source MP4")
    parser.add_argument("output", type=Path, help="Final MP4 path (must differ from input)")
    parser.add_argument("--silent", action="store_true", help="Drop every audio stream")
    parser.add_argument("--frames-dir", type=Path, help="Optional directory for start/middle/end PNG review frames")
    args = parser.parse_args()

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        parser.error("ffmpeg and ffprobe must be installed and available on PATH")
    source = args.input.expanduser().resolve()
    output = args.output.expanduser().resolve()
    if not source.is_file():
        parser.error(f"Input does not exist: {source}")
    if source == output:
        parser.error("Output must be a different path from input")
    if output.suffix.lower() != ".mp4":
        parser.error("Output must use the .mp4 extension")

    source_info = probe(source)
    output.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source)]
    if args.silent:
        cmd += ["-map", "0:v:0", "-c:v", "copy", "-an"]
    else:
        cmd += ["-map", "0", "-c", "copy"]
    cmd += ["-movflags", "+faststart", str(output)]
    run(cmd)

    output_info = probe(output)
    streams = output_info.get("streams", [])
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    if args.silent and has_audio:
        raise RuntimeError("Audio stream is still present after silent remux")

    if args.frames_dir:
        frames_dir = args.frames_dir.expanduser().resolve()
        frames_dir.mkdir(parents=True, exist_ok=True)
        duration = duration_seconds(output_info)
        sample_times = [0.0, duration / 2.0, max(0.0, duration - 0.05)]
        labels = ["start", "middle", "end"]
        for label, timestamp in zip(labels, sample_times):
            frame = frames_dir / f"{label}.png"
            run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-ss", f"{timestamp:.3f}", "-i", str(output),
                "-frames:v", "1", str(frame),
            ])

    report = {
        "input": str(source),
        "output": str(output),
        "duration_seconds": duration_seconds(output_info),
        "streams": streams,
        "silent": not has_audio,
        "size_bytes": output.stat().st_size,
        "source_stream_count": len(source_info.get("streams", [])),
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        if exc.stderr:
            print(exc.stderr, file=sys.stderr, end="")
        print(f"Command failed with exit code {exc.returncode}", file=sys.stderr)
        raise SystemExit(exc.returncode)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1)

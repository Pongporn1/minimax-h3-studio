#!/usr/bin/env python3
"""Submit an image to the deployed Modal H3 Studio (H200) API and poll until MP4 is ready."""
import argparse
import base64
import json
import os
import sys
import time
import urllib.request
from pathlib import Path


def _load_saved_env():
    env_file = Path.home() / ".config" / "h3_modal" / "env"
    if not env_file.is_file():
        return
    for line in env_file.read_text().splitlines():
        line = line.strip().removeprefix("export ").strip()
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def main():
    _load_saved_env()
    p = argparse.ArgumentParser()
    p.add_argument("--url", default=os.environ.get("H3_MODAL_URL"), help="Modal FastAPI base URL")
    p.add_argument("--token", default=os.environ.get("H3_API_TOKEN"), help="Bearer token")
    p.add_argument("--image", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--duration", type=int, default=10, choices=[5, 6, 8, 10, 11])
    p.add_argument("--steps", type=int, default=16, choices=[8, 12, 16, 20])
    p.add_argument("--fps", type=int, default=40, choices=[24, 30, 40, 48])
    p.add_argument("--motion", default="dynamic_anime", choices=["auto_adaptive", "dynamic_anime", "cinematic_power", "skill_motion"])
    p.add_argument("--fx-style", default="auto", choices=[
        "auto", "sunlit_garden", "cyber_neon", "inferno_embers", "ocean_breeze",
        "arcane_magic", "winter_snow", "golden_cozy", "moonlit_mist",
    ])
    p.add_argument("--fx-variant", type=int, default=0)
    p.add_argument("--resolution", default="hd_576p", choices=["standard_512", "hd_576p", "hd_720p"])
    p.add_argument("--upscale", default="anime_2x", choices=["none", "anime_2x"])
    p.add_argument("--seed", type=int, default=-1)
    p.add_argument("--loop", action="store_true", help="Enable first+last frame lock instead of crossfade loop")
    p.add_argument("--no-crossfade-loop", action="store_true", help="Disable seamless forward crossfade loop")
    p.add_argument("--blink", action="store_true", help="Allow character eye blink (off by default for sharpest 2D eyes)")
    p.add_argument("--extra", default="")
    p.add_argument("--extra-file", default=None)
    p.add_argument("--poll-interval", type=int, default=10)
    args = p.parse_args()

    if not args.url or not args.token:
        sys.exit("error: set H3_MODAL_URL and H3_API_TOKEN (or ~/.config/h3_modal/env)")
    extra = Path(args.extra_file).read_text().strip() if args.extra_file else args.extra
    base = args.url.rstrip("/")
    headers = {"Authorization": f"Bearer {args.token}", "Content-Type": "application/json"}

    payload = json.dumps({
        "image_b64": base64.b64encode(Path(args.image).read_bytes()).decode(),
        "duration_seconds": args.duration,
        "steps": args.steps,
        "output_fps": args.fps,
        "motion_preset": args.motion,
        "extra_instruction": extra,
        "resolution_tier": args.resolution,
        "ai_upscale": args.upscale,
        "seed": args.seed,
        "loop_mode": bool(args.loop),
        "crossfade_loop": not bool(args.no_crossfade_loop) and not bool(args.loop),
        "allow_blink": bool(args.blink),
        "fx_style": args.fx_style,
        "fx_variant": args.fx_variant,
    }).encode()

    t0 = time.time()
    req = urllib.request.Request(f"{base}/submit", data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=60) as resp:
        job = json.loads(resp.read().decode())
    job_id = job["job_id"]
    print(f"submitted job_id={job_id} ({args.motion}, fx={args.fx_style}#{args.fx_variant}, {args.resolution}, {args.steps} steps, {args.fps} fps, loop={args.loop})...", file=sys.stderr, flush=True)

    while True:
        time.sleep(args.poll_interval)
        poll_req = urllib.request.Request(f"{base}/result/{job_id}", headers={"Authorization": f"Bearer {args.token}"})
        with urllib.request.urlopen(poll_req, timeout=180) as resp:
            if resp.status == 202:
                print(f"  running ({round(time.time() - t0)}s)...", file=sys.stderr, flush=True)
                continue
            out = Path(args.output)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(resp.read())
            print(json.dumps({
                "output": str(out),
                "job_id": job_id,
                "meta": resp.headers.get("X-H3-Meta"),
                "bytes": out.stat().st_size,
                "elapsed_s": round(time.time() - t0, 1),
            }, indent=2))
            return


if __name__ == "__main__":
    main()

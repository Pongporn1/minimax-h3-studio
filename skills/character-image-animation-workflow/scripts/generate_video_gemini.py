#!/usr/bin/env python3
"""Generate an image-to-video clip with Gemini Omni Flash via the Gemini API.

Requires: pip install google-genai ; env GEMINI_API_KEY (or GOOGLE_API_KEY).
Limits (gemini-omni-1.2-flash): duration 3-15 s (whole seconds), aspect 9:16 or 16:9,
resolution 360p/720p/1080p/4k, output 24 fps with native audio (strip it in finalize).
"""
import argparse
import base64
import json
import mimetypes
import os
import sys
import time
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--image", required=True, help="exact-ratio reference image (prepared)")
    p.add_argument("--prompt", help="English prompt text")
    p.add_argument("--prompt-file", help="file containing the English prompt")
    p.add_argument("--output", required=True, help="raw MP4 path")
    p.add_argument("--model", default="gemini-omni-1.2-flash")
    p.add_argument("--duration", type=int, default=10, help="3-15 seconds")
    p.add_argument("--aspect-ratio", default="9:16", choices=["9:16", "16:9"])
    p.add_argument("--resolution", default="720p", choices=["360p", "720p", "1080p", "4k"])
    p.add_argument("--delivery", default="uri", choices=["uri", "inline"], help="uri avoids 4MB payload limit")
    p.add_argument("--timeout", type=float, default=300)
    args = p.parse_args()

    prompt = args.prompt or (Path(args.prompt_file).read_text().strip() if args.prompt_file else None)
    if not prompt:
        sys.exit("error: provide --prompt or --prompt-file")
    if not 3 <= args.duration <= 15:
        sys.exit("error: --duration must be 3-15 for gemini-omni-1.2-flash")
    if not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")):
        sys.exit("error: set GEMINI_API_KEY (do not paste keys into chat)")

    from google import genai
    from google.genai import types

    mime = mimetypes.guess_type(args.image)[0] or "image/png"
    if mime not in ("image/png", "image/jpeg", "image/webp"):
        sys.exit(f"error: unsupported image type {mime}")
    img_b64 = base64.b64encode(Path(args.image).read_bytes()).decode()

    client = genai.Client(
        http_options=types.HttpOptions(
            api_version="v1beta",
            retry_options=types.HttpRetryOptions(attempts=1),
        )
    )
    response_format = {
        "type": "video",
        "aspect_ratio": args.aspect_ratio,
        "duration": f"{args.duration}s",
        "resolution": args.resolution,
    }
    if args.delivery == "uri":
        response_format["delivery"] = "uri"

    t0 = time.time()
    print(f"submitting {args.model} ({args.duration}s, {args.aspect_ratio}, {args.resolution}, delivery={args.delivery})...", file=sys.stderr, flush=True)
    try:
        interaction = client.interactions.create(
            model=args.model,
            api_version="v1beta",
            input=[
                {"type": "image", "data": img_b64, "mime_type": mime},
                {"type": "text", "text": prompt},
            ],
            response_format=response_format,
            timeout=args.timeout,
        )
    except Exception as e:
        sys.exit(f"generation failed ({round(time.time() - t0, 1)}s): {type(e).__name__}: {e}")

    status = getattr(interaction, "status", None)
    video = getattr(interaction, "output_video", None)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)

    uri = getattr(video, "uri", None) if video else None
    data = getattr(video, "data", None) if video else None

    if uri:
        file_id = uri.split("/")[-1]
        print(f"polling file files/{file_id}...", file=sys.stderr, flush=True)
        while True:
            f_info = client.files.get(name=f"files/{file_id}")
            state = getattr(getattr(f_info, "state", None), "name", str(getattr(f_info, "state", "")))
            if state == "ACTIVE":
                break
            if state == "FAILED":
                sys.exit(f"video file processing failed (files/{file_id})")
            time.sleep(5)
        raw_bytes = client.files.download(file=uri)
        if isinstance(raw_bytes, (bytes, bytearray)):
            out.write_bytes(raw_bytes)
        else:
            sys.exit(f"unexpected download return type: {type(raw_bytes).__name__}")
    elif data:
        out.write_bytes(base64.b64decode(data))
    else:
        sys.exit(f"no video returned (status={status}, id={getattr(interaction, 'id', None)})")

    print(json.dumps({
        "output": str(out),
        "model": args.model,
        "interaction_id": getattr(interaction, "id", None),
        "status": status,
        "requested": {"duration_s": args.duration, "aspect_ratio": args.aspect_ratio, "resolution": args.resolution},
        "bytes": out.stat().st_size,
        "elapsed_s": round(time.time() - t0, 1),
    }, indent=2))


if __name__ == "__main__":
    main()

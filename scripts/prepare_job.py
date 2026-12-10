#!/usr/bin/env python3
"""Prepare source image and validated render parameters for animate.yml."""
from __future__ import annotations

import argparse
import base64
import binascii
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

MOTIONS = {"auto_adaptive", "dynamic_anime", "cinematic_power", "skill_motion"}
FX_STYLES = {
    "auto",
    "sunlit_garden",
    "cyber_neon",
    "inferno_embers",
    "ocean_breeze",
    "arcane_magic",
    "winter_snow",
    "golden_cozy",
    "moonlit_mist",
}
DURATIONS = {"5", "6", "8", "10", "11"}
FPS_VALUES = {"24", "30", "40", "48"}
RESOLUTIONS = {"standard_512", "hd_576p", "hd_720p"}
STEPS_VALUES = {"8", "12", "16", "20"}
UPSCALES = {"none", "anime_2x"}

HEX40_RE = re.compile(r"^[0-9a-fA-F]{40}$")
DATA_URL_RE = re.compile(r"^data:image/[a-zA-Z0-9.+-]+;base64,", re.IGNORECASE)


def _die(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(1)


def _parse_bool(val: object, default: bool, field: str) -> bool:
    if val is None or val == "":
        return default
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        low = val.strip().lower()
        if low in {"true", "1", "yes"}:
            return True
        if low in {"false", "0", "no"}:
            return False
    _die(f"invalid boolean for {field}: {val!r}")


def _validate_choice(val: object, default: str, allowed: set[str], field: str) -> str:
    s = default if val is None or str(val).strip() == "" else str(val).strip()
    if s not in allowed:
        _die(f"invalid {field}={s!r}; allowed={sorted(allowed)}")
    return s


def _validate_image_magic(raw: bytes) -> str:
    if len(raw) < 12:
        _die("decoded image is too small or empty")
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    if raw.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if raw.startswith(b"BM"):
        return "bmp"
    _die("decoded payload is not a valid PNG, JPEG, WebP, GIF, or BMP image")
    return ""


def _decode_image_b64(payload: str, out_path: Path) -> str:
    cleaned = DATA_URL_RE.sub("", payload.strip())
    cleaned = re.sub(r"\s+", "", cleaned)
    if not cleaned:
        _die("image_b64 is empty")
    try:
        raw = base64.b64decode(cleaned, validate=True)
    except (binascii.Error, ValueError) as exc:
        _die(f"invalid image_b64: {exc}")
    fmt = _validate_image_magic(raw)
    out_path.write_bytes(raw)
    return fmt


def _fetch_image_ref(ref: str, repo_root: Path, out_path: Path) -> None:
    ref = ref.strip()
    if not ref:
        _die("missing image path or URL")
    if ref.startswith(("http://", "https://")):
        req = urllib.request.Request(ref, headers={"User-Agent": "minimax-h3-studio/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
        _validate_image_magic(data)
        out_path.write_bytes(data)
        return
    resolved = (repo_root / ref).resolve()
    root_resolved = repo_root.resolve()
    if resolved != root_resolved and root_resolved not in resolved.parents:
        _die(f"image path escapes repository root: {ref}")
    if not resolved.is_file():
        _die(f"image file not found: {ref}")
    data = resolved.read_bytes()
    _validate_image_magic(data)
    shutil.copyfile(resolved, out_path)


def _find_pushed_job(repo_root: Path) -> Path:
    before = os.environ.get("GITHUB_EVENT_BEFORE", "").strip()
    sha = os.environ.get("GITHUB_SHA", "HEAD").strip() or "HEAD"
    files: list[str] = []

    if HEX40_RE.match(before) and set(before) != {"0"}:
        proc = subprocess.run(
            ["git", "diff", "--name-only", "--diff-filter=AM", f"{before}..{sha}"],
            cwd=repo_root,
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0:
            files = [line.strip() for line in proc.stdout.splitlines() if line.strip()]

    if not files:
        proc = subprocess.run(
            ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", "--diff-filter=AM", sha],
            cwd=repo_root,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            _die(f"git diff-tree failed: {proc.stderr.strip()}")
        files = [line.strip() for line in proc.stdout.splitlines() if line.strip()]

    matches = sorted(
        f for f in files
        if f.startswith("inputs/jobs/") and f.endswith(".json") and (repo_root / f).is_file()
    )
    if not matches:
        _die("no added or modified inputs/jobs/*.json file found in this push")
    return repo_root / matches[-1]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--repo-root", default=".")
    p.add_argument("--job-file", default=None, help="Explicit job JSON path for local testing")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    repo_root = Path(args.repo_root).resolve()
    work_dir = repo_root / "work"
    work_dir.mkdir(parents=True, exist_ok=True)
    out_img = work_dir / "source.img"
    extra_file = work_dir / "extra.txt"

    event_name = os.environ.get("GITHUB_EVENT_NAME", "workflow_dispatch").strip() or "workflow_dispatch"
    if args.job_file or event_name == "push":
        job_path = Path(args.job_file).resolve() if args.job_file else _find_pushed_job(repo_root)
        try:
            job_rel = job_path.relative_to(repo_root).as_posix()
        except ValueError:
            job_rel = job_path.name
        try:
            data = json.loads(job_path.read_text(encoding="utf-8"))
        except Exception as exc:
            _die(f"failed to parse {job_rel}: {exc}")
        if not isinstance(data, dict):
            _die(f"{job_rel} must contain a JSON object")

        if str(data.get("image_b64") or "").strip():
            fmt = _decode_image_b64(str(data["image_b64"]), out_img)
            image_label = f"{job_rel} (base64:{fmt})"
        elif str(data.get("image") or "").strip():
            ref = str(data["image"]).strip()
            _fetch_image_ref(ref, repo_root, out_img)
            image_label = ref
        else:
            _die(f"{job_rel} must specify non-empty image_b64 or image")

        extra = str(data.get("extra") or "")
        motion = _validate_choice(data.get("motion"), "auto_adaptive", MOTIONS, "motion")
        fx_style = _validate_choice(data.get("fx_style"), "auto", FX_STYLES, "fx_style")
        try:
            fx_variant = str(int(0 if data.get("fx_variant") is None or str(data.get("fx_variant")).strip() == "" else data["fx_variant"]))
        except (TypeError, ValueError):
            _die(f"invalid fx_variant: {data.get('fx_variant')!r}")
        duration = _validate_choice(data.get("duration"), "8", DURATIONS, "duration")
        fps = _validate_choice(data.get("fps"), "40", FPS_VALUES, "fps")
        resolution = _validate_choice(data.get("resolution"), "hd_576p", RESOLUTIONS, "resolution")
        steps = _validate_choice(data.get("steps"), "16", STEPS_VALUES, "steps")
        upscale = _validate_choice(data.get("upscale"), "anime_2x", UPSCALES, "upscale")
        try:
            seed = str(int(-1 if data.get("seed") is None or str(data.get("seed")).strip() == "" else data["seed"]))
        except (TypeError, ValueError):
            _die(f"invalid seed: {data.get('seed')!r}")
        loop = _parse_bool(data.get("loop"), True, "loop")
        blink = _parse_bool(data.get("blink"), False, "blink")
    else:
        job_rel = "workflow_dispatch"
        ref = os.environ.get("INPUT_IMAGE", "").strip()
        _fetch_image_ref(ref, repo_root, out_img)
        image_label = ref
        extra = os.environ.get("INPUT_EXTRA", "")
        motion = _validate_choice(os.environ.get("INPUT_MOTION"), "auto_adaptive", MOTIONS, "motion")
        fx_style = _validate_choice(os.environ.get("INPUT_FX_STYLE"), "auto", FX_STYLES, "fx_style")
        fx_variant = "0"
        duration = _validate_choice(os.environ.get("INPUT_DURATION"), "8", DURATIONS, "duration")
        fps = _validate_choice(os.environ.get("INPUT_FPS"), "40", FPS_VALUES, "fps")
        resolution = _validate_choice(os.environ.get("INPUT_RESOLUTION"), "hd_576p", RESOLUTIONS, "resolution")
        steps = _validate_choice(os.environ.get("INPUT_STEPS"), "16", STEPS_VALUES, "steps")
        upscale = _validate_choice(os.environ.get("INPUT_UPSCALE"), "anime_2x", UPSCALES, "upscale")
        seed = "-1"
        loop = _parse_bool(os.environ.get("INPUT_LOOP"), True, "loop")
        blink = _parse_bool(os.environ.get("INPUT_BLINK"), False, "blink")

    extra_file.write_text(extra.strip(), encoding="utf-8")

    outputs = {
        "job_file": re.sub(r"[\r\n]+", " ", job_rel),
        "image_label": re.sub(r"[\r\n]+", " ", image_label),
        "motion": motion,
        "fx_style": fx_style,
        "fx_variant": fx_variant,
        "duration": duration,
        "fps": fps,
        "resolution": resolution,
        "steps": steps,
        "upscale": upscale,
        "seed": seed,
        "loop": "true" if loop else "false",
        "blink": "true" if blink else "false",
    }

    gh_out = os.environ.get("GITHUB_OUTPUT", "").strip()
    if gh_out and not args.dry_run:
        with open(gh_out, "a", encoding="utf-8") as fh:
            for k, v in outputs.items():
                fh.write(f"{k}={v}\n")

    print(json.dumps(outputs, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

---
name: image-to-animation
description: Animate a user-provided still image into a short character or illustration video while preserving the exact artwork, pose, identity, and framing. Use for image-to-video animation, stronger character motion, extending an existing animated clip, or making a seamless loop via Modal H200 MiniMax H3 Studio (or Colab fallback).
---

# Image-to-Animation

Create a short animated video from a supplied still image. Prioritize fidelity to the source, vivid yet controlled 2D motion, sealed silent lips, and a verified deliverable.

## Workflow

1. **Read requirements and source constraints.** Identify the source image, intended motion, duration (default 10s), loop intent (default free motion for vivid hair/background animation; pass `--loop` only when seamless looping is requested), and silence requirement.
2. **Use the deployed Modal H200 Studio backend (`scripts/call_modal_h3.py`).**
   - Credentials (`H3_MODAL_URL`, `H3_API_TOKEN`) load automatically from `~/.config/h3_modal/env`.
   - Backend runs MiniMax-H3 on **H200/H100/A100-80GB** + **Anti-Ghost RIFE v4.25 (40 FPS with occlusion guard)** + **single-pass cosine Crossfade Loop** + **Real-ESRGAN Anime 2×** (`CRF 14` AAA quality).
   - Presets: `auto_adaptive` (default for Web/GitHub jobs — auto-detects scene theme & adds adaptive FX while locking camera framing), `dynamic_anime` (vivid wind, blowing hair, lively background), `cinematic_power` (energy/aura), `skill_motion` (calm/subtle).
- Adaptive FX themes (`--fx-style` + `--fx-variant 0..2`): `auto`, `sunlit_garden`, `cyber_neon`, `inferno_embers`, `ocean_breeze`, `arcane_magic`, `winter_snow`, `golden_cozy`, `moonlit_mist`.
   - Fallback: Colab Cell 5 via `scripts/generate_video_minimax_h3.py` if Modal is unavailable.
3. **Inspect the image once** to craft tailored English scene-specific direction (`--extra-file`): describe what should blow in the wind (hair, fabric, drawstrings), background elements (trees, dappled light, waves, particles), and breathing. Keep `--blink` off by default so 2D anime eyes stay razor-sharp and ghost-free.
4. **Prompt rules for MiniMax-H3 (CRITICAL):**
   - MiniMax-H3 is a joint video+audio model with **no `negative_prompt`**.
   - **Never** write negative speech words like `"no talking"`, `"no lip-sync"`, or `"avoid mouth movement"` — they can trigger the speech/mouth branch.
   - Instead, steer positively: `"The character stays completely mute with firmly sealed lips and a motionless jaw. Soundtrack: pure ambient wind and environmental atmosphere only, completely wordless."` (already built into all presets).
5. **Generate once (AAA Profile):**
   `python3 scripts/call_modal_h3.py --image <source_image> --output <raw.mp4> --motion auto_adaptive --fx-style auto --fx-variant 0 --resolution hd_576p --steps 16 --fps 40 --upscale anime_2x --extra-file <extra.txt>`
   (Seamless forward Crossfade Loop is enabled by default; pass `--no-crossfade-loop` to disable, `--blink` only if blinking is requested, or `--resolution hd_720p` for 2.5K.)
6. **Verify before delivery:** Run `scripts/finalize_video.py <raw.mp4> <final.mp4> --silent --frames-dir <frames_dir>` to confirm playability, dimensions, duration, FPS, silent output, and visually inspect `start.png`, `middle.png`, and `end.png`.
7. **Deliver:**
   - Save master MP4s under `~/H3_Videos/masters/` and `< 2 MB` previews under `~/H3_Videos/previews/`.
   - Upload the full master MP4 (`CRF 15`) into the `H3_Studio_Videos` folder on **Google Drive** via `gdrive mutate upload <file> --parent "$H3_DRIVE_FOLDER_ID" --mime-type "video/mp4"` (loaded from `~/.config/h3_modal/env`) and create a `UserFacing: true` `.url.json` bookmark card.
   - Link the `< 2 MB` H.264 preview MP4 directly in chat so the user can play it inside the chat app without hitting the 2 MB proxy limit.
   - When the user requests a seamless forward loop, run `scripts/make_crossfade_loop.py <input.mp4> <output_LOOP.mp4> --fade 1.25 --crf 15`.

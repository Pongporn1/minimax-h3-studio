# Instructions for Gemini

To animate an image for the user:
1. If the image is local, upload it to `inputs/<name>.png` on `main` (GitHub MCP file create).
2. Dispatch workflow `animate.yml` on `main` with inputs: `image` (URL or `inputs/...`), optional `extra` (positive English scene direction: wind in hair, background motion; never negative speech words), `motion`, `fps` (default 40), `loop` (default true).
3. Poll the run until complete (~5–15 min), then give the user the release `render-<run_id>` link (master MP4 + `_preview.mp4`).
Defaults are AAA: 40 FPS Anti-Ghost, seamless loop, 16 steps, 2K, silent, eyes steady (blink=false).

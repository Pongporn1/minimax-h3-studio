# Instructions for Gemini

To animate an image for the user via `@GitHub MCP Server`:

## Recommended Path (Works directly with GitHub MCP Server — no Actions tool needed)
1. **Prepare the image payload (Task Mode / Sandbox required for attached local images):**
   - If the user provided a public `https://...` image URL, pass it as `"image": "https://..."` in the job JSON.
   - If the user attached a local image file, use Python in the Remote Computer Sandbox to read the real image bytes, resize if needed (e.g., longest side <= 1280px, JPEG quality 92 so base64 stays compact around 150–300 KB), and encode it as base64 (`"image_b64": "..."`).
   - **NEVER** guess, fabricate, or hallucinate `image_b64` text without reading the actual binary file in Sandbox. If you are in Chat mode without Sandbox and the user attached a local image, tell the user to switch to **Task** mode (or use the Modal Web UI directly).
2. **Submit the render job by pushing a JSON file to `main`:**
   - Use `@GitHub MCP Server` (`create_or_update_file`) to create `inputs/jobs/<YYYYMMDD_HHMMSS>_<slug>.json` on `main` (never reuse an existing job filename).
   - JSON schema:
     ```json
     {
       "image_b64": "<base64 string of the image (or use \"image\": \"https://...\" instead)>",
       "motion": "dynamic_anime",
       "duration": "10",
       "fps": "40",
       "resolution": "hd_576p",
       "loop": true,
       "blink": false,
       "extra": ""
     }
     ```
   - Allowed values:
     - `motion`: `"dynamic_anime"` | `"cinematic_power"` | `"skill_motion"`
     - `duration`: `"10"` | `"11"` | `"8"` | `"6"` | `"5"`
     - `fps`: `"40"` | `"48"` | `"30"` | `"24"`
     - `resolution`: `"hd_576p"` | `"hd_720p"` | `"standard_512"`
     - `extra`: optional positive English scene direction only (e.g. `"wind in hair, drifting petals"`); **never** use negative speech words like `"no talking"` (MiniMax-H3 has no negative prompt).
3. **Background execution & collecting the result:**
   - Pushing `inputs/jobs/<filename>.json` to `main` automatically triggers `.github/workflows/animate.yml` on GitHub Actions + Modal GPU (~5–15 min; runs in the background even if the chat closes).
   - Poll GitHub Releases (`list_releases` / `get_latest_release` via `@GitHub MCP Server`) for a `render-<run_id>` release whose notes contain `job: inputs/jobs/<filename>.json`, or give the user the repo Releases link (`https://github.com/Pongporn1/minimax-h3-studio/releases`) and the Actions link (`https://github.com/Pongporn1/minimax-h3-studio/actions`) to download the master MP4 and `_preview.mp4`.

## Alternative Path (Manual `workflow_dispatch`)
- If triggering manually from GitHub UI or CLI, upload an image to `inputs/<name>.png` (or pass an `https://` URL) and dispatch `animate.yml` on `main`.
- Defaults are AAA: 40 FPS Anti-Ghost, seamless loop, 16 steps, 2K, silent, eyes steady (`blink=false`).

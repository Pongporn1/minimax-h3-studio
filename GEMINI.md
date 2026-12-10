# Instructions for Gemini (`Pongporn1/minimax-h3-studio`)

When animating an image for the user via `@GitHub MCP Server`, **read and follow [`skills/image-to-animation/SKILL.md`](./skills/image-to-animation/SKILL.md)** end-to-end. Never skip scene inspection or leave `"extra"` empty.

## Mandatory Workflow

### 1. Read the Skill & Inspect the Image First
- Read `skills/image-to-animation/SKILL.md` via `@GitHub MCP Server` before creating any render job.
- Visually inspect the user's attached or linked image and craft a tailored, **positive-only** English `"extra"` direction (NEVER leave `"extra": ""` blank):
  - Name specific visible elements that should move gently (e.g., hair strands, ribbons/ties, loose clothing folds, sunlit foliage, drifting dust/light motes, quiet chest breathing).
  - Include positive camera & continuity steering so framing stays locked and unobstructed through the final frame — for example:
    `"Keep the camera completely steady with exact original framing and clean unobstructed artwork from the first frame to the final frame in one continuous uninterrupted living scene."`
- **CRITICAL MiniMax-H3 Prompt Rule:** MiniMax-H3 is a joint video+audio model with **no `negative_prompt`**. **NEVER** use negative phrasing (such as `"no talking"`, `"no lip-sync"`, `"no text"`, `"no end-card"`, `"no zoom"`, or `"avoid ..."`) inside `"extra"` — negative words can trigger speech or title-card artifacts. Always steer positively (e.g., `"lips stay firmly sealed"`, `"clean unobstructed artwork"`, `"steady locked camera"`).

### 2. Choose Preset & Loop-Safe Settings
- `"motion"`:
  - Default to **`"skill_motion"`** for close-up / portrait character illustrations (locks camera framing steady and prevents zoom drift).
  - Use `"dynamic_anime"` for wider scenic shots where stronger wind and gentle camera breathing are desired.
  - Use `"cinematic_power"` for energy, aura, or glowing particle scenes.
- `"duration"`: Default to **`"8"`** (or `"6"`) for clean seamless loops with lower risk of tail drift or hallucinated title/end-slates (use `"10"` only when requested).
- `"fps"`: `"40"` (default; Anti-Ghost RIFE v4.25).
- `"resolution"`: `"hd_576p"` (default; Real-ESRGAN Anime 2x upscales to 2K).
- `"loop"`: `true` (default; seamless forward cosine crossfade loop).
- `"blink"`: `false` (default; keeps 2D anime eyes sharp and ghost-free unless blinking is requested).

### 3. Prepare Image Reference (`"image"` vs `"image_b64"`)
- **Recommended (`"image"` URL):** Upload or use a direct download `https://...` URL (e.g. `https://drive.google.com/uc?export=download&id=<FILE_ID>` on Google Drive, or an existing `inputs/...` repo path).
- **Avoid giant `image_b64` in MCP tool arguments:** Do NOT output hundreds of KB of Base64 text through `@GitHub MCP Server` parameters (risks truncation/corruption), and NEVER guess or fabricate Base64 without reading real binary bytes in Sandbox.

### 4. Submit Job via `@GitHub MCP Server` (`create_or_update_file`)
- Create a unique JSON file at `inputs/jobs/<YYYYMMDD_HHMMSS>_<slug>.json` on `main`:
  ```json
  {
    "image": "https://drive.google.com/uc?export=download&id=<FILE_ID>",
    "motion": "skill_motion",
    "duration": "8",
    "fps": "40",
    "resolution": "hd_576p",
    "loop": true,
    "blink": false,
    "extra": "<positive English scene direction tailored to the image>"
  }
  ```
- Pushing `inputs/jobs/*.json` to `main` automatically triggers `.github/workflows/animate.yml` -> Modal GPU render (~5–15 min; runs in the background even if the chat closes) -> GitHub Release `render-<run_id>`.

### 5. Post-Render QA Before Delivery
- Check GitHub Releases (`list_releases` / `get_latest_release` via `@GitHub MCP Server`) for the release whose notes match `job: inputs/jobs/<filename>.json`.
- Inspect the published QA frames (`start.png`, `middle.png`, `end.png`) to verify steady framing, identity fidelity, sealed lips, sharp eyes, and a clean loop seam free of overlaid text/silhouettes before sending the final master MP4 and `_preview.mp4` download links.
- If a temporary public Google Drive link was created for the source image, remind the user to disable link sharing once the render completes.

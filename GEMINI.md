# Instructions for Gemini (`Pongporn1/minimax-h3-studio`)

When the user attaches an image or sends a short request (e.g. `"ทำวิดีโอ"`, `"ทำให้หน่อย"`, `"ขอแนวไฟ"`, `"แนวไซเบอร์"`, `"สุ่มเอฟเฟกต์ใหม่"`), **do NOT ask for technical flags or confirmation**. Automatically run the full `image-to-animation` pipeline via `@GitHub MCP Server` + Google Drive.

## 1-Sentence Auto-Run Workflow

### 1. Read Skill & Inspect the Image First
- Read `skills/image-to-animation/SKILL.md` via `@GitHub MCP Server`.
- Visually inspect the user's attached or linked image and choose:
  - **`motion`**: default **`"auto_adaptive"`** (locks camera steady for close-ups and applies adaptive visual FX on Modal GPU; use `"skill_motion"` for ultra-calm motion or `"cinematic_power"` for high-energy power aura).
  - **`fx_style`**: pick `"auto"` by default, or match user hints / scene mood from the 8 themes:
    `sunlit_garden` | `cyber_neon` | `inferno_embers` | `ocean_breeze` | `arcane_magic` | `winter_snow` | `golden_cozy` | `moonlit_mist`
  - **`fx_variant`**: `0` by default (`1` or `2` when the user asks for a new/different effect or re-render!).
  - **`extra` (MANDATORY — never leave empty):** Write 1–2 crisp, **positive-only** English sentences tailored to the image (specific hair/ribbon/fabric/background motion + positive locked framing continuity: `"Keep the camera completely steady with exact original framing and clean unobstructed artwork from the first frame to the final frame in one continuous uninterrupted living scene."`).
- **CRITICAL MiniMax-H3 Prompt Rule:** MiniMax-H3 has **no `negative_prompt`**. **NEVER** write negative words starting with `"no ..."` or `"avoid ..."` inside `"extra"`. Always steer positively (`"lips stay firmly sealed"`, `"clean unobstructed artwork"`, `"steady locked camera"`).

### 2. Defaults (Zero Questions Asked)
Unless the user specifies otherwise, always use:
- `"duration": "8"` (clean seamless loop with minimal tail drift)
- `"fps": "40"` (Anti-Ghost RIFE v4.25)
- `"resolution": "hd_576p"` (2x upscaled to 2K)
- `"loop": true`, `"blink": false`

### 3. Upload Image Link & Submit Job Immediately
- **Image source:** If the user provided a public `https://...` image URL, use it directly. If the user attached an image in chat, upload it to Google Drive with link sharing enabled and use the direct download URL `https://drive.google.com/uc?export=download&id=<FILE_ID>` in `"image"` (never pass huge `image_b64` strings through MCP tool parameters).
- **Push job JSON via `@GitHub MCP Server` (`create_or_update_file`)** to a unique path `inputs/jobs/<YYYYMMDD_HHMMSS>_<slug>.json` on `main`:
  ```json
  {
    "image": "https://drive.google.com/uc?export=download&id=<FILE_ID>",
    "motion": "auto_adaptive",
    "fx_style": "auto",
    "fx_variant": 0,
    "duration": "8",
    "fps": "40",
    "resolution": "hd_576p",
    "loop": true,
    "blink": false,
    "extra": "<tailored positive English scene direction>"
  }
  ```
- Pushing `inputs/jobs/*.json` triggers `.github/workflows/animate.yml` -> Modal GPU render (~5–15 min in the background even if the chat closes) -> GitHub Release `render-<run_id>`.

### 4. Immediate Reply & Post-Render QA
- Right after pushing the job file, reply briefly in Thai confirming: job file path, chosen `fx_style` / `fx_variant`, and clickable links to Actions (`https://github.com/Pongporn1/minimax-h3-studio/actions`) and Releases (`https://github.com/Pongporn1/minimax-h3-studio/releases`).
- When checking or delivering the finished Release (`list_releases` / `get_latest_release` matching `job: inputs/jobs/<filename>.json`), inspect `frames/start.png`, `frames/middle.png`, and `frames/end.png` to confirm steady framing, sealed lips, sharp eyes, and a clean loop seam before sending the MP4 links (and remind the user to turn off temporary Drive link sharing if used).

# MiniMax H3 Studio

แปลงภาพตัวละครอนิเมะ 2D เป็นวิดีโอ **AAA 40 FPS · Zero-Ghost · Seamless Loop · 2K · ไม่มีเสียง** บน Modal Serverless GPU (H200 / H100 / A100-80GB)

Pipeline: MiniMax-H3 (`fl2va`) → Anti-Ghost RIFE v4.25 (40 FPS) → Cosine Crossfade Loop → Real-ESRGAN Anime 2× → H.264 CRF 14

## โครงสร้าง
| Path | หน้าที่ |
|---|---|
| `modal_app/modal_h3.py` | Modal app (GPU worker + Web UI + REST API `/submit`, `/result/{id}`) |
| `scripts/call_modal_h3.py` | Client ส่งภาพ → รับ MP4 |
| `scripts/finalize_video.py` | ตรวจ ffprobe, ตัดเสียง, ดึงเฟรมตรวจ |
| `scripts/make_crossfade_loop.py` | ทำ loop แบบ local ด้วย ffmpeg |
| `skills/` | Agent skills (`image-to-animation`, `character-image-animation-workflow`) |
| `.github/workflows/animate.yml` | Workflow ให้ Gemini / ใครก็ได้สั่งเรนเดอร์ผ่าน GitHub |

## Deploy
```bash
pip install modal && modal setup
modal secret create h3-studio-secret H3_API_TOKEN="<strong-token>"
modal deploy modal_app/modal_h3.py
```
ตั้ง Repo secrets: `H3_MODAL_URL` (URL ของ api) และ `H3_API_TOKEN`

## ใช้กับ Gemini ผ่าน GitHub MCP
1. ติดตั้ง [GitHub MCP Server](https://github.com/github/github-mcp-server) ใน Gemini CLI (`~/.gemini/settings.json`):
```json
{
  "mcpServers": {
    "github": {
      "httpUrl": "https://api.githubcopilot.com/mcp/",
      "headers": { "Authorization": "Bearer <GITHUB_PAT>" }
    }
  }
}
```
   PAT ต้องมีสิทธิ์ `Actions: write`, `Contents: write` ของ repo นี้

2. สั่ง Gemini ได้เลย เช่น
> ใช้ GitHub MCP รัน workflow `animate.yml` ใน repo `Pongporn1/minimax-h3-studio` ด้วย image=`https://.../char.png` แล้วรอจนเสร็จ ส่งลิงก์ release ให้ผม

   หรืออัปโหลดภาพเข้า `inputs/` ก่อน (MCP `create_or_update_file`) แล้วส่ง `image=inputs/char.png`

3. ผลลัพธ์: Release `render-<run_id>` มี master MP4, preview <2MB และเฟรม start/middle/end

## Prompt rule
MiniMax-H3 ไม่มี negative prompt — ห้ามเขียน "no talking"; ใช้คำบวก เช่น *"lips stay firmly sealed"* และระบุ `Soundtrack:` แบบไร้เสียงพูด

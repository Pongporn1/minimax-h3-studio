# MiniMax H3 Studio

แปลงภาพตัวละครอนิเมะ 2D เป็นวิดีโอ **AAA 40 FPS · Zero-Ghost · Seamless Loop · 2K · ไม่มีเสียง** บน Modal Serverless GPU (H200 / H100 / A100-80GB)

Pipeline: MiniMax-H3 (`fl2va`) → Anti-Ghost RIFE v4.25 (40 FPS) → Cosine Crossfade Loop → Real-ESRGAN Anime 2× → H.264 CRF 14

## โครงสร้าง
| Path | หน้าที่ |
|---|---|
| `modal_app/modal_h3.py` | Modal app (GPU worker + Web UI + REST API `/submit`, `/result/{id}`) |
| `scripts/prepare_job.py` | แปลงไฟล์งาน `inputs/jobs/*.json` (หรือ `workflow_dispatch`) และตรวจ magic bytes ของภาพ |
| `scripts/call_modal_h3.py` | Client ส่งภาพ → รับ MP4 |
| `scripts/finalize_video.py` | ตรวจ ffprobe, ตัดเสียง, ดึงเฟรมตรวจ |
| `scripts/make_crossfade_loop.py` | ทำ loop แบบ local ด้วย ffmpeg |
| `skills/` | Agent skills (`image-to-animation`, `character-image-animation-workflow`) |
| `.github/workflows/animate.yml` | Workflow สั่งเรนเดอร์ผ่าน GitHub (trigger อัตโนมัติเมื่อ push `inputs/jobs/*.json` หรือกด `workflow_dispatch`) |

## Deploy
```bash
pip install modal && modal setup
modal secret create h3-studio-secret H3_API_TOKEN="<strong-token>"
modal deploy modal_app/modal_h3.py
```
ตั้ง Repo secrets: `H3_MODAL_URL` (URL ของ api) และ `H3_API_TOKEN`

## ใช้กับ Gemini ผ่าน GitHub MCP
1. เชื่อมต่อ [GitHub MCP Server](https://github.com/github/github-mcp-server) (`https://api.githubcopilot.com/mcp/`) ใน Gemini Web หรือ Gemini CLI
2. ใน **Gemini Task Mode** แนบรูปแล้วสั่งให้ทำตาม `GEMINI.md`:
   - Gemini จะแปลงภาพเป็น Base64 ใน Sandbox แล้ว push ไฟล์ JSON ไปที่ `inputs/jobs/<timestamp>.json` บน `main` ผ่าน GitHub MCP
   - การ push เข้า `inputs/jobs/*.json` จะทริกเกอร์ `animate.yml` ให้ส่งงานไปเรนเดอร์บน Modal GPU เบื้องหลังอัตโนมัติ (ไม่ต้องใช้ tool ฝั่ง GitHub Actions ใน MCP)
   - หรือกด `workflow_dispatch` เองด้วย `image=inputs/char.png` / URL `https://...`
3. ผลลัพธ์: Release `render-<run_id>` มี master MP4, preview <2MB และเฟรม start/middle/end (และใน Release notes ระบุชื่อไฟล์ `job: inputs/jobs/...json` ไว้ให้ค้นหาง่าย)

## Prompt rule
MiniMax-H3 ไม่มี negative prompt — ห้ามเขียน "no talking"; ใช้คำบวก เช่น *"lips stay firmly sealed"* และระบุ `Soundtrack:` แบบไร้เสียงพูด

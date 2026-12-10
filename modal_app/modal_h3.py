"""Modal Serverless GPU app: MiniMax-H3 + RIFE v4.25 (GPU) + Real-ESRGAN Anime 2x.

Deploy:
    pip install modal
    modal setup
    modal secret create h3-studio-secret H3_API_TOKEN="pick-a-strong-secret-token"
    modal deploy modal_h3.py
"""
import base64
import gc
import math
import os
import random
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import modal

APP_NAME = "minimax-h3-studio"
MODEL_REVISION = "42ed227ee7df40d41602854ae760620d6eb651fe"

vol = modal.Volume.from_name("minimax-h3-cache", create_if_missing=True)

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg", "git")
    .pip_install(
        "torch",
        "torchvision",
        "git+https://github.com/huggingface/diffusers.git@1d5d056ecff3a8c1d887a7dd1aa66ca4a0323458",
        "transformers",
        "accelerate",
        "sentencepiece",
        "av",
        "imageio-ffmpeg",
        "huggingface_hub",
        "pillow",
        "numpy",
        "fastapi[standard]",
    )
    .env({
        "HF_HOME": "/cache/huggingface",
        "HF_HUB_ENABLE_HF_TRANSFER": "0",
        "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
    })
)

app = modal.App(APP_NAME)

APP_PROMPTS = {
    "auto_adaptive": (
        "High-budget 2D anime sakuga animation bringing this exact illustration vividly to life while faithfully preserving the character's exact face, identity, eyes, irises, gaze, eyelashes, hairstyle, clothing, proportions, hand and finger count, 2D cel-shaded line art, palette, and full framing. "
        "The character stays completely mute and composed: the lips remain firmly sealed and the jaw stays completely still in the exact original closed-mouth expression from the first frame to the final frame. "
        "Keep the camera steady with locked framing and clean unobstructed artwork throughout one continuous uninterrupted living shot. "
        "Animate smooth natural chest breathing, lively hair strands and bangs swaying in waves, and realistic secondary motion across loose fabric, ribbons, and clothing folds while keeping eyes, pupils, and hands crisp and steady. "
        "Soundtrack: pure ambient environmental atmosphere and soft wind only, completely wordless with total vocal silence."
    ),
    "dynamic_anime": (
        "High-budget 2D anime sakuga animation bringing this exact illustration vividly to life while faithfully preserving the character's exact face, identity, eyes, irises, gaze, eyelashes, hairstyle, clothing, proportions, 2D cel-shaded line art, and color palette. "
        "The character stays completely mute and stoic: the lips remain firmly sealed and the jaw stays completely still in the exact original closed-mouth expression from the first frame to the final frame. "
        "Strong, continuous natural wind blows dynamically across the scene: the character's hair strands and bangs billow and flutter visibly in waves, and loose clothing folds ripple actively with realistic secondary motion. "
        "The character breathes steadily through the nose with clear chest, shoulder, and relaxed upper-body movement while keeping the eyes, pupils, and facial features crisp and steady. "
        "The entire background and environment are richly alive: foliage, trees, shadows, water, clouds, and atmospheric dust motes sway and drift continuously, with dappled sunlight, light rays, and rim highlights shifting gracefully across the character's hair, face, and body. "
        "Subtle cinematic breathing camera motion adds depth while keeping full framing and clean 2D anime linework. "
        "Soundtrack: pure ambient wind and natural environmental atmosphere only, serene and wordless with complete vocal silence."
    ),
    "skill_motion": (
        "Animate this exact 2D anime illustration as one continuous, vivid yet calm living shot. "
        "Preserve the exact character identity, face, eyes, irises, gaze, eyelashes, hairstyle, clothing, body proportions, anatomy, pose, expression, palette, shading, line art, background design, and full framing. "
        "The character remains completely mute and composed: the lips stay firmly sealed and the jaw stays completely still in the exact original expression throughout the entire clip. "
        "Keep the camera locked and steady. "
        "Animate one smooth natural cycle: steady quiet breathing in the chest and shoulders, subtle relaxed posture shift, and visible breeze swaying hair strands, ties, drawstrings, and nearby fabric while hands, fingers, and eyes stay crisp and steady. "
        "Animate existing background elements (foliage, curtains, water waves, dappled light, shadows, steam, atmosphere) cleanly and coherently. "
        "Soundtrack: pure soft ambient breeze and environmental atmosphere only, completely wordless with total vocal silence."
    ),
    "cinematic_power": (
        "Animate this exact 2D anime illustration as a polished, high-energy cinematic anime power scene while preserving the exact character identity, face, eyes, irises, gaze, hairstyle, "
        "clothing, anatomy, proportions, hand and finger count, original held object, palette, line art, background design, composition, and full framing. "
        "The character remains completely mute and intimidating: the lips stay firmly sealed and the jaw stays completely motionless in the exact original expression from start to finish. "
        "Create dramatic, clearly visible motion: powerful steady chest breathing, strong gusts of wind whipping the hair strands and clothing dynamically with vivid secondary motion, while keeping the eyes intensely focused and crisp. "
        "Animate existing light, aura, energy arcs, and background atmosphere with flowing pulses, drifting embers or glowing dust motes, and dramatic rim-light reflections sweeping across the face, eyes, hair edges, and clothes. "
        "Soundtrack: pure deep wind hum and crackling atmospheric energy only, completely wordless with total vocal silence."
    ),
}

FX_THEMES = {
    "sunlit_garden": {
        "label_th": "สวนแสงแดด & กลีบดอกไม้",
        "label_en": "Sunlit Garden & Petals",
        "variants": [
            "Gentle garden breeze sways hair strands, ribbons, and nearby leaves; delicate flower petals and golden pollen motes drift gracefully across sunlit foliage with warm dappled light shifting softly over hair and clothing.",
            "Fresh spring wind ripples through trees and grass while soft cherry-blossom petals float diagonally through sunlit air, casting moving sunbeams and crisp rim highlights across the character and background.",
            "Lively outdoor breeze animates foliage shadows, drifting leaves, and floating sunlit dust motes in layered depth planes while warm golden sunlight shimmers smoothly across eyes, hair edges, and fabric.",
        ],
    },
    "cyber_neon": {
        "label_th": "กลางคืนนีออน & ละอองฝน",
        "label_en": "Cyber Neon & Rain",
        "variants": [
            "Cool night breeze ruffles hair and coat edges as shimmering neon rim reflections pulse smoothly across wet surfaces, fine angled rain streaks fall cleanly, and glowing city mist drifts behind the character.",
            "Electric neon magenta and cyan highlights ripple softly over hair strands and shoulders while misty night vapor and luminous bokeh motes drift steadily across the dark urban backdrop.",
            "Crisp cyber night atmosphere with fine drifting rain droplets, subtle wet specular sheen on clothing and hair edges, and smooth shifting neon glow reflections in the background.",
        ],
    },
    "inferno_embers": {
        "label_th": "เปลวไฟ & สะเก็ดไฟ",
        "label_en": "Inferno & Embers",
        "variants": [
            "Strong heated updraft whips hair strands and fabric dramatically while glowing orange embers and rising sparks drift upward past the character with flickering warm firelight dancing across edges.",
            "Swirling cinders, radiant sparks, and faint rising smoke wisps ascend smoothly across foreground and background depth planes as warm crimson-gold rim highlights shimmer steadily.",
            "Dynamic warm wind carries floating glowing embers and heat-haze light pulses around the scene while dramatic amber fire reflections shift naturally across hair, clothing folds, and surroundings.",
        ],
    },
    "ocean_breeze": {
        "label_th": "ทะเล & ละอองน้ำ",
        "label_en": "Ocean Breeze & Mist",
        "variants": [
            "Fresh sea breeze blows hair strands, ties, and fabric visibly while turquoise water surface glints with sunlit ripples, fine ocean mist droplets drift gently, and bright clouds glide slowly overhead.",
            "Shimmering coastal water caustics and sparkling sun reflections dance across the scene as cool ocean wind lifts hair tips and fine sea-spray sparkles float softly in the sunlight.",
            "Smooth rhythmic coastal waves shimmer beneath a crisp sea breeze, lifting loose hair and ribbons while translucent water-mist motes drift gracefully across sunlit air.",
        ],
    },
    "arcane_magic": {
        "label_th": "เวทมนตร์ & ละอองดาว",
        "label_en": "Arcane Magic & Stardust",
        "variants": [
            "Luminous arcane mana motes and tiny crystalline sparkles orbit gently in layered depth planes while a soft etheric breeze lifts hair strands and subtle magical rim-light shimmers cleanly.",
            "Ethereal glowing stardust wisps and soft aurora light waves flow gracefully behind the character as floating magical particles drift upward and delicate iridescent highlights shift across eyes and hair.",
            "Mystical ambient energy pulses smoothly around existing magical accents, scattering slow floating star-sparkles and gentle breeze motion through hair and clothing folds.",
        ],
    },
    "winter_snow": {
        "label_th": "หิมะโปรย & แสงดาว",
        "label_en": "Winter Snow & Frost",
        "variants": [
            "Crisp winter breeze gently sways hair and scarf/collar edges while soft snowflakes of varying sizes drift gracefully across foreground and background depth planes under cool sparkling light.",
            "Serene snowfall glides diagonally through crisp air alongside delicate icy diamond-dust sparkles and subtle frosty light shimmer across hair highlights and winter surroundings.",
            "Quiet snowy atmosphere with slow drifting snow flurries, gentle breathing motion, subtle icy mist wisps, and soft crystalline reflections shimmering cleanly across the scene.",
        ],
    },
    "golden_cozy": {
        "label_th": "แสงอุ่น & ฝุ่นแสง",
        "label_en": "Golden Hour & Warm Dust",
        "variants": [
            "Warm golden-hour sunbeams stream softly across the scene, illuminating tiny floating dust motes while a gentle indoor/outdoor breeze sways hair strands and loose fabric comfortably.",
            "Soft amber light rays shift gradually across hair highlights and clothing folds while delicate sunlit particles drift lazily in warm peaceful air.",
            "Cozy warm evening glow breathes gently across the environment with slow floating golden motes, subtle fabric sway, and rich cinematic sunset rim highlights.",
        ],
    },
    "moonlit_mist": {
        "label_th": "ราตรีหมอก & ขนนกลอย",
        "label_en": "Moonlit Mist & Feathers",
        "variants": [
            "Cool silver moonlight glints softly across hair and eyes while translucent night mist curls slowly across the background and delicate drifting feathers or pale petals float across the frame.",
            "Atmospheric moonlit haze drifts serenely behind the character as a quiet night breeze lifts loose hair strands and pale luminous motes glide smoothly through the dark sky.",
            "Calm nocturnal breeze ripples clothing folds and hair tips beneath cool silver-blue moonlight highlights while slow volumetric mist and soft floating wisps pass smoothly.",
        ],
    },
}


def analyze_scene_fx(image_bytes: bytes, fx_style: str = "auto", fx_variant: int = 0) -> dict:
    """Inspect image palette/luminance/hue with PIL+numpy and pick adaptive anime FX."""
    import io
    import random as _rnd
    import numpy as np
    from PIL import Image, ImageOps

    req_style = (fx_style or "auto").strip()
    reason = "manual_selection"

    if req_style not in FX_THEMES:
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(image_bytes))).convert("RGB")
        im.thumbnail((128, 128), Image.Resampling.BILINEAR)
        rgb = np.asarray(im, dtype=np.float32) / 255.0
        hsv = np.asarray(im.convert("HSV"), dtype=np.float32)
        h = hsv[:, :, 0]  # 0..255
        s = hsv[:, :, 1] / 255.0
        v = hsv[:, :, 2] / 255.0

        mean_v = float(v.mean())
        mean_s = float(s.mean())
        dark_ratio = float((v < 0.28).mean())
        bright_ratio = float((v > 0.76).mean())
        sat_mask = (s > 0.22) & (v > 0.18)
        sat_frac = float(sat_mask.mean())

        if sat_frac > 0.03:
            hs = h[sat_mask]
            fire_share = float(((hs <= 20) | (hs >= 242)).mean())
            gold_share = float(((hs > 20) & (hs <= 44)).mean())
            green_share = float(((hs > 44) & (hs <= 112)).mean())
            cyan_share = float(((hs > 112) & (hs <= 155)).mean())
            blue_share = float(((hs > 155) & (hs <= 186)).mean())
            purple_share = float(((hs > 186) & (hs < 242)).mean())
        else:
            fire_share = gold_share = green_share = cyan_share = blue_share = purple_share = 0.0

        warm_score = float((rgb[:, :, 0] - rgb[:, :, 2]).mean())
        if dark_ratio >= 0.42 and (cyan_share + purple_share >= 0.22 or (mean_s >= 0.35 and blue_share >= 0.28)):
            chosen = "cyber_neon"
            reason = "dark scene with vivid neon cyan/magenta/blue accents"
        elif fire_share >= 0.30 and (mean_s >= 0.34 or dark_ratio >= 0.25):
            chosen = "inferno_embers"
            reason = "high warm crimson/orange fire palette"
        elif purple_share >= 0.24 and mean_s >= 0.26:
            chosen = "arcane_magic"
            reason = "rich violet/magenta tones suited for arcane particles"
        elif green_share >= 0.24:
            chosen = "sunlit_garden"
            reason = "abundant natural foliage green tones"
        elif (cyan_share + blue_share) >= 0.34 and mean_v >= 0.46:
            chosen = "ocean_breeze"
            reason = "bright coastal blue/aqua palette"
        elif bright_ratio >= 0.42 and mean_s <= 0.24:
            chosen = "winter_snow"
            reason = "high-key bright low-saturation winter tones"
        elif dark_ratio >= 0.44:
            chosen = "moonlit_mist"
            reason = "low-key nocturnal tones suited for mist and moonlight"
        elif warm_score >= 0.06 or gold_share >= 0.24:
            chosen = "golden_cozy"
            reason = "warm amber/golden hour lighting"
        else:
            chosen = "sunlit_garden" if mean_v >= 0.48 else "moonlit_mist"
            reason = "balanced daylight palette" if mean_v >= 0.48 else "balanced cool/dim palette"
    else:
        chosen = req_style

    theme = FX_THEMES[chosen]
    variants = theme["variants"]
    idx = _rnd.randrange(len(variants)) if int(fx_variant) < 0 else int(fx_variant) % len(variants)
    return {
        "fx_style": chosen,
        "label_th": theme["label_th"],
        "label_en": theme["label_en"],
        "fx_variant": idx,
        "prompt_snippet": variants[idx],
        "reason": reason,
    }


@app.cls(
    image=image,
    gpu=["H200", "H100", "A100-80GB"],
    memory=65536,
    timeout=1200,
    scaledown_window=20,
    volumes={"/cache": vol},
)
class H3Worker:
    @modal.enter()
    def load_models(self):
        import torch
        from diffusers import ComponentsManager, ModularPipeline

        torch.backends.cuda.matmul.allow_tf32 = True
        torch.backends.cudnn.benchmark = True

        os.makedirs("/cache/weights", exist_ok=True)
        vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
        self.reserve_margin = "12GB" if vram_gb >= 100 else "6GB"
        print(f"Loaded on GPU: {torch.cuda.get_device_name(0)} ({vram_gb:.1f} GB VRAM), margin={self.reserve_margin}", flush=True)
        self.manager = ComponentsManager()
        self.pipe = ModularPipeline.from_pretrained(
            "MiniMaxAI/MiniMax-H3",
            revision=MODEL_REVISION,
            workflow="fl2va",
            components_manager=self.manager,
        )
        self.pipe.load_components(dtype=torch.bfloat16)
        self.manager.enable_auto_cpu_offload(device="cuda", memory_reserve_margin=self.reserve_margin)
        vol.commit()

    @modal.method()
    def render_video(
        self,
        image_bytes: bytes,
        duration_seconds: int = 10,
        steps: int = 16,
        output_fps: int = 40,
        motion_preset: str = "dynamic_anime",
        extra_instruction: str = "",
        resolution_tier: str = "hd_576p",
        ai_upscale: str = "anime_2x",
        seed: int = -1,
        loop_mode: bool = False,
        allow_blink: bool = False,
        crossfade_loop: bool = True,
        fx_style: str = "auto",
        fx_variant: int = 0,
    ) -> dict:
        import io
        import av
        import numpy as np
        import torch
        import torch.nn as nn
        import torch.nn.functional as F
        from PIL import Image, ImageOps
        from diffusers.utils.export_utils import encode_video

        # --- Helper models (Anti-Ghost RIFE v4.25 + Real-ESRGAN AnimeVideo v3) ---
        grid_cache = {}

        def rife_warp(x, flow):
            k = (str(flow.device), str(flow.size()))
            if k not in grid_cache:
                hg = torch.linspace(-1.0, 1.0, flow.shape[3], device=flow.device).view(1, 1, 1, flow.shape[3]).expand(flow.shape[0], -1, flow.shape[2], -1)
                vg = torch.linspace(-1.0, 1.0, flow.shape[2], device=flow.device).view(1, 1, flow.shape[2], 1).expand(flow.shape[0], -1, -1, flow.shape[3])
                grid_cache[k] = torch.cat([hg, vg], 1)
            fn = torch.cat([
                flow[:, 0:1] / ((x.shape[3] - 1.0) / 2.0),
                flow[:, 1:2] / ((x.shape[2] - 1.0) / 2.0),
            ], 1)
            return F.grid_sample(x, (grid_cache[k] + fn).permute(0, 2, 3, 1), mode="bilinear", padding_mode="border", align_corners=True)

        def rconv(in_p, out_p, ks=3, st=1, pad=1):
            return nn.Sequential(nn.Conv2d(in_p, out_p, ks, st, pad, bias=True), nn.LeakyReLU(0.2, True))

        class Head(nn.Module):
            def __init__(self):
                super().__init__()
                self.cnn0 = nn.Conv2d(3, 16, 3, 2, 1)
                self.cnn1 = nn.Conv2d(16, 16, 3, 1, 1)
                self.cnn2 = nn.Conv2d(16, 16, 3, 1, 1)
                self.cnn3 = nn.ConvTranspose2d(16, 4, 4, 2, 1)
                self.relu = nn.LeakyReLU(0.2, True)

            def forward(self, x):
                return self.cnn3(self.relu(self.cnn2(self.relu(self.cnn1(self.relu(self.cnn0(x)))))))

        class ResConv(nn.Module):
            def __init__(self, c):
                super().__init__()
                self.conv = nn.Conv2d(c, c, 3, 1, 1)
                self.beta = nn.Parameter(torch.ones((1, c, 1, 1)))
                self.relu = nn.LeakyReLU(0.2, True)

            def forward(self, x):
                return self.relu(self.conv(x) * self.beta + x)

        class IFBlock(nn.Module):
            def __init__(self, in_p, c=64):
                super().__init__()
                self.conv0 = nn.Sequential(rconv(in_p, c // 2, 3, 2, 1), rconv(c // 2, c, 3, 2, 1))
                self.convblock = nn.Sequential(*[ResConv(c) for _ in range(8)])
                self.lastconv = nn.Sequential(nn.ConvTranspose2d(c, 52, 4, 2, 1), nn.PixelShuffle(2))

            def forward(self, x, flow=None, scale=1):
                x = F.interpolate(x, scale_factor=1.0 / scale, mode="bilinear", align_corners=False)
                if flow is not None:
                    flow = F.interpolate(flow, scale_factor=1.0 / scale, mode="bilinear", align_corners=False) * (1.0 / scale)
                    x = torch.cat((x, flow), 1)
                tmp = F.interpolate(self.lastconv(self.convblock(self.conv0(x))), scale_factor=scale, mode="bilinear", align_corners=False)
                return tmp[:, :4] * scale, tmp[:, 4:5], tmp[:, 5:]

        class IFNet(nn.Module):
            def __init__(self):
                super().__init__()
                self.block0 = IFBlock(15, c=192)
                self.block1 = IFBlock(28, c=128)
                self.block2 = IFBlock(28, c=64)
                self.block3 = IFBlock(28, c=32)
                self.encode = Head()

            def forward(self, img0, img1, timestep=0.5, scale_list=(8, 4, 2, 1)):
                ts = (img0[:, :1].clone() * 0 + 1) * float(timestep)
                f0, f1 = self.encode(img0[:, :3]), self.encode(img1[:, :3])
                w0, w1 = img0, img1
                flow = mask = feat = None
                for i, blk in enumerate((self.block0, self.block1, self.block2, self.block3)):
                    if flow is None:
                        flow, mask, feat = blk(torch.cat((img0[:, :3], img1[:, :3], f0, f1, ts), 1), None, scale=scale_list[i])
                    else:
                        fd, mask, feat = blk(torch.cat((w0[:, :3], w1[:, :3], rife_warp(f0, flow[:, :2]), rife_warp(f1, flow[:, 2:4]), ts, mask, feat), 1), flow, scale=scale_list[i])
                        flow = flow + fd
                    w0, w1 = rife_warp(img0, flow[:, :2]), rife_warp(img1, flow[:, 2:4])
                m = torch.sigmoid(mask)
                blended = w0 * m + w1 * (1.0 - m)
                # Anti-ghost occlusion guard: snap disagreeing blink/edge pixels to nearest sharp real frame
                disagree = (w0 - w1).abs().mean(dim=1, keepdim=True)
                ghost_mask = ((disagree - 0.06) / 0.08).clamp_(0.0, 1.0)
                ghost_mask = F.avg_pool2d(F.max_pool2d(ghost_mask, 5, 1, 2), 5, 1, 2)
                nearest = img0 if float(timestep) < 0.5 else img1
                return (blended * (1.0 - ghost_mask) + nearest * ghost_mask).clamp_(0, 1)

        class SRVGGNetCompact(nn.Module):
            def __init__(self, num_in_ch=3, num_out_ch=3, num_feat=64, num_conv=16, upscale=4):
                super().__init__()
                self.upscale = upscale
                self.body = nn.ModuleList([nn.Conv2d(num_in_ch, num_feat, 3, 1, 1), nn.PReLU(num_parameters=num_feat)])
                for _ in range(num_conv):
                    self.body.extend([nn.Conv2d(num_feat, num_feat, 3, 1, 1), nn.PReLU(num_parameters=num_feat)])
                self.body.append(nn.Conv2d(num_feat, num_out_ch * upscale * upscale, 3, 1, 1))
                self.upsampler = nn.PixelShuffle(upscale)

            def forward(self, x):
                out = x
                for layer in self.body:
                    out = layer(out)
                return (self.upsampler(out) + F.interpolate(x, scale_factor=self.upscale, mode="nearest")).clamp_(0, 1)

        # --- Step 1: Prepare image & generate with MiniMax-H3 ---
        t0 = time.perf_counter()
        ref = ImageOps.exif_transpose(Image.open(io.BytesIO(image_bytes))).convert("RGB")
        if resolution_tier == "hd_720p":
            max_min_side, max_pixels = 768, 921600
        elif resolution_tier == "hd_576p":
            max_min_side, max_pixels = 576, 620000
        else:
            max_min_side, max_pixels = 512, 524288
        scale = min(max_min_side / min(ref.size), math.sqrt(max_pixels / (ref.width * ref.height)))
        width = max(32, int(ref.width * scale / 32) * 32)
        height = max(32, int(ref.height * scale / 32) * 32)
        ref = ref.resize((width, height), Image.Resampling.LANCZOS)

        used_seed = random.randint(1, 2_000_000_000) if int(seed) < 0 else int(seed)
        model_fps = 24
        num_frames = 17 * math.ceil((int(duration_seconds) * model_fps - 5) / 17) + 5
        prompt = APP_PROMPTS.get(motion_preset, APP_PROMPTS["dynamic_anime"])
        used_fx_style = fx_style
        used_fx_variant = int(fx_variant)
        if motion_preset == "auto_adaptive" or (fx_style and fx_style != "auto"):
            fx_info = analyze_scene_fx(image_bytes, fx_style=fx_style, fx_variant=fx_variant)
            used_fx_style = fx_info["fx_style"]
            used_fx_variant = fx_info["fx_variant"]
            if fx_info["prompt_snippet"] not in extra_instruction:
                prompt += " " + fx_info["prompt_snippet"]
        if allow_blink:
            prompt += " The character performs one slow, clean, crisp blink near the middle while keeping exact eye shape and iris details."
        else:
            prompt += " Keep the character's eyes open, crisp, clear, and steadily focused with exact original irises, highlights, and eyelashes throughout every frame."
        if extra_instruction.strip():
            prompt += " Additional scene-specific direction: " + extra_instruction.strip()

        gc.collect()
        torch.cuda.empty_cache()
        self.pipe.transformer.reset_attention_backend()
        self.manager.enable_auto_cpu_offload(device="cuda", memory_reserve_margin=self.reserve_margin)

        pipe_kwargs = dict(
            prompt=prompt,
            image=ref,
            width=width,
            height=height,
            num_frames=num_frames,
            num_inference_steps=int(steps),
            generator=torch.Generator().manual_seed(used_seed),
            output=["videos"],
        )
        if loop_mode:
            pipe_kwargs["last_image"] = ref

        generated = self.pipe(**pipe_kwargs)
        torch.cuda.synchronize()

        with tempfile.TemporaryDirectory() as tmpdir:
            raw_path = str(Path(tmpdir) / "raw_24fps.mp4")
            out_path = str(Path(tmpdir) / "final.mp4")
            encode_video(generated["videos"][0], fps=model_fps, output_path=raw_path)
            del generated
            gc.collect()
            torch.cuda.empty_cache()

            # Decode 24 FPS RGB frames (+ optional 3-frame loop tail blend)
            frames = []
            c = av.open(raw_path)
            for f in c.decode(video=0):
                frames.append(f.to_ndarray(format="rgb24"))
            c.close()

            if loop_mode and len(frames) > 5:
                f0 = frames[0].astype(np.float32)
                for k in range(3):
                    idx = len(frames) - 3 + k
                    a = (k + 1) / 4.0
                    frames[idx] = np.clip(np.round(frames[idx].astype(np.float32) * (1.0 - a) + f0 * a), 0, 255).astype(np.uint8)

            in_h, in_w = frames[0].shape[:2]

            # Step 2: RIFE v4.25 GPU interpolation
            if int(output_fps) > model_fps:
                rife_w = "/cache/weights/rife_v425_flownet.pkl"
                if not os.path.isfile(rife_w):
                    urllib.request.urlretrieve("https://huggingface.co/daydreamlive/RIFE/resolve/main/flownet.pkl", rife_w)
                    vol.commit()
                rife = IFNet()
                raw_sd = torch.load(rife_w, map_location="cpu", weights_only=True)
                rife.load_state_dict({k.replace("module.", ""): v for k, v in raw_sd.items()}, strict=False)
                rife.eval().cuda()

                ph, pw = ((in_h - 1) // 64 + 1) * 64, ((in_w - 1) // 64 + 1) * 64
                pad = (0, pw - in_w, 0, ph - in_h)

                def to_t(arr):
                    t = torch.from_numpy(arr).permute(2, 0, 1).unsqueeze(0).to(device="cuda", dtype=torch.float32) / 255.0
                    return F.pad(t, pad, mode="replicate") if (pad[1] or pad[3]) else t

                n_in = len(frames)
                n_out = max(1, int(round((n_in - 1) * int(output_fps) / model_fps))) + 1
                out_frames = []
                cached = -1
                t0_g = t1_g = None
                with torch.inference_mode():
                    for k in range(n_out):
                        pos = k * (model_fps / float(output_fps))
                        idx = min(int(math.floor(pos)), n_in - 1)
                        frac = pos - idx
                        if idx >= n_in - 1 or frac < 1e-4:
                            out_frames.append(frames[idx])
                        elif frac > 1.0 - 1e-4:
                            out_frames.append(frames[idx + 1])
                        else:
                            if idx != cached:
                                t0_g, t1_g, cached = to_t(frames[idx]), to_t(frames[idx + 1]), idx
                            mid = rife(t0_g, t1_g, timestep=frac)[:, :, :in_h, :in_w]
                            out_frames.append(mid[0].permute(1, 2, 0).mul_(255.0).round_().byte().cpu().numpy())
                frames = out_frames
                del rife, t0_g, t1_g
                grid_cache.clear()
                gc.collect()
                torch.cuda.empty_cache()

            # Step 2.5: True seamless forward Crossfade Loop (cosine ease, zero duplicate wrap frame, single-pass AAA)
            if crossfade_loop and not loop_mode and len(frames) > int(output_fps) * 3:
                fade_n = max(8, min(int(round(1.25 * int(output_fps))), len(frames) // 3))
                body = [f.copy() for f in frames[fade_n:]]
                for k in range(fade_n):
                    alpha = 0.5 * (1.0 - math.cos(math.pi * (k + 1) / float(fade_n + 1)))
                    idx = len(body) - fade_n + k
                    blended = body[idx].astype(np.float32) * (1.0 - alpha) + frames[k].astype(np.float32) * alpha
                    body[idx] = np.clip(np.round(blended), 0, 255).astype(np.uint8)
                frames = body

            # Step 3: Real-ESRGAN Anime 2x + AAA H.264 CRF 14 encode
            upscaler = None
            if ai_upscale == "anime_2x":
                out_w, out_h = (in_w * 2) // 2 * 2, (in_h * 2) // 2 * 2
                esr_w = "/cache/weights/realesr-animevideov3.pth"
                if not os.path.isfile(esr_w):
                    urllib.request.urlretrieve("https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-animevideov3.pth", esr_w)
                    vol.commit()
                upscaler = SRVGGNetCompact()
                ckpt = torch.load(esr_w, map_location="cpu", weights_only=True)
                upscaler.load_state_dict(ckpt.get("params", ckpt.get("params_ema", ckpt)), strict=True)
                upscaler.eval().half().cuda()
            else:
                out_w, out_h = in_w, in_h

            ff = subprocess.Popen(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-f", "rawvideo", "-pix_fmt", "rgb24",
                    "-s", f"{out_w}x{out_h}", "-r", str(output_fps), "-i", "-",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "14",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", out_path,
                ],
                stdin=subprocess.PIPE,
            )
            try:
                with torch.inference_mode():
                    for rgb in frames:
                        if upscaler is not None:
                            t = torch.from_numpy(rgb).permute(2, 0, 1).unsqueeze(0).to(device="cuda", dtype=torch.float16) / 255.0
                            sr2 = F.interpolate(upscaler(t), size=(out_h, out_w), mode="area").clamp_(0, 1)
                            rgb = sr2[0].permute(1, 2, 0).mul_(255.0).round_().byte().cpu().numpy()
                        ff.stdin.write(rgb.tobytes())
            finally:
                if ff.stdin:
                    ff.stdin.close()
                ret = ff.wait()
                if upscaler is not None:
                    del upscaler
                gc.collect()
                torch.cuda.empty_cache()
                if ret != 0:
                    raise RuntimeError(f"ffmpeg failed ({ret})")

            video_bytes = Path(out_path).read_bytes()
            return {
                "video_bytes": video_bytes,
                "meta": {
                    "gen_size": f"{width}x{height}",
                    "out_size": f"{out_w}x{out_h}",
                    "fps": int(output_fps),
                    "frames": len(frames),
                    "steps": int(steps),
                    "crossfade_loop": bool(crossfade_loop),
                    "seed": used_seed,
                    "fx_style": used_fx_style,
                    "fx_variant": used_fx_variant,
                    "elapsed_s": round(time.perf_counter() - t0, 1),
                    "bytes": len(video_bytes),
                },
            }


# --- Lightweight CPU FastAPI gateway (costs ~$0 when idle, async job_id polling) ---
web_image = modal.Image.debian_slim(python_version="3.12").pip_install("fastapi[standard]", "pillow", "numpy")


@app.function(
    image=web_image,
    secrets=[modal.Secret.from_name("h3-studio-secret")],
    scaledown_window=60,
)
@modal.asgi_app()
def api():
    import secrets
    from fastapi import Body, FastAPI, Header, HTTPException
    from fastapi.responses import HTMLResponse, JSONResponse, Response

    web = FastAPI(title="MiniMax H3 Studio API")

    def _check_auth(authorization: str | None):
        expected = os.environ.get("H3_API_TOKEN", "")
        token = (authorization or "").removeprefix("Bearer ").strip()
        if not expected or not secrets.compare_digest(token, expected):
            raise HTTPException(status_code=401, detail="รหัสผ่าน (API Token) ไม่ถูกต้อง")

    @web.get("/auth-check")
    def auth_check(authorization: str | None = Header(default=None)):
        _check_auth(authorization)
        return {"ok": True}

    @web.post("/analyze-fx")
    def analyze_fx(data: dict = Body(...), authorization: str | None = Header(default=None)):
        _check_auth(authorization)
        if not data.get("image_b64"):
            raise HTTPException(status_code=400, detail="missing image_b64")
        return analyze_scene_fx(
            base64.b64decode(data["image_b64"]),
            fx_style=str(data.get("fx_style", "auto")),
            fx_variant=int(data.get("fx_variant", 0)),
        )

    @web.get("/", response_class=HTMLResponse)
    def home():
        return """<!doctype html>
<html lang="th"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>H3 Studio</title>
<style>
:root{
  --bg:#09090b;--surface:#111114;--surface2:#18181c;--border:#242429;--border-hi:#34343c;
  --text:#fafafa;--muted:#8e8e98;--accent:#ffffff;--accent-fg:#09090b;--ok:#34d399;--err:#f87171;
}
*{box-sizing:border-box;margin:0;padding:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans Thai",Inter,sans-serif}
body{background:var(--bg);color:var(--text);min-height:100vh;-webkit-font-smoothing:antialiased}
.hidden{display:none!important}

/* Auth gate (shown only once) */
.gate{min-height:100vh;display:flex;align-items:center;justify-content:center;padding:24px}
.gate-card{width:100%;max-width:360px;background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:28px}
.gate-card h1{font-size:18px;font-weight:600;letter-spacing:-.02em;margin-bottom:6px}
.gate-card p{font-size:13px;color:var(--muted);line-height:1.5;margin-bottom:18px}
.gate-err{font-size:12px;color:var(--err);margin-top:8px;min-height:16px}

/* App shell */
.shell{max-width:1040px;margin:0 auto;padding:24px 20px 40px}
header{display:flex;align-items:center;justify-content:space-between;margin-bottom:24px;padding-bottom:16px;border-bottom:1px solid var(--border)}
.brand{display:flex;align-items:center;gap:10px}
.brand h1{font-size:16px;font-weight:600;letter-spacing:-.02em}
.badge{font-size:11px;color:var(--muted);border:1px solid var(--border);border-radius:999px;padding:2px 9px;display:inline-flex;align-items:center;gap:5px}
.dot{width:6px;height:6px;border-radius:50%;background:var(--ok)}
.key-btn{background:transparent;border:1px solid var(--border);color:var(--muted);border-radius:999px;padding:5px 12px;font-size:12px;cursor:pointer;transition:.15s}
.key-btn:hover{border-color:var(--border-hi);color:var(--text)}

.grid{display:grid;grid-template-columns:390px 1fr;gap:20px;align-items:start}
@media(max-width:860px){.grid{grid-template-columns:1fr}}

.panel{background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:20px}
.section{margin-top:16px}
.section:first-child{margin-top:0}
.lbl{display:flex;justify-content:space-between;align-items:center;font-size:12px;color:var(--muted);margin-bottom:8px;font-weight:500}

/* Upload dropzone */
.drop{position:relative;border:1px dashed var(--border-hi);border-radius:12px;background:var(--surface2);min-height:180px;display:flex;flex-direction:column;align-items:center;justify-content:center;cursor:pointer;overflow:hidden;transition:.15s;padding:14px;text-align:center}
.drop:hover,.drop.drag{border-color:#71717a;background:#1c1c21}
.drop.has-img{padding:0;border-style:solid;border-color:var(--border)}
.drop-hint{font-size:13px;color:var(--muted);line-height:1.6}
.drop-hint strong{color:var(--text);font-weight:500;display:block;margin-bottom:2px}
.drop img{width:100%;max-height:280px;object-fit:contain;display:none;background:#09090b}
.drop.has-img img{display:block}
.drop.has-img .drop-hint{display:none}
.change-tag{position:absolute;bottom:10px;right:10px;background:rgba(9,9,11,.78);backdrop-filter:blur(8px);border:1px solid var(--border-hi);color:var(--text);font-size:11px;padding:4px 10px;border-radius:999px;display:none}
.drop.has-img .change-tag{display:block}

/* Segmented motion selector */
.seg{display:grid;grid-template-columns:repeat(2,1fr);gap:4px;background:var(--surface2);padding:4px;border-radius:10px;border:1px solid var(--border)}
.seg button{background:transparent;border:0;color:var(--muted);font-size:12px;font-weight:500;padding:7px 6px;border-radius:7px;cursor:pointer;transition:.15s}
.seg button.active{background:var(--text);color:var(--accent-fg)}

/* Scene chips */
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chip{background:var(--surface2);border:1px solid var(--border);color:var(--muted);border-radius:999px;padding:5px 11px;font-size:12px;cursor:pointer;transition:.15s}
.chip:hover{border-color:var(--border-hi);color:var(--text)}
.chip.active{background:rgba(255,255,255,.1);border-color:var(--text);color:var(--text)}
.fx-bar{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px}
.fx-badge{font-size:11px;color:#34d399;background:rgba(52,211,153,.1);border:1px solid rgba(52,211,153,.28);border-radius:999px;padding:3px 9px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:230px}
.reroll-btn{background:var(--surface2);border:1px solid var(--border-hi);color:var(--text);border-radius:999px;padding:3px 10px;font-size:11px;cursor:pointer;white-space:nowrap;transition:.15s}
.reroll-btn:hover{border-color:#71717a;background:#1c1c21}

input,select,textarea{width:100%;background:var(--surface2);color:var(--text);border:1px solid var(--border);border-radius:10px;padding:9px 11px;font-size:13px;outline:none;transition:.15s}
input:focus,select:focus,textarea:focus{border-color:#71717a}
textarea{resize:vertical;min-height:56px;line-height:1.45;margin-top:8px}

/* Collapsible advanced settings */
details{margin-top:16px;border-top:1px solid var(--border);padding-top:12px}
summary{list-style:none;cursor:pointer;display:flex;justify-content:space-between;align-items:center;font-size:12px;color:var(--muted);user-select:none}
summary::-webkit-details-marker{display:none}
summary:hover{color:var(--text)}
.summary-val{font-size:11px;color:#6b6b76}
.adv-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:12px}
.adv-grid label{display:block;font-size:11px;color:var(--muted);margin-bottom:4px}

/* Primary button */
.btn-primary{width:100%;margin-top:16px;padding:11px 16px;border:0;border-radius:10px;font-size:14px;font-weight:600;background:var(--accent);color:var(--accent-fg);cursor:pointer;transition:.15s}
.btn-primary:hover{opacity:.9}
.btn-primary:disabled{opacity:.4;cursor:not-allowed}

/* Right stage */
.stage{min-height:520px;display:flex;flex-direction:column;justify-content:center;align-items:center;position:relative}
.empty{text-align:center;color:var(--muted);font-size:13px;padding:40px 20px}
.empty-icon{width:40px;height:40px;border-radius:12px;border:1px solid var(--border);display:inline-flex;align-items:center;justify-content:center;margin-bottom:12px;color:#52525b;font-size:16px}
.loader{width:100%;max-width:320px;text-align:center}
.bar-wrap{height:3px;background:var(--surface2);border-radius:999px;overflow:hidden;margin:14px 0 10px}
.bar{height:100%;width:35%;background:var(--text);border-radius:999px;animation:slide 1.6s ease-in-out infinite}
@keyframes slide{0%{transform:translateX(-110%)}100%{transform:translateX(320%)}}
.loader-title{font-size:14px;font-weight:500}
.loader-sub{font-size:12px;color:var(--muted);margin-top:4px;line-height:1.5}
.err-box{color:var(--err);font-size:13px;background:rgba(248,113,113,.08);border:1px solid rgba(248,113,113,.25);border-radius:10px;padding:12px 14px;width:100%;word-break:break-word}
.result-wrap{width:100%}
video{width:100%;max-height:580px;border-radius:12px;background:#000;display:block}
.result-bar{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:14px;flex-wrap:wrap}
.meta{font-size:12px;color:var(--muted)}
.btn-dl{display:inline-flex;align-items:center;gap:6px;padding:8px 16px;border-radius:9px;background:var(--text);color:var(--accent-fg);text-decoration:none;font-size:13px;font-weight:600}
.btn-dl:hover{opacity:.9}
</style></head><body>

<div id="gate" class="gate hidden">
  <div class="gate-card">
    <h1>H3 Studio</h1>
    <p>ใส่รหัสเข้าใช้งานเพียงครั้งเดียว ระบบจะจำไว้ในเบราว์เซอร์นี้ให้อัตโนมัติ</p>
    <input id="gateToken" type="password" placeholder="H3_API_TOKEN" autocomplete="off">
    <button id="gateBtn" class="btn-primary">เข้าใช้งาน</button>
    <div id="gateErr" class="gate-err"></div>
  </div>
</div>

<div id="app" class="shell hidden">
  <header>
    <div class="brand">
      <h1>H3 Studio</h1>
      <span class="badge"><span class="dot"></span>H200 · Auto-Sleep</span>
    </div>
    <button id="logoutBtn" class="key-btn" title="เปลี่ยนรหัสเข้าใช้งาน">เชื่อมต่อแล้ว · เปลี่ยนรหัส</button>
  </header>

  <div class="grid">
    <div class="panel">
      <div class="section">
        <div class="lbl"><span>ภาพต้นฉบับ</span><span style="font-size:11px">วาง Ctrl+V หรือลากวางได้</span></div>
        <div id="drop" class="drop">
          <div class="drop-hint"><strong>เลือกภาพตัวละคร</strong>JPG · PNG · WebP</div>
          <img id="preview" alt="">
          <span class="change-tag">เปลี่ยนภาพ</span>
          <input id="file" type="file" accept="image/*" class="hidden">
        </div>
      </div>

      <div class="section">
        <div class="lbl"><span>สไตล์การเคลื่อนไหว</span></div>
        <div class="seg" id="motionSeg">
          <button type="button" data-val="auto_adaptive" class="active">✨ Auto ตามรูป</button>
          <button type="button" data-val="skill_motion">นุ่มนวล (ล็อกกล้อง)</button>
          <button type="button" data-val="dynamic_anime">พริ้วมีชีวิต</button>
          <button type="button" data-val="cinematic_power">ฉากพลัง</button>
        </div>
      </div>

      <div class="section">
        <div class="lbl"><span>โทนเอฟเฟกต์ (เปลี่ยนตามรูป / เลือกเอง)</span><span style="font-size:11px">มี 3 แบบต่อธีม</span></div>
        <div class="fx-bar">
          <span id="fxBadge" class="fx-badge">✨ อัปโหลดภาพเพื่อวิเคราะห์เอฟเฟกต์</span>
          <button type="button" id="rerollBtn" class="reroll-btn">🎲 สุ่มเอฟเฟกต์ใหม่</button>
        </div>
        <div class="chips" id="chips">
          <button type="button" class="chip active" data-fx="auto">✨ Auto ตามรูป</button>
          <button type="button" class="chip" data-fx="sunlit_garden">🌿 สวน & กลีบดอก</button>
          <button type="button" class="chip" data-fx="cyber_neon">🌃 นีออน & ฝน</button>
          <button type="button" class="chip" data-fx="inferno_embers">🔥 ไฟ & สะเก็ด</button>
          <button type="button" class="chip" data-fx="ocean_breeze">🌊 ทะเล & ละออง</button>
          <button type="button" class="chip" data-fx="arcane_magic">🪄 เวทมนตร์</button>
          <button type="button" class="chip" data-fx="winter_snow">❄️ หิมะโปรย</button>
          <button type="button" class="chip" data-fx="golden_cozy">🌅 แสงอุ่น & ฝุ่น</button>
          <button type="button" class="chip" data-fx="moonlit_mist">🌙 หมอก & ขนนก</button>
        </div>
        <textarea id="extra" placeholder="คำสั่งฉากเพิ่มเติม (ระบบจะเติมให้อัตโนมัติเมื่อเลือกภาพ — แก้ไขได้)"></textarea>
      </div>

      <details>
        <summary><span>ตั้งค่าขั้นสูง</span><span id="advSummary" class="summary-val">8s · 576p→2K · 40fps Anti-Ghost · 16 steps · Loop</span></summary>
        <div class="adv-grid">
          <div><label>ความยาว</label><select id="dur"><option>6</option><option selected>8</option><option>10</option><option>11</option></select></div>
          <div><label>Steps</label><select id="steps"><option>12</option><option selected>16</option><option>20</option></select></div>
          <div><label>FPS</label><select id="fps"><option value="24">24 (แท้)</option><option value="30">30</option><option value="40" selected>40 (Anti-Ghost AAA)</option><option value="48">48 (Anti-Ghost)</option></select></div>
          <div><label>ความละเอียด</label><select id="res"><option value="standard_512">512p</option><option value="hd_576p" selected>576p (2K)</option><option value="hd_720p">720p (2.5K)</option></select></div>
          <div><label>โหมด Loop</label><select id="loop"><option value="xfade" selected>Crossfade เนียน (แนะนำ)</option><option value="lock">ล็อกต้น-ท้าย</option><option value="off">ปิด</option></select></div>
          <div><label>กะพริบตา</label><select id="blink"><option value="0" selected>ปิด (ตาคมนิ่งสุด)</option><option value="1">เปิด (กะพริบช้าๆ)</option></select></div>
          <div><label>AI Upscale</label><select id="up"><option value="anime_2x" selected>Anime 2×</option><option value="none">ปิด</option></select></div>
          <div><label>Seed (-1=สุ่ม)</label><input id="seed" type="number" value="-1" title="-1 = สุ่ม"></div>
        </div>
      </details>

      <button id="go" class="btn-primary">สร้างวิดีโอ</button>
    </div>

    <div class="panel stage">
      <div id="emptyState" class="empty">
        <div class="empty-icon">▶</div>
        <div>อัปโหลดภาพด้านซ้ายแล้วกด <strong>สร้างวิดีโอ</strong></div>
      </div>

      <div id="loadingState" class="loader hidden">
        <div class="loader-title">กำลังสร้างบน GPU… <span id="timer">0s</span></div>
        <div class="bar-wrap"><div class="bar"></div></div>
        <div id="loadingSub" class="loader-sub">รีเฟรชหน้าเว็บได้ งานจะดึงต่อให้อัตโนมัติ</div>
      </div>

      <div id="errState" class="err-box hidden"></div>

      <div id="resultState" class="result-wrap hidden">
        <video id="vid" controls loop playsinline></video>
        <div class="result-bar">
          <div id="metaTxt" class="meta"></div>
          <a id="dl" class="btn-dl" download="h3_studio.mp4">ดาวน์โหลด MP4</a>
        </div>
      </div>
    </div>
  </div>
</div>

<script>
const $=id=>document.getElementById(id);
let token='', imgB64='', motionVal='auto_adaptive', fxStyleVal='auto', fxVariantVal=0;

function showStage(name){
  ['emptyState','loadingState','errState','resultState'].forEach(k=>$(k).classList.toggle('hidden', k!==name));
}
function updateSummary(){
  const resLbl=$('res').value==='hd_720p'?'720p':($('res').value==='hd_576p'?'576p':'512p');
  const upLbl=$('up').value==='anime_2x'?'→2×':'';
  const lp=$('loop').value==='off'?'':' · Loop';
  const bl=$('blink').value==='1'?' · Blink':'';
  $('advSummary').textContent=`${$('dur').value}s · ${resLbl}${upLbl} · ${$('fps').value}fps · ${$('steps').value} steps${lp}${bl}`;
}
['dur','steps','fps','res','loop','blink','up'].forEach(id=>$(id).addEventListener('change',updateSummary));

async function verifyAndEnter(t, silent){
  t=(t||'').trim();
  if(!t){ $('gate').classList.remove('hidden'); $('app').classList.add('hidden'); return; }
  try{
    const r=await fetch('/auth-check',{headers:{'Authorization':'Bearer '+t}});
    if(!r.ok) throw new Error('รหัสผ่านไม่ถูกต้อง');
    token=t;
    localStorage.setItem('h3_api_token',t);
    $('gate').classList.add('hidden');
    $('app').classList.remove('hidden');
    const prevJob=localStorage.getItem('h3_last_job_id');
    if(prevJob) pollJob(prevJob, +(localStorage.getItem('h3_last_job_t0')||Date.now()));
  }catch(e){
    localStorage.removeItem('h3_api_token');
    $('gate').classList.remove('hidden');
    $('app').classList.add('hidden');
    if(!silent) $('gateErr').textContent=e.message;
  }
}

$('gateBtn').addEventListener('click',()=>verifyAndEnter($('gateToken').value,false));
$('gateToken').addEventListener('keydown',e=>{if(e.key==='Enter') verifyAndEnter($('gateToken').value,false);});
$('logoutBtn').addEventListener('click',()=>{
  localStorage.removeItem('h3_api_token');
  token=''; $('gateToken').value=''; $('gateErr').textContent='';
  $('app').classList.add('hidden'); $('gate').classList.remove('hidden');
});

// Auto-login via ?token=... (cleans URL bar) or saved localStorage
const urlParams=new URLSearchParams(location.search);
const urlTok=urlParams.get('token');
if(urlTok){
  history.replaceState({},'',location.pathname);
  verifyAndEnter(urlTok,false);
}else{
  verifyAndEnter(localStorage.getItem('h3_api_token')||'',true);
}

async function refreshFxPreview(){
  if(!imgB64 || !token) return;
  $('fxBadge').textContent='⏳ กำลังวิเคราะห์โทนภาพ...';
  try{
    const r=await fetch('/analyze-fx',{
      method:'POST',
      headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},
      body:JSON.stringify({image_b64:imgB64, fx_style:fxStyleVal, fx_variant:fxVariantVal})
    });
    if(!r.ok) return;
    const d=await r.json();
    $('fxBadge').textContent=`✨ ${d.label_th} (แบบ ${d.fx_variant+1}/3)`;
    $('extra').value=d.prompt_snippet||'';
  }catch(_e){
    $('fxBadge').textContent='✨ พร้อมเลือกธีมเอฟเฟกต์';
  }
}

// Image load (click, drag-drop, Ctrl+V paste)
function loadImgFile(f){
  if(!f || !f.type.startsWith('image/')) return;
  const r=new FileReader();
  r.onload=()=>{ imgB64=r.result.split(',')[1]; $('preview').src=r.result; $('drop').classList.add('has-img'); refreshFxPreview(); };
  r.readAsDataURL(f);
}
$('drop').addEventListener('click',()=>$('file').click());
$('file').addEventListener('change',e=>loadImgFile(e.target.files[0]));
$('drop').addEventListener('dragover',e=>{e.preventDefault();$('drop').classList.add('drag');});
$('drop').addEventListener('dragleave',()=>$('drop').classList.remove('drag'));
$('drop').addEventListener('drop',e=>{e.preventDefault();$('drop').classList.remove('drag');loadImgFile(e.dataTransfer.files[0]);});
window.addEventListener('paste',e=>{
  const item=[...(e.clipboardData?.items||[])].find(i=>i.type.startsWith('image/'));
  if(item) loadImgFile(item.getAsFile());
});

// Segmented motion & scene chips
$('motionSeg').querySelectorAll('button').forEach(b=>b.addEventListener('click',()=>{
  $('motionSeg').querySelectorAll('button').forEach(x=>x.classList.remove('active'));
  b.classList.add('active'); motionVal=b.dataset.val;
}));
$('chips').querySelectorAll('.chip').forEach(b=>b.addEventListener('click',()=>{
  $('chips').querySelectorAll('.chip').forEach(x=>x.classList.remove('active'));
  b.classList.add('active');
  fxStyleVal=b.dataset.fx||'auto';
  refreshFxPreview();
}));
$('rerollBtn').addEventListener('click',()=>{
  fxVariantVal=(fxVariantVal+1)%3;
  refreshFxPreview();
});

async function pollJob(job_id, t0){
  $('go').disabled=true;
  showStage('loadingState');
  localStorage.setItem('h3_last_job_id', job_id);
  localStorage.setItem('h3_last_job_t0', String(t0));
  const tick=setInterval(()=>{$('timer').textContent=Math.round((Date.now()-t0)/1000)+'s';},1000);
  try{
    while(true){
      $('timer').textContent=Math.round((Date.now()-t0)/1000)+'s';
      const res=await fetch('/result/'+job_id,{headers:{'Authorization':'Bearer '+token}});
      if(res.status===202){ await new Promise(r=>setTimeout(r,5000)); continue; }
      localStorage.removeItem('h3_last_job_id');
      if(!res.ok) throw new Error(await res.text());
      const blob=await res.blob();
      const url=URL.createObjectURL(blob);
      $('vid').src=url;
      $('dl').href=url; $('dl').download='h3_studio_AAA_'+Date.now()+'.mp4';
      const sec=Math.round((Date.now()-t0)/1000);
      $('metaTxt').textContent=`เสร็จใน ${sec}s · ${(blob.size/1048576).toFixed(2)} MB · ${$('fps').value} FPS`;
      showStage('resultState');
      break;
    }
  }catch(err){
    localStorage.removeItem('h3_last_job_id');
    $('errState').textContent='เกิดข้อผิดพลาด: '+err.message;
    showStage('errState');
  }finally{
    clearInterval(tick);
    $('go').disabled=false;
  }
}

$('go').addEventListener('click',async()=>{
  if(!imgB64){ $('errState').textContent='กรุณาเลือกภาพต้นฉบับก่อน'; showStage('errState'); return; }
  $('go').disabled=true;
  showStage('loadingState');
  const t0=Date.now();
  try{
    const lpMode=$('loop').value;
    const sub=await fetch('/submit',{
      method:'POST',
      headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},
      body:JSON.stringify({
        image_b64:imgB64, duration_seconds:+$('dur').value, steps:+$('steps').value,
        output_fps:+$('fps').value, motion_preset:motionVal,
        extra_instruction:$('extra').value, resolution_tier:$('res').value,
        ai_upscale:$('up').value, seed:+$('seed').value,
        loop_mode:lpMode==='lock',
        crossfade_loop:lpMode==='xfade',
        allow_blink:$('blink').value==='1',
        fx_style:fxStyleVal,
        fx_variant:fxVariantVal
      })
    });
    if(!sub.ok) throw new Error(await sub.text());
    const {job_id}=await sub.json();
    await pollJob(job_id, t0);
  }catch(err){
    $('errState').textContent='เกิดข้อผิดพลาด: '+err.message;
    showStage('errState');
    $('go').disabled=false;
  }
});
</script></body></html>"""

    @web.post("/submit")
    def submit(data: dict = Body(...), authorization: str | None = Header(default=None)):
        _check_auth(authorization)
        if not data.get("image_b64"):
            raise HTTPException(status_code=400, detail="missing image_b64")
        call = H3Worker().render_video.spawn(
            image_bytes=base64.b64decode(data["image_b64"]),
            duration_seconds=int(data.get("duration_seconds", 10)),
            steps=int(data.get("steps", 16)),
            output_fps=int(data.get("output_fps", 40)),
            motion_preset=str(data.get("motion_preset", "dynamic_anime")),
            extra_instruction=str(data.get("extra_instruction", "")),
            resolution_tier=str(data.get("resolution_tier", "hd_576p")),
            ai_upscale=str(data.get("ai_upscale", "anime_2x")),
            seed=int(data.get("seed", -1)),
            loop_mode=bool(data.get("loop_mode", False)),
            allow_blink=bool(data.get("allow_blink", False)),
            crossfade_loop=bool(data.get("crossfade_loop", True)),
            fx_style=str(data.get("fx_style", "auto")),
            fx_variant=int(data.get("fx_variant", 0)),
        )
        return {"job_id": call.object_id, "status": "queued"}

    @web.get("/result/{job_id}")
    def result(job_id: str, authorization: str | None = Header(default=None)):
        _check_auth(authorization)
        fc = modal.functions.FunctionCall.from_id(job_id)
        try:
            res = fc.get(timeout=0)
        except TimeoutError:
            return JSONResponse({"job_id": job_id, "status": "running"}, status_code=202)
        return Response(
            content=res["video_bytes"],
            media_type="video/mp4",
            headers={"X-H3-Meta": str(res["meta"])},
        )

    return web

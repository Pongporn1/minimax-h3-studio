---
name: character-image-animation-workflow
description: Reusable workflow for turning a user-supplied character illustration into a short, identity-preserving animation. Use for image-to-video requests that need stable anime/illustration characters, portrait framing, controlled motion, exact duration/frame rate, silent output, and verified MP4 delivery.
---

# Character Image → Animation

Use this skill for a single still image that should become a restrained character animation while preserving the original artwork.

## Default deliverable

Unless the user specifies otherwise, use:

- one continuous portrait shot
- 10 seconds
- 40 fps as the final exported frame rate
- no audio
- 9:16 portrait output
- one MP4 file

Treat explicit user settings as authoritative. Gemini Omni Flash outputs 24 fps natively; 40 fps is reached by resampling in step 7 (frame duplication, not new motion) — say so. If a requested duration, fps, ratio, or audio mode conflicts with the active video tool, explain the limitation before generation and use the closest supported settings.

## Workflow

1. **Identify the source and constraints.** Confirm the attached image path, requested duration/fps, portrait or landscape ratio, audio, loop intent, and required edges (hands, clothing, weapon, etc.). Do not reopen an attached image just to inspect it if its metadata is already supplied; use PIL or image metadata for dimensions.
2. **Check the Gemini video backend.** Generation uses the Gemini API (Interactions API) through `scripts/generate_video_gemini.py`. Default model: `gemini-omni-1.2-flash` (always pass `--model` explicitly). Verify current limits at https://aistudio.google.com/docs/omni.md.txt if anything fails: duration 3–15 whole seconds, aspect `9:16` or `16:9`, resolution `360p`/`720p`/`1080p`/`4k`, output 24 fps with native audio (cannot be disabled — strip it in step 7). Prerequisites: `pip install google-genai pillow`, `ffmpeg`/`ffprobe` installed, and `GEMINI_API_KEY` set in the environment (never ask the user to paste the key into chat). Do not guess unsupported parameters; Veo `veo-3.1-*-preview` models in the Gemini API are shut down.
3. **Prepare the reference.** The image passed to `--image` must have the exact pixel ratio of `--aspect-ratio`. Use `scripts/prepare_portrait_reference.py` for 9:16. Preserve the complete character: resize only when the ratio difference is negligible; otherwise use padding/letterboxing or ask before materially cropping or distorting. Keep the prepared path separate from the original.
4. **Plan bounded motion.** Preserve face, expression, hairstyle, body proportions, anatomy, costume, hands, palette, linework, shading, and composition. Add only low-amplitude motion that fits the scene: breathing, a small sway of hair/clothing, environmental particles or waves, and restrained light changes. Explicitly forbid speech, lip movement, transformations, new objects, cuts, unwanted camera motion, and cropping unless requested.
5. **Build the generation prompt in English.** Bind the supplied image as the sole identity/composition reference. Describe the subject, the scene-specific motion, what must remain stable, the camera/framing rules, loop-oriented return to the opening state, and silent audio (the model still emits an audio track; prompt for silence and strip it later). Write negatives inline ("Do not ..."); negative prompts and system instructions are unsupported. Do not repeat tool controls such as duration, ratio, resolution, or `generate_audio` inside the prompt.
6. **Generate once.** Save the prompt to a file and run:
   `python3 scripts/generate_video_gemini.py --image <prepared.png> --prompt-file <prompt.txt> --output <raw.mp4> --model gemini-omni-1.2-flash --duration 10 --aspect-ratio 9:16 --resolution 720p`
   Generation is billed per second by Google; run it once. If the backend reports quota, billing, safety-filter, or auth errors, report the exact message and do not retry in the same turn. If the user later confirms quota restoration or changes the prompt, run again.
7. **Normalize the result.** The generator may return a different frame rate or an unintended audio stream. Run `scripts/finalize_animation.py` to produce the requested final fps, exact duration, silent output, and review frames. Do not claim exact timing until `ffprobe` confirms it.
8. **Verify.** Inspect the final `ffprobe` result for duration, dimensions, fps, frame count, codec, and audio streams. Review start, middle, and end frames. Check identity, framing, anatomy, motion stability, and whether the endpoint is close enough to call the result loop-oriented. Never call it seamless unless the join and endpoints were actually checked.
9. **Deliver.** Link only the final MP4 once. State actual duration, resolution, fps, audio state, and any material artifact or loop caveat. Do not deliver intermediate references or raw generator outputs unless requested.

## Prompt pattern

Use this adaptable structure:

> Use the attached artwork as the sole visual identity and composition reference. Preserve the exact [style/face/hair/expression/body/clothing/props/background]. Create one continuous restrained shot: [breathing/action], [secondary subject motion], and [scene/environment motion]. Keep [face/eyes/mouth/hands/anatomy/costume/key prop] stable; no talking, lip-sync, transformation, new objects, cuts, zoom, pan, rotation, or crop. Preserve the original framing and palette. Make the motion smooth and loop-oriented, returning close to the opening pose and lighting. Silent video with no dialogue, music, or sound effects.

Adapt the scene motion: underwater scenes can use bubbles, caustics, hair and cloth currents; beaches can use waves, clouds, breeze, and sunlight; dramatic warrior scenes can use smoke, cloak motion, and a restrained weapon glow.

## Failure handling

- **Reference ratio mismatch:** prepare a new exact-ratio reference; do not pass the original mismatched image to the tool.
- **Generation quota/credits failure:** report the backend message; do not fabricate a file or retry immediately.
- **Generated fps differs from requested fps:** normalize with `finalize_animation.py` and verify.
- **Unwanted audio:** remove it; deliver silent output when silence was requested.
- **Material identity or framing miss:** retry only when the failure is material and the active tool/account allows another generation; otherwise disclose the limitation.

## Helper scripts

- `scripts/prepare_portrait_reference.py`: create an exact 9:16 RGB reference while preserving the full artwork with controlled padding.
- `scripts/generate_video_gemini.py`: call Gemini Omni Flash (Gemini API) with the prepared image + prompt and save the raw MP4.
- `scripts/finalize_animation.py`: convert a generated MP4 to exact duration/fps, optionally remove audio, extract start/middle/end frames, and print verified media metadata.

---
name: blender-blast-review
description: "Review rendered frames and videos objectively — inspect frame spreads before encoding, measure motion with ffmpeg PSNR, and have GLM-5V-Turbo watch the final video. Catches blackouts, static animations, blown-out surfaces, and projection errors that thumbnail eyeballing misses."
version: 1.0.0
---
Review render output for world `$0` before it ships.

## Why This Skill Exists

Two failure modes cost real sessions:

1. **Trusting downscaled thumbnails.** Reading a full frame into context downsamples it — subtle water motion across 60 frames was declared "completely static" when it was actually animating (PSNR proved 42–47 dB frame-to-frame change). Never conclude "no motion" or "identical frames" from thumbnail comparison.
2. **Encoding before inspecting.** A 300-frame sequence was rendered with a mis-calibrated fisheye camera (~40° FOV instead of 180°) and only caught after encoding and review. Frames must pass inspection BEFORE ffmpeg runs.

## Step 1 — Frame Spread Inspection (before any encode)

Pick 5+ frames spread across the sequence (first, ~25%, ~50%, ~75%, last). Check:

- No black/blank frames (classic cause: camera submerged under Ocean-modifier wave crests — see `.claude/rules/blender.md §16`)
- Correct projection (VR180 fisheye = circular image with black corners; a full rectangular frame means the fisheye sensor math is wrong — see `§17`)
- Stereo SBS offset present between eye halves
- No blown-out pure-white surfaces (water Fresnel problem — see `§16`)
- Scene content consistent across the spread

**Caveat — vision_analyze false negatives for water and surfaces.** `vision_analyze` on individual still frames can report "no visible water" even when water is clearly present and animating in the video. This happened on a VR180 fisheye render where the vision model described terrain, sky, and objects but missed the water surface entirely in all three frame-spread frames — the user confirmed water was clearly visible and animated upon watching the encoded video. Use `vision_analyze` to check projection geometry (circular fisheye, black corners, SBS parallax) and obvious failures (blackouts, blown-out whites), but NOT to confirm or deny the presence of specific scene elements like water surfaces. The PSNR motion check (Step 2) and user review are the authorities on whether water is present and animating.

For subtle detail, crop at native resolution instead of reading whole frames:

```bash
ffmpeg -i frame_0150.png -vf "crop=400:400:800:600" /tmp/crop_0150.png
```

## Step 2 — Objective Motion Check (ffmpeg PSNR)

Never eyeball motion. Measure it:

```bash
# PSNR between two frames: "inf" = pixel-identical, finite dB = real change.
# Adjacent frames differing slightly (~45-50 dB) and far-apart frames differing
# more (~40-45 dB) is the signature of a genuinely animating surface.
ffmpeg -i frame_0001.png -i frame_0002.png -filter_complex psnr -f null - 2>&1 | grep -oP 'average:\K[0-9.inf]+'
ffmpeg -i frame_0001.png -i frame_0150.png -filter_complex psnr -f null - 2>&1 | grep -oP 'average:\K[0-9.inf]+'
```

If `--expect-motion` and all pairs return `inf`: the animation driver is dead (Ocean time driver corrupts on restart — `.claude/rules/blender.md §10`).

## Step 3 — Encode Sanity (after encode)

```bash
ffprobe -v quiet -print_format json -show_streams -show_format <video.mp4>
```

- **fps must match the Blender scene fps** (`scene.render.fps`). A 30fps scene encoded at 24fps shipped once; check every time.
- **Suspiciously small file = content symptom, not compression win.** CRF allocates bits by complexity; a 4K clip at <5 Mbps means large flat/featureless zones (e.g. blown-out white water), not codec magic. Investigate the render, not the encoder.

## Step 4 — AI Video Review (GLM-5V-Turbo watches the clip)

Claude cannot watch video and cannot judge subtle motion from stills. GLM-5V-Turbo ingests video natively via OpenRouter:

```bash
npm run review-video -- <video.mp4>
# or with a custom question:
node .claude/scripts/video-review/glm-video-review.mjs <video.mp4> --prompt "Does the water surface motion look natural?"
```

Requires `OPENROUTER_API_KEY` in `.env`. Cost ≈ $0.006 per short clip, ~25s.

**Invocation shape is load-bearing** — model `z-ai/glm-5v-turbo` (NOT `glm-5.2`), base64 data-URL inlining (a file path string is unreadable to the provider), non-streaming (streaming masks upstream errors as "empty stream with no finish_reason"). The script encodes all of this; don't hand-roll the call.

**Caveat — frame-sampling is a coin flip for subtle motion.** The provider samples a handful of frames per clip; whether it catches low-amplitude displacement depends on which frames it grabs. Verified on the same 2.5s water clip: one run reported "constant, fluid motion" (accurate), a later run confidently reported "not animating." When it catches motion the description is consistent and accurate; when it misses, it does NOT hedge — it asserts stillness.

Division of labor is therefore fixed: **PSNR (Step 2) is the arbiter of whether motion exists; GLM is the judge of whether it reads right visually.** Never let a GLM "no animation" verdict override a finite-dB PSNR result, and never skip PSNR because GLM said it moves.

**Caveat — GLM false negative on stereo parallax.** GLM-5V-Turbo can confidently report "zero parallax" or "identical left and right eyes" on a VR180 SBS video even when the stereo offset is correct and present. This was verified on a render with 63mm IPD where PSNR between left and right eye halves measured 31.03 dB (clearly finite = real parallax), yet GLM asserted "no discernible horizontal translation." The frame-sampling limitation applies to stereo geometry too, not just motion. To verify stereo offset objectively, crop the left and right halves of a single frame and PSNR them:

```bash
ffmpeg -i frame_0450.png -vf "crop=2048:2048:0:0" /tmp/left_eye.png -y
ffmpeg -i frame_0450.png -vf "crop=2048:2048:2048:0" /tmp/right_eye.png -y
ffmpeg -i /tmp/left_eye.png -i /tmp/right_eye.png -filter_complex psnr -f null - 2>&1 | grep -oP 'average:\K[0-9.inf]+'
# inf = identical eyes (zero parallax — broken stereo)
# finite dB (e.g. 31 dB) = real stereo offset present (correct)
```

A typical correct VR180 SBS render with 63mm IPD will show 25–35 dB between eye halves. `inf` means the eyes are pixel-identical and the stereo pipeline is broken.

## Step 5 — Comparative Video Review (GLM-5V-Turbo, two-video)

When comparing a render against reference footage, send both videos to GLM-5V-Turbo in a single request and ask it to compare specific elements (water, trees, terrain). The script handles base64 inlining of both files:

```bash
npx tsx scripts/compare_videos_glm.ts <reference.mp4> <render.mp4> [custom prompt]
```

The default prompt asks for a water/trees/terrain comparison between reference footage and a Blender VR180 render. Override with a 4th argument. Requires `OPENROUTER_API_KEY`. Cost ≈ $0.01 per comparison (video inputs require $1.00+ balance).

**Important:** GLM's frame-sampling limitation (Step 4 caveat) applies here too — it may report "zero motion" or "no water visible" even when PSNR proves otherwise. Use the comparison for qualitative element assessment (color, texture, shape, placement), not for motion detection. PSNR remains the arbiter of whether motion exists.

**Water material false positive on ColorRamp approach:** GLM will report water as "blown-out white" even when a depth-gradient ColorRamp is correctly connected to Base Color. This is because Fresnel reflection at grazing angles dominates the surface appearance, overwhelming the transmitted Base Color. The ColorRamp IS visible in the pixels (vision_analyze confirms it), but GLM's frame sampling catches the bright specular highlights as "white." This is not a GLM error — it's a real visual problem that the volume absorption approach (cube water with Volume Absorption node) is needed to fix. See `blender-blast-render/references/iter1-water-material-edits.md` for the full analysis.

**Payload size limit — compress the reference, never the render:** Large reference videos (8+ MB) cause the OpenRouter SDK to fail with `SyntaxError: Unexpected end of JSON input`. Fix: compress the *reference* video before sending — scale to 640px wide, trim to 2s, CRF 28 (8.5 MB → 248 KB). The render video must NEVER be compressed or downscaled.

**Clip extraction for GLM comparison (both videos must be small):** For a full 900-frame render (100+ MB) and a full reference video (8+ MB), both are too large for base64 inlining. Extract 5s clips from the middle of each video at reduced resolution:

```bash
# Render clip: 5s from middle, scaled to 1024x512
ffmpeg -y -i <render_full.mp4> -ss 12 -t 5 -vf "scale=1024:512" \
  -c:v libx265 -preset fast -crf 30 -tag:v hvc1 -pix_fmt yuv420p -an \
  /tmp/glm_render_clip.mp4

# Reference clip: 5s from middle, scaled to 1024x512
ffmpeg -y -i <reference_full.mp4> -ss 10 -t 5 -vf "scale=1024:512" \
  -c:v libx265 -preset fast -crf 30 -tag:v hvc1 -pix_fmt yuv420p -an \
  /tmp/glm_reference_clip.mp4

# Run comparison
npx tsx scripts/compare_videos_glm.ts /tmp/glm_reference_clip.mp4 /tmp/glm_render_clip.mp4
```

Typical clip sizes: render 200–400 KB, reference 200–500 KB. Well within the base64 payload limit. The 5s duration is enough for GLM to sample frames and assess visual quality of water/trees/terrain. Use the same time offset for both clips so they show comparable content.

**Alternative without the SDK:** The `video_analyze` tool (built into Hermes) goes through the same OpenRouter GLM-5V-Turbo provider. Call it twice — once per video — with element-specific questions, then compare the two text outputs manually. This avoids the SDK dependency but doesn't get a single side-by-side comparison from the model.

## Delivery Verification

Before reporting results to the user, confirm that any `MEDIA:` attachment you sent actually landed in the Discord channel. A false "uploaded above ✅" claim when no file appeared is a trust failure. See `blender-blast-render` → "Post-Render Delivery Order" for the full pitfall and verification steps.

## Report

- Frame spread verdict (pass/fail + which failure)
- PSNR motion table (adjacent + far pairs)
- ffprobe summary (codec, fps, resolution, bitrate) + fps-matches-scene confirmation
- GLM review text verbatim
- For comparisons: side-by-side element analysis (water, trees, terrain)
- GO / NO-GO for delivery

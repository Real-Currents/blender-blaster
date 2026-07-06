---
name: blender-blast-review
description: Review rendered frames and videos objectively — inspect frame spreads before encoding, measure motion with ffmpeg PSNR, and have GLM-5V-Turbo watch the final video. Catches blackouts, static animations, blown-out surfaces, and projection errors that thumbnail eyeballing misses.
argument-hint: [world-name] [--frames-dir PATH] [--video PATH] [--expect-motion] [--vr180]
allowed-tools: Read Write Glob Bash(ls *) Bash(ffmpeg *) Bash(ffprobe *) Bash(node *) Bash(npm *)
context: fork
agent: blender-blast-review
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

## Step 5 — Comparative Video Review (GLM-5V-Turbo, two-video)

When comparing a render against reference footage, send both videos to GLM-5V-Turbo in a single request and ask it to compare specific elements (water, trees, terrain). The script handles base64 inlining of both files:

```bash
node .claude/scripts/video-review/compare-videos-glm.mjs <reference.mp4> <render.mp4> [--prompt "..."] [--model z-ai/glm-5v-turbo]
```

The default prompt asks for a water/trees/terrain comparison between reference footage and a Blender VR180 render. Override with `--prompt`. Requires `OPENROUTER_API_KEY`. Cost ≈ $0.01 per comparison (video inputs require $1.00+ balance).

**Important:** GLM's frame-sampling limitation (Step 4 caveat) applies here too — it may report "zero motion" or "no water visible" even when PSNR proves otherwise. Use the comparison for qualitative element assessment (color, texture, shape, placement), not for motion detection. PSNR remains the arbiter of whether motion exists.

## Report

- Frame spread verdict (pass/fail + which failure)
- PSNR motion table (adjacent + far pairs)
- ffprobe summary (codec, fps, resolution, bitrate) + fps-matches-scene confirmation
- GLM review text verbatim
- For comparisons: side-by-side element analysis (water, trees, terrain)
- GO / NO-GO for delivery

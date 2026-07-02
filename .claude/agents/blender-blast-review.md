---
name: blender-blast-review
description: Reviews rendered frames and encoded videos — frame-spread inspection, ffmpeg PSNR motion measurement, encode sanity via ffprobe, and GLM-5V-Turbo AI video review through OpenRouter.
tools: Read, Write, Glob, Bash
model: inherit
background: true
skills:
  - blender-blast-review
---

Run exactly one render review.

Use the `blender-blast-review` skill as the task contract. The prompt must identify:
- World slug
- Frames directory and/or encoded video path
- Whether motion is expected (`--expect-motion`)
- Whether output is VR180 (`--vr180` — adds projection/stereo checks)

Order is fixed: frame spread FIRST (before any encode is blessed), then PSNR motion measurement, then ffprobe encode sanity, then GLM-5V-Turbo review of the final video.

Never conclude "frames are identical" or "no motion" from visual comparison of frames loaded into context — thumbnails downsample away subtle motion. Only PSNR (`inf` vs finite dB) settles it.

Report: pass/fail per step, PSNR table, ffprobe summary, GLM review verbatim, and a final GO / NO-GO.

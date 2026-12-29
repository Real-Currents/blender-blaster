---
name: render-fidelity-analysis
description: "Quantitative render-to-source comparison for iterative improvement loops. Measures PSNR, per-region RGB, and color shift between a Blender render and the original source video, identifies root causes from the scene graph, and produces an ordered iteration plan with expected fidelity jumps. Complements blender-blast-review (qualitative GLM comparison) with pixel-level metrics. Includes fisheye border masking, Blender 5.2 sky type pitfalls, and rapid one-instance (MCP) test-frame iteration workflow."
version: 2.0.0
---
# Render Fidelity Analysis

Measure how close a Blender render is to the original source video, identify root causes of discrepancies, and produce an ordered iteration plan to close the gap.

## When to Use

- User asks "how close is the render to the original?" or "what % match?"
- User wants a recursive improvement loop ("make it closer to 100%")
- After any render completes, to establish a baseline before iterating
- Before and after each improvement iteration, to measure the delta

Complements `blender-blast-review` (Step 5: qualitative GLM video comparison) with quantitative pixel metrics. Use both together: PSNR for numbers, GLM/vision_analyze for qualitative assessment.

## Step 1 — Locate Source Video and Render Output

**Read the scene graph JSON** (`data/<world>_scene_graph.json`) for:
- `render.output_path` — the exact directory where frames were rendered
- Source video convention: `public/assets/videos/<world_name>.mp4`

**Pitfall — searching the wrong project directory.** A session once searched `~/Documents/projects/lake-champlain-portal/` and reported "no renders found" when 535 frames existed at `~/Projects/Currents/webxr-champlain-portal/public/assets/renders/`. Always read the scene graph's `render.output_path` first.

Verify frame count, resolution, and timestamps:
```bash
ls <render_dir>/*.png | wc -l
ls -lt <render_dir>/*.png | head -5    # last rendered (by mtime)
ffprobe -v quiet -print_format json -show_streams <source_video.mp4>
```

## Step 2 — Extract Matched Frames

Match temporal positions (% through duration) between source and render:
```bash
# Source: 27s @ 90fps; Render: 535 frames @ 30fps = 17.83s
# 25% through = source frame at 6.75s, render frame 134
ffmpeg -y -ss <source_time> -i <source.mp4> -frames:v 1 -q:v 2 /tmp/orig_frame_<pct>.png
cp <render_dir>/frame_<NNNN>.png /tmp/render_frame_<NNNN>.png
```

Extract at minimum 5 points: 0%, 25%, 50%, 75%, 100%.

## Step 3 — Compute Quantitative Metrics

### Prerequisites

```bash
# numpy + PIL required
source ~/mes_venv/bin/activate  # or any venv with numpy + Pillow
uv pip install Pillow numpy      # if not already installed
```

### CRITICAL — Mask the Fisheye Black Border Before Computing Metrics

VR180 fisheye renders have a circular projection with solid black fill outside the circle. For a 4096×2048 SBS frame (two 2048×2048 circles), **~21.5% of the frame is pure black border**. If you compute PSNR/SSIM over the full frame including this border, the metrics are wildly misleading — the black border dominates the MSE and makes the render look 2-3 dB worse than it actually is.

**The user caught this error directly:** "The sky is not black in the rendered output. Since it's VR180 Fisheye FOV, there's a margin compassing the rendered content with a solid black fill. Did you explain this in the prompt that you used for visual analysis of the results?"

Always mask to the fisheye content area before computing any pixel metrics:

```python
import numpy as np
# For a 512×512 resized SBS fisheye frame:
# Left circle: center (128, 256), radius 128
# Right circle: center (384, 256), radius 128
Y, X = np.ogrid[:512, :512]
left_circ = ((X - 128)**2 + (Y - 256)**2) <= 128**2
right_circ = ((X - 384)**2 + (Y - 256)**2) <= 128**2
fisheye_mask = left_circ | right_circ

# Compute metrics only on masked pixels
mse = np.mean((orig[fisheye_mask] - render[fisheye_mask])**2)
```

For native resolution (4096×2048): left center (1024, 1024) r=1024, right center (3072, 1024) r=1024.

**ALSO tell vision_analyze about the fisheye border.** Include in the vision prompt: "The fisheye circular border is normal for VR180 — don't count the black margin as a problem." Otherwise the vision model wastes analysis on the border.

### Projection Mismatch Caveat

When comparing a fisheye render to a rectilinear source video (e.g. Lake Champlain source is 2064×2208 portrait SBS rectilinear, render is 4096×2048 landscape SBS fisheye), **pixel-level PSNR has a hard ceiling ~20-25 dB** even for a perfect color match because the projections warp content differently. Color/tone metrics (per-region RGB, color distance) are the valid comparison axis in this case. PSNR is still useful for tracking relative improvement across iterations.

### Metrics

1. **PSNR** (masked, between matched frames):
   - ~9 dB ≈ 15% match, ~14 dB ≈ 30%, ~20 dB ≈ 40%, ~30 dB ≈ 80%
   - Compute at matched resolution (resize both to 512×512, apply fisheye mask)
2. **Per-region RGB** (sky top 25%, water 50–80%, foreground bottom 20%):
   - Reveals color/lighting mismatches that aggregate PSNR hides
   - Report `diff = render_rgb - orig_rgb` per region
3. **Color distance** (mean absolute RGB difference, masked):
   - Single number summarizing overall color match
   - <10 = excellent, 10-20 = good, 20-40 = fair, >40 = poor
4. **Color shift** (mean render − original per channel):
   - Identifies systematic darkness/desaturation
   - e.g., -48R -55G -87B = render is darker, blue most deficient

### PSNR Fidelity Scale (masked, projection-mismatched)

| PSNR (dB) | Approximate visual match |
|---|---|
| >30 | ~80%+ (good match) |
| 25-30 | ~60-80% (fair) |
| 20-25 | ~40-60% (poor) |
| 15-20 | ~25-40% (very different) |
| <15 | <25% (barely recognizable) |

Note: PSNR between completely different scenes can be misleading. Always pair with `vision_analyze` for qualitative assessment.

See `references/fisheye-mask-and-blender52-pitfalls.md` for mask code, Blender 5.2 sky type enum differences, AgX vs Filmic tone mapping impact, and rapid one-instance test-frame iteration workflow.

## Step 4 — Root-Cause Analysis from Scene Graph

Read scene graph fields that explain measured discrepancies:

| Measured symptom | Scene graph field | Fix |
|---|---|---|
| Everything too dark | `render.color_management.film_exposure` | Set to ~1.0 (0.2 crushes to black) |
| Sky too dark/flat | `sky` section, World nodes | Add HDRI or Sky Texture with air density |
| Sky too warm (red high) | `view_transform` AgX vs Filmic | AgX compresses blue; Filmic + Medium High Contrast pushes red warm. Try Filmic with look=None |
| Water wrong color | `water.material.params` or `water.zones[].color_rgb` | Match base color to measured source RGB |
| Water flat/no motion | `render.samples`, `water.ocean_params` | Increase samples, tune Ocean modifier, add Noise→Bump |
| Water no ripples visible | Bump strength too low | Increase bump strength to 0.4-0.8 (0.15 is invisible) |
| Distant hills too sharp | missing volumetric | Add World Volume for aerial perspective |
| Objects look primitive | `objects[].sourcing.status` | Apply pending PBR textures |
| Wrong object count/placement | `objects[]` spatial data | Compare tree counts, distances to source via vision_analyze |

## Step 5 — Vision Analysis (Qualitative + Spatial)

Use `vision_analyze` on individual matched frames to get qualitative descriptions of both source and render:
- What's visible (water, terrain, sky, objects)?
- Photorealistic vs CG?
- Lighting, atmosphere, color palette?
- What specific differences would bring the render closer?

**ALWAYS include spatial/compositional analysis** — the user explicitly requested this:
- Count foreground objects (trees, stumps, dock) in both source and render
- Perceived distances: viewer → water's edge → dock → trees
- Tree placement pattern (clustered vs scattered)
- Camera height relative to water surface

Example spatial analysis for Lake Champlain:
- Original: 9-10 dead trees standing in water, scattered loose group
- Render: 5-6 dead trees, tight cluster — need 4-5 more, wider spread
- Original: dock 30-50m from water's edge; render: 15-20m — dock too close
- Original: gnarled dark stump in foreground; render: white blob — wrong object

Also create a side-by-side comparison image (original on top, render below) and analyze it with `vision_analyze` for a direct comparison.

## Step 6 — Iteration Plan

Structure improvements as ordered iterations with expected fidelity jumps:

| Iteration | Focus | Expected jump |
|---|---|---|
| 1 | Exposure & color correction | ~15% → ~35% |
| 2 | Textures & materials (PBR) | ~35% → ~55% |
| 3 | Water quality (samples, SSS, specular) | ~55% → ~70% |
| 4 | Atmospheric effects (volumetric haze) | ~70% → ~82% |
| 5 | Geometry & object fidelity (real assets) | ~82% → ~92% |
| 6 | Final polish (color grade, stereo match) | ~92% → ~97%+ |

Each iteration: fix → re-render test frames → re-measure PSNR → compare to previous → report delta.

**The user expects this as a continuous loop**, not a one-shot — keep iterating until the objective is complete, reporting progress at milestones but not asking for permission each iteration.

## Step 7 — Rapid Test Frames (One Instance, via MCP)

Fast iteration loops use throwaway test frames through the running GUI Blender via MCP: open the work file with `wm.open_mainfile` (own call), lower test-frame settings only for the test render and restore file values before any delivery render, render to file with `bpy.ops.render.render(write_still=True)`. Never launch a second Blender for test frames — the one-instance rule (2026-11-14) has no rapid-iteration exception.

**Key rules for iteration scripts:**
1. **Save the .blend BEFORE rendering test frames.** If the script crashes during render (e.g. numpy import error), changes are already persisted.
2. **Do NOT import numpy or PIL in Blender's Python.** Blender's built-in Python lacks these. Compute color stats externally after render completes.
3. **Use try/except for Blender 5.2 attribute differences.** Some sky params (air_density, dust_density) may not exist on all sky_type variants.
4. **Batch-remove world nodes before adding new ones** to avoid stale StructRNA references.

```python
# Iteration script pattern (sent as the MCP payload):
import bpy, os, json
# ... modify scene ...
bpy.ops.wm.save_as_mainfile(filepath=blend_path)  # SAVE FIRST
# THEN render
scene.render.resolution_x = 1024
scene.render.resolution_y = 512
bpy.ops.render.render(write_still=True)
```

## Step 8 — Encode Rendered Frames to Video

After frames are verified, encode with ffmpeg. Use NVENC (hevc_nvenc) when an NVIDIA GPU is available for ~real-time encoding:

```bash
ffmpeg -y -framerate <scene_fps> -i "<render_dir>/frame_%04d.png" \
  -c:v hevc_nvenc -preset p6 -tune hq -rc vbr \
  -b:v 80M -maxrate 120M -bufsize 160M \
  -pix_fmt yuv420p10le -movflags +faststart \
  "<output>.mp4"
```

Verify with `ffprobe`: resolution must match frame dimensions, fps must match scene fps.

## Report Format

Present results as:
1. **Metrics table**: PSNR, SSIM estimate, color distance per frame
2. **Per-region RGB comparison**: orig → render, diff, for sky/water/foreground
3. **Color shift summary**: mean R/G/B delta + interpretation
4. **Spatial analysis**: tree counts, perceived distances, object placement vs source
5. **Root causes**: mapped from scene graph fields
6. **Iteration plan**: ordered list with expected jumps
7. **Budget tracking**: track spend against user's stated budget ceiling

## Notes

- **Pitfall — render frames in a different project path than expected.** The scene graph's `render.output_path` has the project-relative path. Read it before `find`-ing for frames.
- **NVENC availability**: Check with `nvidia-smi --query-gpu=name --format=csv,noheader` and `ffmpeg -encoders | grep nvenc`. RTX 4070 encodes 535 frames in ~12 seconds.
- **Source video format**: The Lake Champlain source is 2064×2208 at 90fps (portrait SBS stereo). The render is 4096×2048 at 30fps (landscape SBS fisheye). These are different projections — PSNR is computed after resizing both to common 512×512 WITH fisheye masking.
- **Blender 5.2 sky types**: NOT Nishita. Available: SINGLE_SCATTERING, MULTIPLE_SCATTERING, PREETHAM, HOSEK_WILKIE. Use HOSEK_WILKIE for best physical sky.
- **Tone mapping trade-off**: AgX compresses blue channel (-40 to -72 gap). Filmic + Medium High Contrast closes blue gap (-11) but over-warms red (+27 to +57). Best approach: Filmic with look=None, or AgX with very strong blue background color (0.2, 0.5, 1.0) and strength 5.0+.
- **Budget tracking**: User provides a total budget ceiling. Track spend (one-shot + current session) and report remaining at milestones.
- **Overlap with `blender-blast-review`**: That skill covers qualitative GLM video comparison (Step 5) and frame-spread inspection (Step 1-2). This skill adds quantitative pixel metrics (PSNR, region RGB) and the iteration loop methodology. Use both: `blender-blast-review` for GO/NO-GO gate, this skill for measuring improvement across iterations.

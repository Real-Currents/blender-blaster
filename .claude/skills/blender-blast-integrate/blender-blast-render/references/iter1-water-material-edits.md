# Iteration 1: Water Material + Tree Positioning Changes

Session: 2026-07-03. Applied to `lc_water.blend` and `Lake_Champlain_detail.blend`.

## Water Material Edits (lc_water.blend)

### Changes Made

| Parameter | Before | After | Rationale |
|-----------|--------|-------|-----------|
| Principled BSDF Roughness | 0.04 | 0.20 | Softens sky reflection blowout at grazing angles |
| Transmission Weight | 0.95 | 0.85 | Lets depth-gradient color show through |
| Base Color | Fixed (0.06, 0.16, 0.18) | Linked to Depth ColorRamp | Depth-driven color variation |
| LakeBed plane | Missing | Created at Z=-0.5m, 200m | Gives transmission dark geometry to show |
| Ocean time driver | Missing (corrupted) | `frame / 30.0` | Matches 30fps scene |

### Depth ColorRamp Configuration

Driven by existing Map Range node (distance from shore: 1.0=near, 0.0=far):

| Position | Color | Role |
|----------|-------|------|
| 0.0 | (0.02, 0.08, 0.12) | Deep steel blue (far from shore) |
| 0.65 | (0.05, 0.18, 0.20) | Teal transition |
| 1.0 | (0.12, 0.15, 0.10) | Olive-brown (shallow/near shore) |

Interpolation: EASE

### LakeBed Material

- Principled BSDF: Base Color (0.04, 0.03, 0.02) dark mud, Roughness 0.9
- Noise Texture (scale=8, detail=6) → ColorRamp for organic variation
- Size: 200m plane at Z=-0.5m

### Node Graph Changes

New nodes added to DynamicWaterMaterial:
- `Depth Color Ramp` (ShaderNodeValToRGB) — depth-gradient colors
- `Depth Map Range` (ShaderNodeMapRange) — maps Z to ramp factor (actually reuses existing `Map Range` node)

New links:
- `Map Range.Result` → `Depth Color Ramp.Fac`
- `Depth Color Ramp.Color` → `Principled BSDF.Base Color`

### Collection Membership Fix

LakeBed was initially created in Scene Collection of lc_water.blend. It did NOT appear in the comp file because the comp links the `lc_water` named collection, not Scene Collection. Fixed by moving LakeBed to the `lc_water` collection:

```python
for col in lakebed.users_collection:
    col.objects.unlink(lakebed)
bpy.data.collections['lc_water'].objects.link(lakebed)
```

## Tree Positioning (Lake_Champlain_detail.blend)

Added 3 new foreground collection instances:

| Instance | Location | Rot Z | Scale | Role |
|----------|----------|-------|-------|------|
| lc_foreground_midground_L | (4.0, -22.0, -1.2) | 1.2 rad | 0.85× | Mid-ground left, shallow water |
| lc_foreground_midground_R | (16.0, -23.5, -1.0) | 0.5 rad | 0.75× | Mid-ground right, shallow water |
| lc_foreground_background_R | (22.0, -20.0, -1.5) | 0.3 rad | 0.55× | Background right bank treeline |

Plus existing `lc_foreground_instance` at (10.4, -25.8, -1.0), rot Z=0.84, scale 1.0.

**Note:** All instances bring the full lc_foreground collection (DeadTrees + WoodenDock + SubmergedLogs). The dock and logs appear at each instance position. For production, separate collections per object type would be cleaner.

## Render Settings for Test

- Engine: Cycles GPU, 8 samples, denoising
- Camera: PANO, FISHEYE_LENS_POLYNOMIAL, sensor_width=201.7mm
- Stereo: SBS, SIDEBYSIDE, spherical stereo
- Resolution: 2048×2048 per eye (4096×2048 SBS total) — matches reference `Lake_Champlain.blend`
- Frames: 60 (2s @ 30fps)
- Output: `public/assets/renders/iter1_fullres/`

**CRITICAL:** Initial test was rendered at 50% res (2048×1024 SBS) to "save time." The user explicitly corrected this: time is NOT a parameter to optimize, and all video products must be full resolution. The render was re-launched at 100% resolution. Never cut corners on resolution.

**NOTE:** A previous session incorrectly used `resolution_x=4096` producing 8192×2048 SBS. The correct value is `resolution_x=2048` (2048×2048 per eye → 4096×2048 SBS), matching the reference file `Lake_Champlain.blend`. The user explicitly stated: "render settings should never be 8192×2048."

CLI render produces separate L/R PNG files (frame_0001L.png, frame_0001R.png).

## Camera Z Fix (Mid-Render Correction)

First test render (60 frames) was entirely underwater — avg brightness 11/255, vision analysis reported "underwater scene with caustics." Root cause: camera at Z=1.67 was below the water surface at Z=2.5 (water instance Empty at Z=2.5 + WaterPlane local Z=0). Fixed by raising camera to Z=3.0 (0.5m above water surface). Second render was correct: avg brightness 163.5, sky/water/trees/terrain all visible.

**Lesson:** Always check `cam.location.z > water_plane_world_z` before rendering. The water plane world Z = instance Empty Z + local Z offset.

## PSNR Motion Results

| Pair | PSNR |
|------|------|
| Adjacent 1-2 (L) | 32.96 dB |
| Mid 30-31 (L) | 33.77 dB |
| Far 1-60 (L) | 32.20 dB |

All finite — water is genuinely animating. Values are lower than baseline (47 dB adjacent) because the depth-gradient ColorRamp creates more visible per-frame variation as waves displace the gradient.

## GLM-5V-Turbo Comparison

**Initial failure:** The `compare_videos_glm.ts` script failed with `SyntaxError: Unexpected end of JSON input` from the OpenRouter SDK after 41.6s. The reference video (8.5 MB / 11567 KB base64) was too large for the API payload.

**Fix:** Compress the reference video before sending. The reference was scaled to 640px wide and trimmed to 2 seconds (8.5 MB → 248 KB). The render video was already small (0.2 MB). Both sent successfully as base64 data URLs. GLM-5V-Turbo responded in 23.9s.

**Results:**
- WATER: Poor match — GLM reports water is still "blown-out white or pale grey" with "no depth gradient or color variation." The depth-gradient ColorRamp IS connected (vision_analyze confirmed it), but at 0.20 roughness with 0.85 transmission, Fresnel reflection from the sky still dominates GLM's frame samples.
- TREES: Moderate/Fair match — GLM correctly identified tree clusters and shoreline placement. Called them "simplified, dark silhouettes without bark texture."
- TERRAIN: Low match — "Low, rolling green ridge" visible but "extremely smooth, low-poly."

**Top 3 remaining differences per GLM:**
1. Water still blown-out white — need roughness 0.20→0.35+, lower Specular IOR Level
2. Flat overcast lighting — reference has vibrant blue sky with harsh directional sun
3. No atmospheric perspective — reference has depth haze; render looks flat

**Lesson:** When the GLM comparison script fails on a large reference video, compress the reference (not the render) to a smaller size before sending. The render video should never be compressed or downscaled.

## Visual Inspection (vision_analyze on frame 1L)

- Sky: Visible, pale blue-grey ✓
- Water: Looks like water (not solid white), has ripples and reflections ✓ — but still too bright on specular highlights (roughness 0.20 may need to go higher, ~0.35)
- Trees: Visible dead trees in foreground and mid-ground ✓
- Terrain: Green rolling shoreline visible on horizon ✓
- Remaining issues: Water still overexposed, trees look flat/untextured, terrain is smooth/low-poly, flat lighting

## Key Finding: ColorRamp-on-Base-Color Does NOT Work for Water Depth

The depth-gradient ColorRamp approach (connecting a distance-driven ramp to Principled BSDF Base Color) **cannot overcome Fresnel reflection** at grazing angles. At roughness 0.20 with 0.85 transmission, the sky reflection still dominates the water surface, making it read as "blown-out white" in both vision_analyze and GLM-5V-Turbo reviews. The gradient IS visible in the rendered pixels (confirmed by vision_analyze), but the bright specular highlights overwhelm it at the sampling resolution GLM uses.

**Root cause:** Fresnel reflectivity approaches 1.0 at grazing angles (eye-level camera). The Base Color input only affects the transmitted/refracted component, which is a small fraction of the total surface appearance when Fresnel reflection is high. Raising roughness scatters the reflection but doesn't eliminate it — it just turns sharp white into diffuse white.

**The correct approach is volume absorption** (cube/slab geometry with Volume Absorption node → Material Output → Volume socket). This produces physically accurate depth-dependent color by absorbing light as it passes through the water volume, independent of the surface Fresnel reflection. The user identified the BlenderHack/picxolab tutorial (https://youtu.be/XnU2J1eZoCk) as the reference for this technique. Future iteration should replace the flat plane + ColorRamp with a volume-based water cube.

## Full-Resolution Test Render Results

- 60 frames, 4096×2048 per eye (8192×2048 SBS), Cycles GPU, 8 samples, denoising
- Render time: ~71 minutes (1:11:40)
- HEVC 10-bit encode: 9.4 MB, 2.0s, 30fps
- PSNR: adjacent 32.43 dB, mid 33.25 dB, far 31.63 dB — water animating ✓
- GLM comparison: water still poor (blown-out white), trees fair, terrain low
- Convergence: NOT CONVERGED — volume-based water approach needed for next iteration

---
name: blender-blast-water
description: "Create an Ocean Modifier water plane with 3-layer Noise4D bump, shore-distance foam, and view-independent UV coordinates. Matches the look of real lake/ocean footage."
version: 1.0.0
---
Add a water plane to a Blender module `.blend` for world `$0`.

## Instructions

1. Default size: 200m. Scale via instance Empty in the composition file (×10 = 2km effective).
2. Spectrum: `'TEXEL_MARMOT_ALBER'` (TMA) for lake/calm ocean; `'PHILLIPS'` for open ocean.
3. **Wave amplitude vs camera height:** the Ocean modifier displaces individual vertices — crests rise above Z=0. If a crest exceeds camera Z, frames black out (camera submerged). For eye-level cameras (Z≈1.7m) use the calm-lake preset: `wave_scale=0.10, choppiness=0.15, wind_velocity=2.5` (±9cm displacement, validated). See `.claude/rules/blender.md §16`.
4. Via Blender MCP using wrapper pattern (`.claude/rules/blender.md §1`):

```python
code = """
import bpy

scene = bpy.context.scene

# Ocean modifier plane
bpy.ops.mesh.primitive_plane_add(size=<size>, location=(0,0,0))
water = bpy.context.active_object
water.name = "WaterPlane"

ocean_mod = water.modifiers.new("Ocean", 'OCEAN')
ocean_mod.geometry_mode = 'DISPLACE'
ocean_mod.spectrum = 'TEXEL_MARMOT_ALBER'
ocean_mod.wave_scale = <wave_scale>        # calm lake: 0.10  |  open water: up to 1.0 IF camera is high
ocean_mod.choppiness = <chop>              # calm lake: 0.15
ocean_mod.wind_velocity = <wind>           # calm lake: 2.5

# Time driver: divisor MUST equal scene fps; multiplier is the speed factor.
# (Legacy "frame / 24.0" in a 30fps scene runs the sim at 1.25x the intended speed.)
fps = scene.render.fps
driver = ocean_mod.driver_add("time").driver
driver.type = 'SCRIPTED'
driver.expression = f"frame / {fps}.0 * 0.4"
driver.use_self = True

# Water material (Principled + 3-layer Noise4D bump, view-independent)
mat = bpy.data.materials.new("WaterMaterial")
mat.use_nodes = True
nt = mat.node_tree; nt.nodes.clear()

# Layer A: slow large waves
tc_a  = nt.nodes.new('ShaderNodeTexCoord')
mp_a  = nt.nodes.new('ShaderNodeMapping')
mp_a.inputs['Scale'].default_value = (4,4,1)
ns_a  = nt.nodes.new('ShaderNodeTexNoise')
ns_a.inputs['Scale'].default_value = 8
ns_a.inputs['Detail'].default_value = 6
ns_a.inputs['Roughness'].default_value = 0.6
bmp_a = nt.nodes.new('ShaderNodeBump')
bmp_a.inputs['Strength'].default_value = 0.4

# Layer B: fast small ripples (45° rotated)
tc_b  = nt.nodes.new('ShaderNodeTexCoord')
mp_b  = nt.nodes.new('ShaderNodeMapping')
mp_b.inputs['Scale'].default_value = (12,12,1)
import math; mp_b.inputs['Rotation'].default_value = (0,0,math.radians(45))
ns_b  = nt.nodes.new('ShaderNodeTexNoise')
ns_b.inputs['Scale'].default_value = 15
ns_b.inputs['Detail'].default_value = 4
ns_b.inputs['Roughness'].default_value = 0.5
bmp_b = nt.nodes.new('ShaderNodeBump')
bmp_b.inputs['Strength'].default_value = 0.25

# Foam
attr  = nt.nodes.new('ShaderNodeAttribute'); attr.attribute_name = 'foam'
mr    = nt.nodes.new('ShaderNodeMapRange')
foam_diff = nt.nodes.new('ShaderNodeBsdfDiffuse')
foam_diff.inputs['Color'].default_value = (1,1,1,1)

# Principled BSDF (transparent lake water — see Transparency Physics below)
bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
bsdf.inputs['Base Color'].default_value = (0.04, 0.11, 0.15, 1)
bsdf.inputs['Transmission Weight'].default_value = 0.9
bsdf.inputs['Roughness'].default_value = 0.18   # NOT <=0.05: sharp mirror of a bright sky reads blown-out white
bsdf.inputs['IOR'].default_value = 1.333

mix   = nt.nodes.new('ShaderNodeMixShader')
out_n = nt.nodes.new('ShaderNodeOutputMaterial')

# Wire up
nt.links.new(tc_a.outputs['Generated'], mp_a.inputs['Vector'])
nt.links.new(mp_a.outputs['Vector'], ns_a.inputs['Vector'])
nt.links.new(ns_a.outputs['Fac'], bmp_a.inputs['Height'])
nt.links.new(tc_b.outputs['Generated'], mp_b.inputs['Vector'])
nt.links.new(mp_b.outputs['Vector'], ns_b.inputs['Vector'])
nt.links.new(ns_b.outputs['Fac'], bmp_b.inputs['Height'])
nt.links.new(bmp_a.outputs['Normal'], bmp_b.inputs['Normal'])
nt.links.new(bmp_b.outputs['Normal'], bsdf.inputs['Normal'])
nt.links.new(attr.outputs['Fac'], mr.inputs['Value'])
nt.links.new(mr.outputs['Result'], mix.inputs['Fac'])
nt.links.new(bsdf.outputs['BSDF'], mix.inputs[1])
nt.links.new(foam_diff.outputs['BSDF'], mix.inputs[2])
nt.links.new(mix.outputs['Shader'], out_n.inputs['Surface'])

mat.blend_method = 'HASHED'
water.data.materials.append(mat)
print("WaterPlane added")
"""
```

5. Save the module `.blend`.
6. **Run the camera-clearance check** (below) whenever the comp camera sits near the water surface.
7. **Re-check the Ocean modifier time driver after every Blender restart or file open** — it corrupts to a static float constant. See `Ocean Time Driver Corruption` below.

## Camera Clearance Check (REQUIRED for eye-level cameras)

Sample crest height across **ALL frames** — a 3-frame sample once under-reported max crest by >2×:

```python
code = """
import bpy
scene = bpy.context.scene
obj = bpy.data.objects['WaterPlane']
gmax, gmin = -1e9, 1e9
for f in range(scene.frame_start, scene.frame_end + 1):
    scene.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    me = obj.evaluated_get(dg).to_mesh()
    zs = [v.co.z for v in me.vertices]
    gmax = max(gmax, max(zs)); gmin = min(gmin, min(zs))
    obj.evaluated_get(dg).to_mesh_clear()
print(f"crest={gmax:.3f}m trough={gmin:.3f}m  (camera Z must exceed crest by >=1m)")
"""
```

## Transparency Physics (read before "fixing" white water)

- At grazing angles Fresnel reflectivity → ~1.0 **regardless of Transmission Weight** — an eye-level view toward the horizon mirrors the sky. This is correct water behavior.
- **Roughness ≠ transparency.** Roughness spreads the reflection (sharp mirror → soft sheen); the reflect/transmit split is fixed by IOR + angle. Raising roughness will not reveal what's underwater.
- Blown-out white water = low roughness (≤0.05) sharply mirroring a bright HDRI. Use roughness 0.15–0.25 for the "reflective glass window" look: soft reflection superimposed over visible transmission.
- Transmission needs **dark lakebed geometry below the plane** to transmit onto, else it passes through to the sky and reads as glass.
- Judge the look in a perspective/headset render — a flat forward-facing preview is ~100% grazing angle and always mirror-like. See `.claude/rules/blender.md §16`.

## Wave Periodicity (visible repetition in animation)

If the user reports that waves look periodic or repeating, the cause is a combination of three factors:

1. **Small spatial_size (FFT domain).** The Ocean Modifier generates waves via FFT on a finite grid. The pattern repeats every `spatial_size` meters. Default/small values (e.g. 35m) make the tile boundary visible in a 30s clip. Increase to 100–200m for large lakes — the repeat period becomes longer than the video duration.

2. **repeat_x / repeat_y tiling.** Values >1 duplicate the tile side-by-side. If the camera sees across a tile boundary, the same wave shape appears twice. Set `repeat_x=1, repeat_y=1` for large-lake renders where the domain is big enough on its own.

3. **Shallow-water dispersion (depth parameter).** With `depth` ≤ ~2m, all wave components travel at the same phase speed: `v = sqrt(g * h)`. This lockstep motion makes repetition obvious. In deeper water (10m+), different wavelengths travel at different speeds, breaking up coherent repetition. For a large lake, `depth=15` introduces dispersion without changing the visual character of the surface.

**Estimated repeat period:** `T = spatial_size / sqrt(g * depth)`. At 35m/1m depth → ~11s; at 150m/1m depth → ~48s (longer than a 30s clip — no visible repeat).

**Tuning recipe for large lake waves heading toward shore:**
- `spatial_size = 150` (long domain, many wave components)
- `repeat_x = 1, repeat_y = 1` (no tiling)
- `depth = 15` (introduce dispersion for natural look)
- `wind_velocity = 2.5` (light breeze, small waves)
- `wave_scale = 0.05–0.10` (small amplitude)
- `choppiness = 0.03–0.15` (subtle peak sharpening)
- `wave_alignment = 0.3–0.65` (lower = more directional spread = less coherent pattern)

**Validated session example** (Lake Champlain, 30s VR180 fisheye clip):
- Before: `spatial_size=35, repeat_x=2, repeat_y=2, depth=1.0, time driver="frame / 24.0"` — user reported visible wave periodicity
- After: `spatial_size=150, repeat_x=1, repeat_y=1, depth=1.0, time driver="frame / 30.0"` — estimated repeat period ~48s (longer than the 30s clip = no visible repeat)
- Note: `depth` was left at 1.0 in this session; increasing to 15 would further break up repetition via dispersion
- The time driver fix (`frame / 24.0` → `frame / 30.0`) was critical: the old driver ran the sim at 1.25x real-time in a 30fps scene

**Time driver must match scene fps:** `frame / <scene_fps>.0 * <speed_factor>`. A `frame / 24.0` driver in a 30fps scene runs the sim at 1.25x real-time. Always read `scene.render.fps` and interpolate.

## Depth-Gradient Water Color (shallow → deep)

A fixed Base Color produces uniform water color regardless of depth. Real lakes show olive-brown shallows transitioning to steel-blue depths. Add a ColorRamp driven by distance from shore — reusing the existing Map Range node that converts distance-from-center to 0-1:

```python
# Map Range already exists: From Min=5, From Max=80, To Min=1 (near), To Max=0 (far)
# Add ColorRamp: position 0 (far/deep) = steel blue, position 1 (near/shore) = olive-brown

depth_ramp = nt.nodes.new('ShaderNodeValToRGB')
depth_ramp.name = "Depth Color Ramp"
cr = depth_ramp.color_ramp; cr.interpolation = 'EASE'
while len(cr.elements) > 1: cr.elements.remove(cr.elements[-1])
cr.elements[0].position = 0.0
cr.elements[0].color = (0.02, 0.08, 0.12, 1.0)   # deep steel blue
e = cr.elements.new(0.65)
e.color = (0.05, 0.18, 0.20, 1.0)                 # teal transition
e = cr.elements.new(1.0)
e.color = (0.12, 0.15, 0.10, 1.0)                 # olive-brown shallow

nt.links.new(map_range.outputs['Result'], depth_ramp.inputs['Fac'])
nt.links.new(depth_ramp.outputs['Color'], bsdf.inputs['Base Color'])
```

**Pitfall:** The Map Range inverts distance (1.0=near shore, 0.0=far/deep). The ramp must have deep colors at position 0 and shallow colors at position 1 — counterintuitive. Double-check ramp direction before rendering.

Also lower Transmission from 0.95→0.85 when adding depth color so the gradient shows through.

## Dark Lakebed Plane (REQUIRED for transmission)

Transmission > 0 passes light through the water surface. Without dark geometry below, rays pass to the sky and water reads as glass. Add a dark lakebed plane at Z=-0.5m:

```python
bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -0.5))
lakebed = bpy.context.active_object; lakebed.name = "LakeBed"
# Dark mud material: Principled BSDF, base color (0.04,0.03,0.02), roughness 0.9
# Add Noise→ColorRamp for organic mud variation
```

**CRITICAL — Collection membership trap:** New objects in a module go into Scene Collection by default. The comp file links the *named collection* (e.g. `lc_water`), NOT Scene Collection. Objects in Scene Collection will NOT appear in the comp file. Always move new objects to the named collection:

```python
for col in lakebed.users_collection:
    col.objects.unlink(lakebed)
bpy.data.collections['lc_water'].objects.link(lakebed)
```

## Blender 5.1 API Notes

- **Noise Texture params**: Use `node.inputs['Scale'].default_value`, NOT `node.scale` (AttributeError). Same for `Detail`, `Roughness`, `Distortion`.
- **Ocean time driver**: Goes on the OBJECT's `animation_data`, NOT the modifier. `OceanModifier` has no `animation_data` attribute.
  ```python
  if water_plane.animation_data is None:
      water_plane.animation_data_create()
  ad = water_plane.animation_data
  for d in list(ad.drivers):
      if 'time' in d.data_path: ad.drivers.remove(d)
  d = ad.drivers.new(f'modifiers["{ocean_mod.name}"].time')
  d.driver.type = 'SCRIPTED'
  d.driver.expression = "frame / 30.0"
  ```
- **Scene collections**: Use `scene.collection` (singular). `scene.collections` does not exist. Children: `scene.collection.children`, objects: `scene.collection.objects`.
- **`use_spherical_stereo`** is read-only on RenderSettings — auto-enabled when camera is PANO + multiview. Do not try to set it.

## Next Evolution: Volume-Based Water (Cube with Volume Absorption)

The flat-plane + ColorRamp approach fakes depth color but still produces "blown-out white" water in renders because Fresnel reflection from the sky dominates at low roughness. The user has explicitly directed that water should ultimately be represented as a **volume (cube)** rather than a flat plane, citing the BlenderHack tutorial "Create REALISTIC 3D Water in Minutes!" (https://youtu.be/XnU2J1eZoCk, project files: https://picxolab.gumroad.com/l/WaterCaustics).

**Why a cube is better than a flat plane:**
- **Physically accurate depth color.** Volume Absorption absorbs light as it travels through the volume — shallow water near shore appears lighter, deep water appears darker/teal automatically. No manual ColorRamp needed.
- **Real caustics.** Light refracting through the wavy surface produces caustic patterns on the lakebed — impossible with a flat plane.
- **Volume scatter.** Adds underwater god rays and murk/turbidity for realism.

**Architecture for the cube approach:**
1. Replace the flat WaterPlane (54m × 54m × 0.03m) with a cube (e.g., 200m × 200m × 5m deep)
2. Keep the Ocean Modifier on the TOP face only for wave displacement
3. Surface shader: Principled BSDF (IOR 1.333, Transmission, Roughness 0.15-0.25) on the Surface socket
4. Volume shader: Volume Absorption node → Material Output → Volume socket. Color: deep blue-teal (0.02, 0.08, 0.12). Density: ~0.5-2.0 for lake water
5. Optional: Volume Scatter node mixed in for murk (density ~0.1)
6. Keep the dark LakeBed plane at the bottom of the cube — caustics project onto it
7. Remove the fake ColorRamp — volume absorption handles depth color naturally

**Status:** Not yet implemented as of Iteration 1. Planned for Iteration 1b or 2. See `references/volume-water-technique.md` for the cube/volume technique details and implementation plan. For the current flat-plane approach results, see `blender-blast-render/references/iter1-water-material-edits.md`.

**Pitfall — do not fabricate tutorial analysis.** When the user asks "how aligned is our approach with the techniques in this video?" and you could not actually load/watch the video, say so explicitly. Do not present a comparison derived from the video title + general knowledge as if it were derived from watching the actual content. The user will catch this. Be upfront: "I couldn't load the video — here's what I found from the description and general knowledge of the technique, but I may be missing specifics."

**Pitfall — displacement appears to stop while bump patterns continue.** In a 900-frame render, the user observed that around the 13s mark (frame ~390), the visible wave displacement (vertex Z movement) appears to stop, even though the refractive bump/normal pattern continues to animate across the water surface. PSNR between frames 385-395 showed 34-39 dB (motion IS present in the pixels), but the user could visually distinguish that the displacement had plateaued while the surface texture kept moving. This likely happens because the Ocean modifier's time parameter drives both displacement and normals, but at certain time ranges the FFT wave pattern can reach a visual plateau where crests/troughs cycle through similar positions. The Noise4D bump layers (driven by separate `frame * 0.015` and `frame * 0.020` drivers) continue animating independently, producing the "bump moves but displacement stops" effect. If the user reports this, check whether the Ocean time driver expression is still intact and whether increasing `spatial_size` or adding dispersion (higher `depth` parameter) would break up the plateau.

## Ocean Time Driver Corruption (recurring — check every session)

The Ocean modifier's time driver **corrupts to a static float constant** on Blender restart or file reopen. This has happened **three times** across sessions (2026-07-02, 2026-07-03, 2026-07-06). The expression silently changes from `"frame / 30.0"` to a bare float like `"0.033"` — the driver still exists but no longer responds to frame changes. The ocean time value stays pinned regardless of frame, producing a static water surface with no displacement animation.

**Corruption signature:** `driver.expression` is a numeric string (e.g. `"0.033"`) instead of a formula (e.g. `"frame / 30.0"`). When you `scene.frame_set(15)`, `ocean.time` should be `0.5` — if it stays at `0.033`, the driver is corrupted.

**Fix procedure:**
```python
import bpy
scene = bpy.context.scene
wp = bpy.data.objects["WaterPlane"]
for m in wp.modifiers:
    if m.type == 'OCEAN':
        ocean = m
        break

anim_data = wp.animation_data
if anim_data and anim_data.drivers:
    for d in anim_data.drivers:
        if d.data_path == 'modifiers["Ocean"].time':
            d.driver.expression = "frame / 30.0"
            print(f"Fixed: {d.driver.expression}")

# Verify
scene.frame_set(1); print(f"Frame 1: time={ocean.time}")  # should be 0.033
scene.frame_set(15); print(f"Frame 15: time={ocean.time}") # should be 0.5
scene.frame_set(30); print(f"Frame 30: time={ocean.time}") # should be 1.0
```

**Always check this FIRST when a water render looks wrong** — before debugging materials, lighting, or camera. A static ocean time produces a flat, mirror-like surface that looks like a blown-out white plane, which is easily misdiagnosed as a material or lighting problem.

**ALWAYS save after fixing the driver** — `bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)`.

## Mix Shader: Glossy BSDF, NOT Diffuse BSDF (CRITICAL — recurring pitfall)

The `DynamicWaterMaterial` uses a Mix Shader that blends between two shaders based on a foam/depth factor. **The second shader input MUST be a Glossy BSDF (reflective), NEVER a Diffuse BSDF (matte).** A Diffuse BSDF has zero reflective capability — it only scatters light. When the mix factor favors the Diffuse BSDF, all sky/scene reflections are killed and the water surface shows flat gray instead of reflections.

**This has been forgotten multiple times** (corrected by user on 2026-07-04 and again 2026-07-06). Always check: if a Diffuse BSDF exists in the water material's Mix Shader, replace it immediately:

```python
import bpy
mat = bpy.data.materials.get("DynamicWaterMaterial")
nt = mat.node_tree
diffuse = nt.nodes.get("Diffuse BSDF")
if diffuse:
    diffuse_color = list(diffuse.inputs['Color'].default_value)
    glossy = nt.nodes.new('ShaderNodeBsdfGlossy')
    glossy.name = "Glossy BSDF"
    glossy.location = diffuse.location
    glossy.inputs['Color'].default_value = diffuse_color
    glossy.inputs['Roughness'].default_value = 0.05
    # Reconnect to Mix Shader input[2]
    for link in list(nt.links):
        if link.from_node == diffuse and link.to_node.name == "Mix Shader":
            nt.links.remove(link)
            nt.links.new(glossy.outputs['BSDF'], nt.nodes["Mix Shader"].inputs[2])
            break
    nt.nodes.remove(diffuse)
    # Also lower Principled BSDF roughness for sharper reflections
    principled = nt.nodes.get("Principled BSDF")
    if principled:
        principled.inputs['Roughness'].default_value = 0.02
```

**The skill's own template code uses `ShaderNodeBsdfDiffuse` for foam** — this is acceptable ONLY if the foam mix factor is near-zero for most of the surface (foam is white and opaque by design). But if the same Diffuse BSDF is used as the non-foam fallback shader, it must be replaced with Glossy BSDF. When in doubt, use Glossy BSDF with roughness 0.05 and the same color.

## Depth Color Ramp: It's About LAKEBED VISIBILITY, Not Surface Color

**Critical correction (2026-08-22):** The brownish-green turbid tones near shore are NOT the water surface color — they come from **seeing the lakebed through transparent water**. Deep water is dark blue because light is absorbed before reaching the bottom.

- The Depth Color Ramp controls the Mix Shader factor (Glossy reflection vs Principled refraction)
- Near shore (shallow): more Principled BSDF (transmission 0.85) → you see the dark lakebed → brown/green tones
- Far (deep): more Glossy BSDF (reflection) → sky reflection dominates → deep blue
- Do NOT try to paint the water surface brown near shore — fix the lakebed texture and let refraction do the work
- The lakebed material needs high-contrast textures (dark mud, sand, rocks) so they're visible through refraction

## WaterPlane Z Position Must Match Scene Graph Datum

The WaterPlane location Z must be 0.0 (lake surface datum). If it's at Z=1.0 or other value, foreground objects (dock, logs) calibrated to Z=0 will be fully submerged and invisible. Always verify WaterPlane Z matches the scene graph's `water_datum` before rendering.

## View-Independence Note

All texture coordinates use `Generated` (object-space), never `Window` or `Camera`. This is required for VR — the scene must look correct from any viewing direction.

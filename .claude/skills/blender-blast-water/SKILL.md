---
name: blender-blast-water
description: Create an Ocean Modifier water plane with 3-layer Noise4D bump, shore-distance foam, and view-independent UV coordinates. Matches the look of real lake/ocean footage.
argument-hint: [world-name] [--size M] [--module-blend PATH] [--spectrum texel|phillips] [--chop FLOAT] [--wave-scale FLOAT]
allowed-tools: Read Write Glob Bash(ls *)
context: fork
agent: blender-blast-water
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
7. Warn user: **re-check the Ocean modifier time driver after every Blender restart** — it may corrupt to a static float. See `.claude/rules/blender.md §10`.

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

## View-Independence Note

All texture coordinates use `Generated` (object-space), never `Window` or `Camera`. This is required for VR — the scene must look correct from any viewing direction.

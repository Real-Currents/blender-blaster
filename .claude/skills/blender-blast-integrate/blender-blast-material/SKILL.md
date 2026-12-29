---
name: blender-blast-material
description: "Apply or tune PBR/procedural shaders — Bryce elevation/slope bands, wet-line, Voronoi grain, or video texture emission. All materials must be view-independent (no screen-space coordinates)."
version: 1.0.0
---
Apply or modify a material on an object in a Blender module `.blend` for world `$0`.

## Presets

### `bryce` — Elevation terrain with heightmap-driven color

**Do NOT use `ShaderNodeNewGeometry.Position` → Z → ColorRamp Fac** for displaced terrain.
World-space Z is in meters (e.g. 589m) — the [0,1] ramp clamps everywhere. See `.claude/rules/blender.md §13`.

The correct approach samples the displacement heightmap PNG via UV — same image the Displace modifier uses, so pixel [0,1] = elevation [z_min, z_max], scale-independent and perfectly aligned.

With a heightmap (`img` already loaded for the Displace modifier):

```python
code = """
import bpy

# img must already be loaded (same image used by Displace modifier)
img = bpy.data.images.get("<heightmap_name>")  # e.g. "lc_terrain.png"
img.colorspace_settings.name = 'Non-Color'

mat = bpy.data.materials.get("TerrainBryce") or bpy.data.materials.new("TerrainBryce")
mat.use_nodes = True; nt = mat.node_tree; nt.nodes.clear()

tc       = nt.nodes.new('ShaderNodeTexCoord')
img_node = nt.nodes.new('ShaderNodeTexImage')
img_node.image = img
sep      = nt.nodes.new('ShaderNodeSeparateColor')
ramp_e   = nt.nodes.new('ShaderNodeValToRGB')
# pixel=0 (low/lake) → deep green;  pixel=1 (high/peaks) → sandy brown
cr = ramp_e.color_ramp
cr.elements[0].position = 0.0;  cr.elements[0].color = (0.02, 0.10, 0.04, 1)
cr.elements[1].position = 1.0;  cr.elements[1].color = (0.45, 0.38, 0.28, 1)
cr.elements.new(0.18).color = (0.08, 0.22, 0.06, 1)   # forest slope mid

# Slope mask using Normal (works correctly at any scale)
geo    = nt.nodes.new('ShaderNodeNewGeometry')
dot    = nt.nodes.new('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'
up_v   = nt.nodes.new('ShaderNodeCombineXYZ'); up_v.inputs['Z'].default_value = 1.0
slope  = nt.nodes.new('ShaderNodeMapRange')
slope.inputs['From Min'].default_value = 0.5
slope.inputs['From Max'].default_value = 0.9
rock_c = nt.nodes.new('ShaderNodeRGB'); rock_c.outputs[0].default_value = (0.3, 0.28, 0.25, 1)
mix_s  = nt.nodes.new('ShaderNodeMixRGB'); mix_s.blend_type = 'MIX'

bsdf   = nt.nodes.new('ShaderNodeBsdfPrincipled')
bsdf.inputs['Roughness'].default_value = 0.85
out_n  = nt.nodes.new('ShaderNodeOutputMaterial')

nt.links.new(tc.outputs['UV'],           img_node.inputs['Vector'])
nt.links.new(img_node.outputs['Color'],  sep.inputs['Color'])
nt.links.new(sep.outputs['Red'],         ramp_e.inputs['Fac'])
nt.links.new(geo.outputs['Normal'],      dot.inputs[0])
nt.links.new(up_v.outputs['Vector'],     dot.inputs[1])
nt.links.new(dot.outputs['Value'],       slope.inputs['Value'])
nt.links.new(slope.outputs['Result'],    mix_s.inputs['Fac'])
nt.links.new(ramp_e.outputs['Color'],    mix_s.inputs['Color1'])
nt.links.new(rock_c.outputs['Color'],    mix_s.inputs['Color2'])
nt.links.new(mix_s.outputs['Color'],     bsdf.inputs['Base Color'])
nt.links.new(bsdf.outputs['BSDF'],      out_n.inputs['Surface'])
print("TerrainBryce applied")
"""
```

**If no heightmap exists** (non-displaced terrain), use Position Z with explicit normalization:

```python
geo = nt.nodes.new('ShaderNodeNewGeometry')
sep = nt.nodes.new('ShaderNodeSeparateXYZ')
mr  = nt.nodes.new('ShaderNodeMapRange')
mr.inputs['From Min'].default_value = <z_min_world>  # actual world-space Z minimum
mr.inputs['From Max'].default_value = <z_max_world>  # actual world-space Z maximum
nt.links.new(geo.outputs['Position'], sep.inputs['Vector'])
nt.links.new(sep.outputs['Z'],        mr.inputs['Value'])
nt.links.new(mr.outputs['Result'],    ramp_e.inputs['Fac'])
```

### `video` — Stereo video left-eye texture (Emission, shadeless)

```python
code = """
import bpy

mat = bpy.data.materials.new("VideoMaterial")
mat.use_nodes = True; nt = mat.node_tree; nt.nodes.clear()

tc   = nt.nodes.new('ShaderNodeTexCoord')
mp   = nt.nodes.new('ShaderNodeMapping')
mp.inputs['Scale'].default_value = (2.0, 1.0, 1.0)   # Scale X=2 → left half of stereo pair
mp.inputs['Location'].default_value = (0.0, 0.0, 0.0)

img_tex = nt.nodes.new('ShaderNodeTexImage')
# Load video: bpy.data.images.load("<video_path>", check_existing=True)
img_tex.image = bpy.data.images.get("<video_filename>")
img_tex.image.source = 'MOVIE'

emit = nt.nodes.new('ShaderNodeEmission')
out_n = nt.nodes.new('ShaderNodeOutputMaterial')
nt.links.new(tc.outputs['UV'], mp.inputs['Vector'])
nt.links.new(mp.outputs['Vector'], img_tex.inputs['Vector'])
nt.links.new(img_tex.outputs['Color'], emit.inputs['Color'])
nt.links.new(emit.outputs['Emission'], out_n.inputs['Surface'])

obj = bpy.data.objects["<plane_name>"]
obj.data.materials.append(mat)
obj.hide_render = True   # VideoPlane renders via compositing, not scene render
print("VideoMaterial applied (shadeless left-eye stereo crop)")
"""
```

## Key Rule

All materials must use `UV`, `Generated`, `Object`, or `World` texture coordinates. **Never** use `Window` or `Camera` coordinates — they break in VR/XR contexts. See `.claude/rules/blender.md §5`.

## Water Material Pitfall: Diffuse BSDF Kills Reflections

**Never use a Diffuse BSDF in a water material's Mix Shader.** A Diffuse BSDF only scatters light — it cannot produce specular reflections of any kind. If a water material mixes Principled BSDF (transmission/reflection) with Diffuse BSDF (for foam/shallow/depth variation), the Diffuse path will produce flat, matte, non-reflective areas where it dominates.

**Fix:** Replace the Diffuse BSDF with a Glossy BSDF (roughness ~0.05). The Glossy BSDF can reflect the HDRI environment while still providing a tinted surface. Also connect the Bump normal chain to the Glossy BSDF's Normal input — without it, reflections look flat and unrealistic.

Also ensure the World node tree has an HDRI environment texture loaded — without an HDRI, even a correctly set up Glossy BSDF has nothing to reflect. See `blender-blast-render/references/water-reflection-fix.md` for the full fix.

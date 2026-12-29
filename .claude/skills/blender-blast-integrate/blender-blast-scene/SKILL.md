---
name: blender-blast-scene
description: "Create or reset a module .blend with Camera at geo anchor, Hosek-Wilkie sky, EEVEE settings, and a Sun light. Call this first on any new world."
version: 1.0.0
---
Initialize a new Blender scene module for world `$0`.

## Instructions

1. Determine the output `.blend` path. Default: `worlds/$0/output/world/$0_scene.blend`.
2. Read `worlds/$0/project.json` for geo anchor (`cam_lon`, `cam_lat`, `water_asl`). Override with `--cam-lon`, `--cam-lat`, `--water-asl` flags.
3. Via Blender MCP (`execute_blender_code`), **always using the wrapper pattern** from `.claude/rules/blender.md §1`:

```python
code = """
import bpy, math

scene = bpy.context.scene
scene.name = "$0_scene"

# EEVEE settings (Blender 5.x)
scene.render.engine = 'BLENDER_EEVEE_NEXT'
scene.eevee.use_raytracing = True
scene.eevee.ray_tracing_options.resolution_scale = '1'
scene.eevee.ray_tracing_options.screen_trace_quality = 0.75
scene.eevee.use_overscan = True
scene.eevee.overscan_size = 10.0
scene.eevee.taa_render_samples = 64

# World (Hosek-Wilkie sky)
world = bpy.data.worlds.new("$0_world")
world.use_nodes = True
nt = world.node_tree
nt.nodes.clear()
sky = nt.nodes.new('ShaderNodeTexSky')
sky.sky_type = 'HOSEK_WILKIE'
sky.sun_intensity = 1.5
sky.turbidity = 2.0
bg = nt.nodes.new('ShaderNodeBackground')
bg.inputs['Strength'].default_value = 1.5
out = nt.nodes.new('ShaderNodeOutputWorld')
nt.links.new(sky.outputs['Color'], bg.inputs['Color'])
nt.links.new(bg.outputs['Background'], out.inputs['Surface'])
scene.world = world

# Sun light
sun = bpy.data.lights.new("Sun", 'SUN')
sun.energy = 3.0
sun_ob = bpy.data.objects.new("Sun", sun)
scene.collection.objects.link(sun_ob)
sun_ob.location = (30, -40, 60)
sun_ob.rotation_euler = (math.radians(55), 0, math.radians(220))

# Fill light
fill = bpy.data.lights.new("FillLight", 'AREA')
fill.energy = 1.2
fill.size = 20.0
fill_ob = bpy.data.objects.new("FillLight", fill)
scene.collection.objects.link(fill_ob)
fill_ob.location = (-40, 20, 40)

# Camera (perspective, 50mm, at geo anchor)
cam = bpy.data.cameras.new("Camera")
cam.lens = 50
cam_ob = bpy.data.objects.new("Camera", cam)
scene.collection.objects.link(cam_ob)
scene.camera = cam_ob
# Default look: slightly above water surface, looking slightly up
cam_ob.location = (0, -67.8, 0.17)
cam_ob.rotation_euler = (math.radians(90), 0, math.radians(1.8))

bpy.ops.wm.save_as_mainfile(filepath="<out_blend>")
print("Scene initialized")
"""
```

4. Replace `<out_blend>` with the actual output path.
5. Report: scene name, render engine, sky type, cam location, output path.

## Missing HDRI = Magenta World (CRITICAL — recurring pitfall)

If the World node tree uses a `TEX_ENVIRONMENT` node referencing an HDRI file that doesn't exist on disk, **Blender renders the entire scene magenta/pink**. This is the "missing texture" fallback color. The magenta washes everything — sky, water reflections, terrain — making it look like a color management error when it's actually a missing file.

**Symptoms:** Entire scene is bright magenta/purple. Sky, water, and terrain all have the same pink tint. This is NOT a color management issue — it's a missing file.

**Fix:** Replace the broken `TEX_ENVIRONMENT` node with a `TEX_SKY` (Hosek-Wilkie) node, or fix the HDRI filepath. When iterating on a scene that was set up by another agent, ALWAYS check the world node tree for missing HDRI references before rendering.

```python
# Check for missing HDRI
import bpy
world = bpy.context.scene.world
if world and world.use_nodes:
    for node in world.node_tree.nodes:
        if node.type == 'TEX_ENVIRONMENT' and node.image:
            import os
            filepath = bpy.path.abspath(node.image.filepath)
            if not os.path.exists(filepath):
                # Replace with Sky Texture
                nodes = world.node_tree.nodes
                links = world.node_tree.links
                sky = nodes.new('ShaderNodeTexSky')
                sky.sky_type = 'HOSEK_WILKIE'
                sky.sun_elevation = 0.785398  # 45°
                bg = nodes.get('Background') or nodes.new('ShaderNodeBackground')
                links.new(sky.outputs['Color'], bg.inputs['Color'])
                links.new(bg.outputs['Background'], 
                          (nodes.get('World Output') or nodes.new('ShaderNodeOutputWorld')).inputs['Surface'])
                nodes.remove(node)  # remove broken HDRI
                print(f"Replaced missing HDRI: {filepath}")
```

## Blender 5.2 Sky Type Pitfall

Blender 5.2 LTS does NOT support `sky_type = 'NISHITA'` (that was added in Blender 4.0+). Available sky types in 5.2 are: `'SINGLE_SCATTERING'`, `'MULTIPLE_SCATTERING'`, `'PREETHAM'`, `'HOSEK_WILKIE'`. Use `'HOSEK_WILKIE'` for best results.

Also: the `air_density` and `dust_density` attributes may not exist on all sky types. Wrap in try/except when setting them.

## Orientation Contract

+Y_world = real-North, +X_world = real-East. Camera rotation changes bearing; terrain never rotates. Water surface = Z=0. See `.claude/rules/blender.md §4`.

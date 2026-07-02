---
name: blender-blast-scene
description: Create or reset a module .blend with Camera at geo anchor, Hosek-Wilkie sky, EEVEE settings, and a Sun light. Call this first on any new world.
argument-hint: [world-name] [--cam-lon LON] [--cam-lat LAT] [--water-asl M] [--out-blend PATH]
allowed-tools: Read Write Glob Bash(ls *) Bash(node *) Bash(python3 *)
context: fork
agent: blender-blast-scene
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

## Orientation Contract

+Y_world = real-North, +X_world = real-East. Camera rotation changes bearing; terrain never rotates. Water surface = Z=0. See `.claude/rules/blender.md §4`.

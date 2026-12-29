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

## Matching Sky and Tone to Footage (learned on Lake Champlain)

Measured on a VR180 fisheye render vs footage; details in `blender-blast-integrate/IMPROVEMENTS.md`:

- **Don't saturate the sky with a HueSat node on the world.** S rises about 0.5 per unit, but it crushes R (139 → 56 at 1.9) and breaks the seam around a video window (top-edge dLum 6 → 24). Change the sky model or HDRI instead (sky type, turbidity/air/dust, HDRI choice and rotation).
- **World strength scales every channel.** Dropping 2.4 → 2.2 fixed sky R but cost G −26 and B −39. A hue/saturation error isn't a brightness error.
- **Exposure doesn't move the seam.** AgX Punchy 1.5 / 1.0 / 0.7 gave the same per-edge seam, because CG and window shift together.
- Pick the active scene deliberately. A comp holding several scenes (e.g. `seq000_first_descent` + `LakeChamplain3D`) renders whichever is active, and the wrong one looked hazy and washed out. Verify `bpy.context.scene.name` and the saved active scene after reopen.

### Iteration 9 measurements (Lake Champlain, 2026-11-16)

- **Hosek-Wilkie ignores `sun_rotation`** (a Nishita property). 0.1 → 1.8/2.6/3.4 rad gave pixel-identical renders. It reads `Sky Texture.sun_direction`.
- **Check that `sun_direction` agrees with the Sun lamp.** It was (0,0,1), a zenith sun, so the sky was uniform horizontally while the footage brightens toward the sun side. Setting it to the lamp's toward-sun vector (−0.5265, 0.6275, 0.5736; az 130°, el 35°) produced the footage's left-to-right gradient. Background strength had to be re-tuned (3.7 → 3.0). Integration 0.753 → 0.755. With the sun disc inside the fisheye frame, frac_blown stayed 0.
- **Separate brightness errors from hue errors.** The CG sky was ~10% dark in all three channels at every row, a pure brightness error. Strength 3.0 → 3.7 brought the top band from 155 to 165 lum (footage 170), integration 0.515 → 0.526, and the seam top edge dLum from 6.0 to 2.2. Contrast the 2.4 → 2.2 cut above, which was a hue error.

### Iteration 10 measurements (Lake Champlain, 2026-11-16)

- **Light linking lets added foreground match the footage's lighting without relighting the scene.** The footage trees are front-lit, but moving the scene Sun behind-right lifted the trees (+0.029) while costing the ridge −0.029 and the water −0.045 (net 0.700 vs 0.755). Instead: a `TreeSun` (az 110°, el 40°, energy = Sun) with `light_linking.receiver_collection` = the tree collection, and the scene Sun's receiver collection = a collection holding the trees as EXCLUDE. Result: 0.770 (+0.015). Azimuth is sensitive: 120° cost −0.012, 135° −0.025; el 25°/55° −0.001/−0.003. This is a compositing cheat. Say so in the report.

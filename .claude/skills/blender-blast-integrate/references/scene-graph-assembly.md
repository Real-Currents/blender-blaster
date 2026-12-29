# Assembling a new Blender scene from a source-of-truth scene graph

**Current execution rules:** use only the running GUI Blender through the visible MCP wrapper. Never launch a headless instance. Check filepath, active scene and unsaved state first, back up the working file, and preserve all user-tuned comp-side transforms. Benchmark iterations edit only their authorised bench arena, not module files.

Session: 2026-10-16, Aquatica seq000. Applies to any project where a JSON scene
graph records camera calibration, module locations, and instance transforms, and
module `.blend` files hold the heavy geometry.

## The pattern

A project that already has a scene should NOT be rebuilt by hand and should NOT be
built by copying a working `.blend`. Instead:

1. **A JSON scene graph is the source of truth** (e.g. `data/lake_champlain_scene_graph.json`).
   It records camera projection polynomials, stereo parameters, world origin, module
   transforms, and material params. The `.blend` is one *materialization* of it.
2. **Module `.blend` files hold the heavy content** (terrain, water, foreground) so
   they stay editable in isolation and can be linked, not copied.
3. **New scenes are assembled** by linking those collections and applying the graph's
   transforms. The build script lives in the repo and is re-runnable.

## Inspecting a module before linking

`bpy.data.libraries.load(path)` (no `link=True`) lists contents without touching the
session:

```python
with bpy.data.libraries.load(path) as (data_from, data_to):
    info["collections"] = list(data_from.collections)
    info["objects"]    = list(data_from.objects)
    info["materials"]  = list(data_from.materials)
    info["images"]     = list(data_from.images)
```

This is the right first step: it tells you what a module actually contains (and that
`lc_terrain.blend` carries a 9.2M-vert `Terrain` plus a `TerrainBryce` material and
the heightmap image) without committing to a link.

## Linking and instancing

```python
with bpy.data.libraries.load(path, link=True) as (df, dt):
    dt.collections = [c for c in df.collections if c == coll_name]
lc = bpy.data.collections.get(coll_name)
inst = bpy.data.objects.new(coll_name + "_instance", None)
inst.instance_type = 'COLLECTION'
inst.instance_collection = lc
scene.collection.objects.link(inst)
```

Then apply the graph's instance transform. **Keep instance Z-rotation at zero** when
the heightmap orientation contract is north-up with `+Y = real-North`; rotate the
CAMERA to change bearing, never the instance. (The `webxr-champlain-portal` terrain
contract states this explicitly in `R/dem_functions.R`.)

## The reference blend is the render authority

When a project already ships a reference `.blend` that renders correctly, **read its
live render configuration and copy it** rather than assuming defaults. From
`src/assets/Lake_Champlain.blend`, scene `LakeChamplain3D` (verified 2026-10-16):

- `view_transform = 'AgX'`, `look = 'AgX - Punchy'`, `exposure = 1.5`, display sRGB
- `cycles.device = 'GPU'`, `use_adaptive_sampling = True`, `adaptive_threshold = 0.01`
- `samples = 8`, `preview_samples = 12`
- `max_bounces = 12`, `diffuse_bounces = 4`, `glossy_bounces = 4`,
  `transmission_bounces = 12`, `volume_bounces = 0`, `transparent_max_bounces = 8`
- `caustics_reflective = True`, `caustics_refractive = True`, `blur_glossy = 1.0`
- `filter_size = 1.5`, `film_transparent = False`
- Output: `frame_####` PNG, 4096x2048 (2048x2048 per eye), `views_format` and
  `image_settings.views_format` both `STEREO_3D`, `SIDEBYSIDE`
- Camera: PANO / `FISHEYE_LENS_POLYNOMIAL`, sensor 201.7 mm, lens 28,
  IOD 0.063, `convergence_mode = 'OFFAXIS'`, `use_spherical_stereo = False`
  (this reference has spherical stereo OFF; the scene graph for the new sequence
  specifies spherical stereo ON, which is the correct choice for VR180 per-eye
  disparity — verify which applies rather than copying blindly)

Read a reference scene's config without opening it as the active scene:

```python
with bpy.data.libraries.load(REF, link=True) as (df, dt):
    dt.scenes = ["SceneName"]
sc = bpy.data.scenes.get("SceneName")
r, c = sc.render, sc.cycles
```

## Multiple scenes in one file, and a live session that is not the file you expect

- A `.blend` can hold several scenes (`bpy.data.scenes`). The **active** scene is
  `bpy.context.scene`; others are inert until switched to.
- **The MCP-connected Blender may hold only the default startup scene** (Camera,
  Cube, Light) even though the repo's heavy scenes live in other `.blend` files.
  Check `bpy.data.filepath` and `bpy.context.scene.name` FIRST, before assuming the
  project scene is loaded. If `bpy.data.filepath` is empty, you are in a fresh session.
- When John edits a `.blend` by hand, the edit lands in **his** copy (often
  `src/assets/Lake_Champlain_nicole.blend`), not necessarily the one you imported.
  Diff the transforms across scenes in the live file before overwriting anything:
  his foreground instance may sit at (11.5434, −15.6281, −0.5301) while the older
  scene's copy sits at (10.3818, −25.7545, −1.0). **Never write a transform that
  overwrites a hand-placed element** — bake his values into the build script first.
- `bpy.data.is_dirty` and `bpy.data.filepath` tell you whether the live session has
  unsaved work at risk before you reset the scene.

## Keeping a build script authoritative

Store the scene build as a versioned script (e.g. `blend/sequences/<name>_build.py`)
and have the MCP payload read and exec it, so the visible `mcp_script` block always
shows what actually ran:

```python
SRC = "/path/to/<name>_build.py"
my_code = open(SRC).read()
if "mcp_script" not in bpy.data.texts:
    bpy.data.texts.new("mcp_script")
bpy.data.texts["mcp_script"].from_string(my_code)
ns = {}
exec(compile(my_code, "<name>_build.py", "exec"), ns)
result = ns.get("RESULT")
```

The script should be **idempotent** (purge its own objects by name at the start,
reuse existing datablocks) so a failed half-build can simply be re-run.

## Reading a reference scene's camera calibration

Graph-stored camera blocks carry the full polynomial and the convention string, e.g.

```
theta(r) = -(k0 + k1*r + k2*r^2 + k3*r^3 + k4*r^4), r in mm from sensor center
r = 100.85 mm -> theta = 89.79 deg, i.e. 180 deg circular FOV across the sensor width
```

Copy that convention string into the scene graph or the build script so a later
reader can verify the math instead of trusting it. In Blender 5.2 apply it as
`fisheye_polynomial_k0..k4` (see `references/mcp-scripting-rules.md`).

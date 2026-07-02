---
name: blender-blast-import
description: Import a GLB mesh, apply the 180° X rotation fix, scale and place it in world space using camera-ray projection to match its 2D position in the reference frame.
argument-hint: [world-name] [--glb PATH] [--name ObjectName] [--fu FLOAT] [--base-fv FLOAT] [--h-fh FLOAT] [--depth-y M] [--module-blend PATH]
allowed-tools: Read Write Glob Bash(ls *) Bash(cp *)
context: fork
agent: blender-blast-import
---

Import and place one GLB object in a Blender scene for world `$0`.

## Instructions

1. GLBs from IMAGE-BLASTER are glTF Y-up. Blender is Z-up. **Always** apply a 180° X rotation after import.
2. Blender MCP server is sandboxed — it cannot read from `/data/`. Copy GLBs to a `/home/` path first:
   ```bash
   cp /data/revlin/src/image-blaster/worlds/$0/output/<object>/<file>.glb \
      /home/revlin/Projects/<project>/data/blender-scene/<file>.glb
   ```
3. Placement: use camera-ray projection to match the object's 2D position in the source image. Parameters:
   - `fu`: horizontal frame fraction (0=left, 1=right)
   - `base_fv`: vertical frame fraction of the object's base (0=top, 1=bottom)
   - `h_fh`: object height as fraction of total frame height
   - `depth_y`: world Y distance from camera (negative = in front of camera)

4. Via Blender MCP using wrapper pattern (`.claude/rules/blender.md §1`):

```python
code = """
import bpy, math

# --- Camera-ray projection ---
scene = bpy.context.scene
cam = scene.camera
cam.data.update()
scene.view_layer.update()
matrix_world = cam.matrix_world
cam_origin = matrix_world.translation

TR, BR, BL, TL = [matrix_world @ v for v in cam.data.view_frame(scene=scene)]

def frame_point(fu, fv):
    return TL.lerp(TR, fu).lerp(BL.lerp(BR, fu), fv)

def ray_to_Y(fu, fv, Yt):
    p = frame_point(fu, fv); d = p - cam_origin
    return cam_origin + d * ((Yt - cam_origin.y) / d.y)

def frame_height_at(fu, Yt):
    return abs(ray_to_Y(fu, 0.0, Yt).z - ray_to_Y(fu, 1.0, Yt).z)

fu = <fu>; base_fv = <base_fv>; h_fh = <h_fh>; Yt = <depth_y>

# --- Import GLB ---
bpy.ops.import_scene.gltf(filepath="<glb_path>")
obj = bpy.context.selected_objects[-1]
obj.name = "<object_name>"

# Fix Y-up → Z-up
obj.rotation_euler.x = math.pi  # 180°

bpy.context.view_layer.update()

# Scale to match frame height fraction
bare_height = obj.dimensions.z / obj.scale.z
target_h = h_fh * frame_height_at(fu, Yt)
s = target_h / bare_height
obj.scale = (s, s, s)

# Place base at projected anchor
anchor = ray_to_Y(fu, base_fv, Yt)
bbox_center_z = obj.location.z
base_offset = obj.dimensions.z / 2
obj.location = anchor - type(anchor)((0, 0, -base_offset))

bpy.context.view_layer.update()
print(f"Placed {obj.name}: scale={round(s,2)}, loc={tuple(round(v,2) for v in obj.location)}")
"""
```

5. Save the module `.blend`.
6. Report: object name, scale applied, world location, frame parameters used.

## Notes

- After `import_scene.gltf`, the imported object is in `bpy.context.selected_objects[-1]` — but always verify by name
- `bpy.context.view_layer.update()` is required after scale/location changes before reading `dimensions` or `matrix_world`
- For very small or very large objects, check `obj.dimensions` before and after scale to sanity-check

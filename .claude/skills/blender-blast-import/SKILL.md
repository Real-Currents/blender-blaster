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

## Verify Placement Is in Frame (learned on Lake Champlain)

18 ShoreTree instances once cost a full render cycle without appearing in the VR180 frame (out of frame or occluded). Before rendering, project each placed object's bounding box through the scene camera (`world_to_camera_view`; for fisheye, test the angle from the camera axis against `fisheye_fov / 2`) and report any object that isn't visible.

### Placing objects where the footage shows them (measured, iteration 9, 2026-11-16)

- **Ray placement through the video window.** Map window (fx, fy) to a point on the VideoPlane quad by bilinear interpolation of its UV-corner vertices (from the mesh loops), cast a ray from the camera through it, then intersect z = 0 (waterline features) or stop at a distance D. Placed this way, the snag (0.672 → 0.706) and the near log (0.743 → 0.753) landed on the footage's features.
- **Quad-linear placement drifts near the window edges.** A headland silhouette placed this way came out darker and higher than the footage at the edge cell (105 vs 147 lum), and every variant scored below baseline. For edge features, use Blender's own camera ray or a rendered marker probe.
- **Removing wrongly placed objects can beat adding correct ones.** Dropping the misplaced `DeadTrees` gave +0.135, more than any addition.
- **Thin structures don't register at the metric's scale.** Branches 2–3 px wide at ~7 m left the 8× coarse cells unchanged (dense snag tangle: 0.7552 → 0.7531).
- **Set `visible_glossy = False` on added foreground when the footage water is choppy.** Otherwise the mirror-like Ocean draws long reflections the footage doesn't have (r3 trunk reflections pulled the near-water bands from 0.28 to 0.22).
- **Judge procedural clusters over 2–3 seeds.** Seed-to-seed variance was about ±0.01 (tree wall r7 0.753 vs r7d 0.739 with similar profiles). A cluster that stops at the window border also breaks the plane-on seam (right-edge |dLum| +6.1 to +12.9).

### Iteration 10 measurements (Lake Champlain, 2026-11-16; metric = coarse footprint SSIM ÷ 0.824)

- **Ray probe: an exact render-pixel → world-ray map.** Add a temporary 500 m UV sphere centred on the camera. Give it Emission colour = `TexCoord.Object × 0.5/R + 0.5`, hide everything else, set view transform Standard / exposure 0 / no denoise, and render 32-bit OPEN_EXR at the scoring resolution. Load the EXR and save `pixels` as `.npy` (top row first): `dir = 2·rgb − 1` per pixel. With stereo pivot LEFT, the left eye is the camera itself. Validated: the VideoPlane quad corners project to the window bbox within ±1 px (0.04–0.08°). Then **reload the file before the next render** (see `blender-blast-render`). Tool: `cc_bench/work/probe_ray.py` (`pix2dir`, `world2pix`, `ray_at(col,row,z=…)`).
- **Re-placing by probe rays beat every material lever.** The iteration-9 snag and log (quad-linear placement) were ~28 px off. Re-placed from traced pixels (trunk (323,512)→(358,574), 8 tangle segments, log (692,633)→(628,670)), they took integration 0.811 → 0.846.
- **Objects at the waterline must sit above the Ocean surface.** Snag base z −0.15 → +0.05 was worth +0.020 (0.8259 → 0.8463): the waves hid the root tangle at −0.15.
- **Traced masses as a coverage card.** For a tree wall too dense to model trunk by trunk: build a vertical plane through the traced waterline, then a lattice of pixel-ray ∩ plane vertices every 4 px with per-vertex float attributes (`cov` from a hand-traced edge, `con` from a traced conifer outline) and an Attribute → Mix(Transparent, BSDF) shader. 25 traced points plus 10 traced conifer clumps gave +0.056 (0.755 → 0.811) and +0.006. Tools: `cc_bench/work/gen_iter10.py`, `build_iter10.py`.
- **Trunk width has a sharp optimum.** Traced trunks at 0.6× the traced pixel width scored best (×1.0 −0.014, ×0.8 −0.005, ×0.4 −0.004). The trunks were worth +0.008 net, the branches +0.004.
- **Small features with positive oracles still lose when rendered imperfectly.** A traced dock (oracle +0.005) mirrored its dark front face in the water, rendered 14 px tall against the footage's 5 px, and scored −0.0066. Foam patches −0.001; the snag's reflection −0.0026.

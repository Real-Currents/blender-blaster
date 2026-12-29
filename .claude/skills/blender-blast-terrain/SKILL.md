---
name: blender-blast-terrain
description: Import a PNG heightmap + JSON sidecar as a displaced grid mesh in Blender with the Bryce procedural material. Handles both near-shore (sub-meter resolution) and far terrain (multi-km SRTM composite).
argument-hint: [world-name] [--png PATH] [--json PATH] [--name MeshName] [--cam-e EASTING] [--cam-n NORTHING] [--water-asl M] [--subdivisions N] [--module-blend PATH]
allowed-tools: Read Write Glob Bash(ls *) Bash(cat *)
context: fork
agent: blender-blast-terrain
---

Add a terrain mesh to a Blender module `.blend` for world `$0`.

## Instructions

1. Read the JSON sidecar (`--json`, or auto-detect alongside `--png`):
   ```json
   { "z_min_m", "z_max_m", "z_range_m", "px_size_m", "nrow", "ncol",
     "xmin", "xmax", "ymin", "ymax", "crs" }
   ```
2. Compute positioning:
   - `width_m  = xmax - xmin`
   - `height_m = ymax - ymin`
   - `offset_x = (xmin+xmax)/2 - cam_e`
   - `offset_y = (ymin+ymax)/2 - cam_n`
   - `offset_z = z_min_m - water_asl_m + 0.5 * z_range_m`
3. Choose subdivisions: default 1000 for near-shore (<5km), 500 for far terrain (>10km).
4. Via Blender MCP using the wrapper pattern (`.claude/rules/blender.md §1`):

```python
code = """
import bpy, json

meta   = json.load(open("<json_path>"))
width  = meta['xmax'] - meta['xmin']
height = meta['ymax'] - meta['ymin']
z_range = meta['z_range_m']
offset_z = meta['z_min_m'] - <water_asl> + 0.5 * z_range

img = bpy.data.images.load("<png_path>")
img.colorspace_settings.name = 'Non-Color'

bpy.ops.mesh.primitive_grid_add(
    x_subdivisions=<subdiv>, y_subdivisions=<subdiv>, size=1,
    location=(<offset_x>, <offset_y>, offset_z))
obj = bpy.context.active_object
obj.name = "<mesh_name>"
obj.scale = (width, height, 1)
bpy.ops.object.transform_apply(scale=True)

tex = bpy.data.textures.new("<mesh_name>Tex", type='IMAGE')
tex.image = img; tex.extension = 'CLIP'

mod = obj.modifiers.new("Displace", 'DISPLACE')
mod.texture = tex; mod.texture_coords = 'UV'
mod.direction = 'Z'; mod.strength = z_range; mod.mid_level = 0.5

# TerrainBryce procedural material
# TerrainBryce: UV-sampled heightmap drives the color ramp.
# NEVER use ShaderNodeNewGeometry Position → Fac for large terrains:
# Position is world-space (meters), so X/Y values (~30,000m) blow out
# the [0,1] ramp range and split the mesh on the world X=0 plane.
# Use the same PNG + UV as the Displace modifier instead — pixel value
# [0,1] maps cleanly to elevation [z_min, z_max] with no scale issues.
mat = bpy.data.materials.get("TerrainBryce") or bpy.data.materials.new("TerrainBryce")
mat.use_nodes = True
nt = mat.node_tree; nt.nodes.clear()
tc       = nt.nodes.new('ShaderNodeTexCoord')
img_node = nt.nodes.new('ShaderNodeTexImage')
img_node.image = img   # same image already loaded for Displace modifier
img_node.image.colorspace_settings.name = 'Non-Color'
sep      = nt.nodes.new('ShaderNodeSeparateColor')
ramp     = nt.nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].color = (0.02, 0.10, 0.04, 1)   # low / lake: deep green
ramp.color_ramp.elements[1].color = (0.45, 0.38, 0.28, 1)   # high / peaks: sandy brown
mid = ramp.color_ramp.elements.new(0.18)
mid.color = (0.08, 0.22, 0.06, 1)                            # mid: forest slope
bsdf     = nt.nodes.new('ShaderNodeBsdfPrincipled')
bsdf.inputs['Roughness'].default_value = 0.85
out_n    = nt.nodes.new('ShaderNodeOutputMaterial')
nt.links.new(tc.outputs['UV'],          img_node.inputs['Vector'])
nt.links.new(img_node.outputs['Color'], sep.inputs['Color'])
nt.links.new(sep.outputs['Red'],        ramp.inputs['Fac'])
nt.links.new(ramp.outputs['Color'],     bsdf.inputs['Base Color'])
nt.links.new(bsdf.outputs['BSDF'],     out_n.inputs['Surface'])
if obj.data.materials:
    obj.data.materials[0] = mat
else:
    obj.data.materials.append(mat)

bpy.ops.object.shade_smooth()
print(f"Terrain '{obj.name}' added: {round(width)}x{round(height)}m, z_range={round(z_range,1)}m")
"""
```

5. Save the module `.blend` after adding the terrain.
6. Report: mesh name, world dimensions, offset, z_range, subdivision count.

## Key Rules

- Heightmap PNG must be 16-bit grayscale, `colorspace_settings.name = 'Non-Color'`
- Displace `mid_level=0.5` maps pixel=0 → -z_range/2, pixel=1 → +z_range/2 relative to the mesh Z center
- For multi-tile near-shore mosaic, merge all tiles into one PNG before import (handled by the R ETL pipeline)
- See `.claude/rules/blender.md §8,9` for datum and georef details

## Resolution Heuristic (Multi-Source DEMs)

**Always start with the highest-resolution authoritative data for the scene's region of interest, then extend outward with progressively lower-resolution data.**

When compositing multiple DEM sources (e.g. high-res LiDAR for the near zone + SRTM for the far background):

1. The high-res zone wins everywhere it has coverage — `blend_weight = 0` inside its footprint.
2. Outside the high-res boundary, transition linearly to the low-res source over a feather distance of 200–500m (not 50m — too tight). The feather gives the gradient correction below room to work.
3. **Output ONE unified heightmap** for the full extent. Never split into separate high-res and low-res PNGs used as separate Blender meshes — overlapping meshes cause z-fighting and contradict the principle.
4. In Blender, ONE mesh, displaced by the ONE composite heightmap. Subdivide the mesh to match the heightmap resolution (e.g. 5m/px for 30km → 6000×6000 PNG → use 3000×3000 mesh for 10m cells, sampling every 2nd pixel).
5. Prefer a fixed output resolution that the scene's Blender mesh can fully exploit. Going finer than the mesh subdivision spacing adds no visual benefit.

### Low-Res Upsampling Rule

**When extending with low-resolution data (e.g. SRTM 30m → 5m output), always use `cubicspline` resampling — not bilinear.** Bilinear at 6:1 upsampling ratios produces pillow-like contours. Cubic B-splines fit smooth curves through the coarse sample points, producing realistic implied contours at any upsampling ratio.

Apply this in both the `terra::project()` step and the `terra::resample()` step:

```r
srtm <- terra::project(terra::rast(srtm_path), "EPSG:32618", method = "cubicspline")
srtm_on_grid <- terra::resample(cal$corrected_srtm, template, method = "cubicspline")
```

**Add a gradient-consistent blend correction in the transition zone.** After upsampling, compute the slope gradient residual (DEMHF gradient − SRTM gradient) in the edge band. Extrapolate it outward as a decaying additive correction so the upsampled SRTM contours inherit the high-res terrain's slope direction at the boundary:

```r
# Central-difference gradient kernels (dz per meter)
kx <- matrix(c(0,0,0, -1,0,1, 0,0,0) / (2 * out_res_m), 3, 3)
ky <- matrix(c(0,-1,0,  0,0,0,  0,1,0) / (2 * out_res_m), 3, 3)
mean_resid_gx <- mean((focal(demhf_grid, kx) - focal(srtm_grid, kx))[in_edge_band])
mean_resid_gy <- mean((focal(demhf_grid, ky) - focal(srtm_grid, ky))[in_edge_band])
# Signed displacement from nearest DEMHF boundary point (0 inside footprint)
dx_signed <- pmax(x - demhf_ext$xmax, 0) - pmax(demhf_ext$xmin - x, 0)
dy_signed <- pmax(y - demhf_ext$ymax, 0) - pmax(demhf_ext$ymin - y, 0)
decay <- pmax(1 - dist_from_edge / blend_width_m, 0)
srtm_corrected += (mean_resid_gx * dx_signed + mean_resid_gy * dy_signed) * decay
```

This makes the low-res extension follow the high-res trend direction rather than drifting arbitrarily.

### Adaptive LOD Circle Subdivision

When the scene has a high-res DEM zone embedded in a lower-res extension, subdivide the mesh in the high-res circle **before exiting Edit mode** so the single Displace modifier automatically samples the heightmap at full resolution where it matters. UV coordinates are interpolated for new vertices by the subdivide operation — no second modifier needed.

**Subdivision ratio**: choose `cuts` so the sub-face size matches the heightmap `px_size_m` in the DEMHF zone:
- `base_cell = mesh_width / grid_subdivisions` (e.g. 30000m / 3000 = 10m)
- `cuts = int(base_cell / px_size_m) - 1` (e.g. 10/5−1=1, or 10/2.5−1=3)

**Canonical script** (run via MCP wrapper inside the module `.blend`):

```python
import bpy, bmesh, math, json

NEARSHORE_JSON = "/path/to/lc_near_shore.png.json"
CAM_E, CAM_N  = 631195.0, 4895252.0   # world anchor in UTM

nearshore = json.load(open(NEARSHORE_JSON))
cx_utm  = (nearshore['xmin'] + nearshore['xmax']) / 2
cy_utm  = (nearshore['ymin'] + nearshore['ymax']) / 2
r_hires = min(nearshore['xmax'] - nearshore['xmin'],
              nearshore['ymax'] - nearshore['ymin']) / 2

obj = bpy.data.objects["Terrain"]
# Mesh local space = world minus object location (scale already applied)
cx_local = (cx_utm - CAM_E) - obj.location.x
cy_local = (cy_utm - CAM_N) - obj.location.y

bpy.context.view_layer.objects.active = obj
bpy.ops.object.mode_set(mode='EDIT')
bm = bmesh.from_edit_mesh(obj.data)
bm.edges.ensure_lookup_table()
bm.verts.ensure_lookup_table()

r2 = r_hires ** 2
inner = {v.index for v in bm.verts
         if (v.co.x - cx_local)**2 + (v.co.y - cy_local)**2 <= r2}
sel_edges = [e for e in bm.edges
             if e.verts[0].index in inner and e.verts[1].index in inner]

bmesh.ops.subdivide_edges(bm, edges=sel_edges, cuts=<N>, use_grid_fill=True)
bmesh.update_edit_mesh(obj.data)
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.wm.save_mainfile()
```

**Use `bmesh.ops`, not `bpy.ops.mesh.subdivide()`**: the operator form requires face-select context that is easily lost after a vertex-selection pass. `bmesh.ops.subdivide_edges()` is explicit and context-independent.

**Do NOT** switch select mode (`bpy.ops.mesh.select_mode(type='FACE')`) between vertex selection and subdivide — it can silently deselect all geometry if the context isn't set up correctly. Stay in vertex/edge space and call `bmesh.ops` directly.

### Circular Blend Boundary Rule

**Never use the high-res data's rectangular tile boundary as the blend onset shape.** Axis-aligned rectangular boundaries read as obvious square artifacts in any render — the four corners create angular edges that are perceptually jarring even when the elevation blend itself is smooth.

Instead, use an inscribed circle centred on the high-res footprint as the blend boundary:

```r
cx <- (demhf_ext$xmin + demhf_ext$xmax) / 2
cy <- (demhf_ext$ymin + demhf_ext$ymax) / 2
r_hires <- min(demhf_ext$xmax - demhf_ext$xmin,
               demhf_ext$ymax - demhf_ext$ymin) / 2
dist_from_edge <- pmax(sqrt((xy[,1] - cx)^2 + (xy[,2] - cy)^2) - r_hires, 0)
```

The high-res data still covers the full rectangle — all DEMHF cells are used. Only the blend onset shape changes from a square to a circle. The result is a smooth oval fade that reads as natural terrain rather than a data artifact. Update any gradient correction to use radial displacement vectors instead of axis-aligned ones to stay consistent with the circular boundary.

## Waterline Cameras: Keep the Near Shore Under Water

If the footage is shot from the waterline (water to the lens), any near-shore terrain in front of the camera that rises above the water surface reads as a large smooth bank. On Lake Champlain it filled the bottom ~40% of the fisheye where the footage shows shallow water and lakebed. Sink or cut that region below Z=0, or raise the water instance (`blender-blast-water`, Water to the Lens), and confirm against the footage frame.

### Iteration 9 measurements (Lake Champlain, 2026-11-16)

- **A distant ridge too pale vs footage is a specular problem first.** Set the terrain material's `Specular IOR Level` to 0, then add distance haze. Recipe and numbers are in `blender-blast-material` (iteration 9): 0.706 → 0.724 → 0.743.
- **Edit the terrain look per scene without touching the module.** Use `Terrain.copy()` (it shares the 9.2M-poly linked mesh and copies the Displace modifier) with an OBJECT-level local material copy, instanced as described in `blender-blast-compose`. Verified pixel-identical before editing.
- **Raising the water to flood a near bank isn't free.** See `blender-blast-water` (iteration 9): it also submerged near foreground features and lost score.

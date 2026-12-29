# Blender-Blaster Rules

## 1. MCP Scripting Wrapper (REQUIRED)

**Every** code payload sent via `execute_blender_code` must be injected into a named text block in the Scripting workspace before `exec()`. Never execute bare scripts. The wrapper pattern:

```python
import bpy

code = """
# your actual payload — this is what the user sees in the text editor
import bpy
...
"""

name = "mcp_script"
if name in bpy.data.texts:
    bpy.data.texts[name].clear()
else:
    bpy.data.texts.new(name)
bpy.data.texts[name].write(code)

for workspace in bpy.data.workspaces:
    if workspace.name == 'Scripting':
        for screen in workspace.screens:
            for area in screen.areas:
                if area.type == 'TEXT_EDITOR':
                    area.spaces.active.text = bpy.data.texts[name]

exec(compile(code, name, 'exec'))
```

The wrapper boilerplate is invisible to the user; only the payload inside `code = """..."""` appears in the text editor. Keep the payload self-contained.

## 2. GPU Safety Rule (CRITICAL)

**Never** switch Blender viewport to RENDERED mode (EEVEE or Cycles) when heavy assets are loaded.

- Caused a full system crash: VRAM exhaustion from simultaneous shader compilation + texture loading + HDRI
- Always use `space.shading.type = 'MATERIAL'` or `'SOLID'` for viewport work
- Only trigger renders to file: `bpy.ops.render.render(write_still=True)` — never via live viewport
- Load only necessary objects; hide heavy meshes when working on placement/alignment

## 3. GLB Import Orientation

All GLB meshes from IMAGE-BLASTER (glTF Y-up) need a 180° X rotation in Blender (Z-up) after import:

```python
bpy.ops.import_scene.gltf(filepath=path)
obj = bpy.context.selected_objects[-1]
obj.rotation_euler.x = 3.14159   # 180° X to flip Y-up → Z-up
```

## 4. Orientation Contract (+Y=North, +X=East)

- All terrain meshes: `rotation_euler = (0, 0, 0)` (no rotation)
- +Y_world = real-North, +X_world = real-East
- To change camera bearing, rotate the CAMERA, never the terrain
- Verified by smoke test: camera anchor UTM (631195, 4895252) must sample within expected elevation range

## 5. View-Independence (VR Requirement)

No screen-space or window-space texture coordinates. All materials must survive 360° camera rotation:
- Use `Generated`, `UV`, `Object`, or `World` coordinates only
- Never `Window` or `Camera` space in any node tree destined for VR output

## 6. Modular Linked-Library Architecture

- Each world element (terrain, water, foreground objects) in its own `.blend` file
- Collections marked as assets; linked into the composition file via collection-instance Empties
- `wm.open_mainfile` followed by a separate MCP call for subsequent operations (file open blocks the MCP thread until complete)

## 7. Preservation Invariant

Comp-side instance Empty transforms are user-tuned and must never be touched by module rebuilds:
- Module rebuilds touch ONLY mesh data, materials, modifiers inside the module's own `.blend`
- Never modify comp-side Camera, VideoPlane, Empty instances, or World settings from a module script
- Before any module rebuild: record current comp-side transforms as the baseline

## 8. Lake/Water Datum

- Water surface = Blender Z=0 (not Z=0 in the real world)
- Displacement z_offset for terrain: `z_min_m - water_ASL_m + 0.5 * z_range_m`
- Example: z_min=22.67m, lake_ASL=29.5m, z_range=599.6m → z_offset = 22.67 - 29.5 + 299.8 = 292.97m

## 9. DEM→Blender Georeferencing

The JSON sidecar drives all Blender terrain setup:

```json
{
  "z_min_m": 22.67, "z_max_m": 622.27, "z_range_m": 599.6,
  "px_size_m": 5.0, "nrow": 6000, "ncol": 6000,
  "xmin": 616184, "xmax": 646185, "ymin": 4880259, "ymax": 4910259
}
```

- Grid size in Blender = `(xmax-xmin) × (ymax-ymin)` meters
- Displace modifier `strength = z_range_m`, `mid_level = 0.5`
- World position: camera anchor UTM → world (0,0,0); offset_x = mesh_center_E - CAM_E

## 10. Ocean Modifier Gotchas

- Drivers corrupt on Blender restart — re-check expressions after every restart
- Spectrum enum values have NO `SPECTRUM_` prefix (use `'TEXEL_MARMOT_ALBER'` not `'SPECTRUM_TMA'` — check API docs for version)
- `wave_scale_min` is the correct property name (not `smallest_wave`)
- `hide_render=True` on VideoPlane can reset to `False` on restart — always re-verify

## 11. Blender 5.x API Changes

- `ShaderNodeCombineColor` (not `CombineRGB`)
- Sky texture type `'HOSEK_WILKIE'` or `'NISHITA'` — check bpy docs, enum changed across versions
- No `'FFMPEG'` in `render.image_settings.file_format` — use `'OPEN_EXR'`, `'PNG'`, `'JPEG'` for stills; video requires `ffmpeg` CLI post-process
- EEVEE: `scene.eevee.use_raytracing` (not `use_ssr`) in Blender 5.x

## 13. Terrain Material Coordinate Pitfall (CRITICAL)

**Never use `ShaderNodeNewGeometry.Position` (or its Z component via SeparateXYZ) as a ColorRamp Fac for large-scale terrain.**

- `Position` outputs world-space coordinates in **meters** — up to ±15,000m for a 30km terrain
- Connecting it as a Vector to a Float socket uses the X component, splitting the mesh on the world X=0 plane (left side = green, right side = brown)
- Using SeparateXYZ to get Z is slightly better but still broken: Z=589m → Fac=589 → clamps to the last ramp stop everywhere except the lowest cells

**Correct approach: sample the heightmap PNG via UV in the material** — the same image and UV layout used by the Displace modifier. Pixel value [0,1] maps cleanly to elevation [z_min, z_max] with no coordinate scale issues:

```python
tc       = nt.nodes.new('ShaderNodeTexCoord')
img_node = nt.nodes.new('ShaderNodeTexImage')
img_node.image = img  # same image as Displace modifier
img_node.image.colorspace_settings.name = 'Non-Color'
sep      = nt.nodes.new('ShaderNodeSeparateColor')
nt.links.new(tc.outputs['UV'],          img_node.inputs['Vector'])
nt.links.new(img_node.outputs['Color'], sep.inputs['Color'])
nt.links.new(sep.outputs['Red'],        ramp.inputs['Fac'])
```

If no heightmap exists (non-displaced terrain), use Position Z with an explicit `ShaderNodeMapRange` normalized to actual world z_min/z_max values.

## 14. Module Collection Linking

After `bpy.ops.mesh.primitive_grid_add()` (or any mesh creation operator), the new object lands in the **active collection** — which is the scene root unless explicitly set. This means it won't appear in the named asset collection that gets linked into the comp file.

**Always explicitly link the new object into the named collection after creation:**

```python
bpy.ops.mesh.primitive_grid_add(...)
obj = bpy.context.active_object
obj.name = "Terrain"
# Link into the asset collection (not just the scene root)
asset_coll = bpy.data.collections.get("lc_terrain")
if asset_coll:
    asset_coll.objects.link(obj)
```

Without this, `lc_terrain_instance` in the comp file will instance an empty collection and nothing will appear in the viewport.

## 12. MCP Port 9876 Behaviour

- Port 9876 stays open even when Blender is frozen/busy
- `lsof -i :9876` being alive does NOT mean it's responsive
- Long renders block the MCP thread; connection times out during render — wait, then retry
- Blender must be restarted manually via GUI (cannot kill just MCP process without killing Blender)
- Split `wm.open_mainfile` and subsequent operations into separate MCP calls — the open blocks until complete

## 15. Linked-Module Orphan Trap (CRITICAL)

`bpy.data.objects['Name']` can resolve to a stray LOCAL orphan that is NOT in the rendered scene. Editing it silently does nothing — this cost hours on a WaterPlane whose Ocean settings "wouldn't take".

- **Read** linked objects via the instance path:
  `scene.objects['<mod>_instance'].instance_collection.all_objects['Name']`
- **Write** inside the running GUI Blender via MCP (one instance — never launch a second Blender): `bpy.ops.wm.open_mainfile(filepath=module_path)` in its own MCP call (it blocks until complete), edit, then `bpy.ops.wm.save_mainfile()`, and reopen the comp file afterwards
- Linked libraries reload from disk on comp-file open — module edits are picked up when the comp reopens
- A GUI Blender that has the comp open shows STALE linked values until `lib.reload()` or a fresh open of the comp — verify only after reload

## 16. Water Physics & Look (Ocean Modifier + Fresnel)

**Camera submersion → blackout.** The Ocean modifier displaces individual vertices (crests rise, troughs fall — never uniform plane lift). If a crest at the camera's XY rises above camera Z, the camera is inside the water volume and frames go near-black. The visual precursor is the water surface appearing to "shrink" across the sequence.

- Measure crest clearance across **ALL frames**, not a sample — a 3-frame sample under-reported max crest by >2× (3.7 cm sampled vs 9.0 cm true over 300 frames):

```python
# headless: evaluate modifier stack per frame, track global min/max Z
for f in range(scene.frame_start, scene.frame_end + 1):
    scene.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    mesh = obj.evaluated_get(dg).to_mesh()
    zs = [v.co.z for v in mesh.vertices]
    # track max(zs), min(zs); then require camera_z - global_max >= 1m
    obj.evaluated_get(dg).to_mesh_clear()
```

- Calm-lake preset (validated): `wave_scale=0.10, choppiness=0.15, wind_velocity=2.5, spectrum=TMA` → ±9 cm displacement, safe for eye-level (Z≈1.7 m) cameras.

**Fresnel opacity is physics, not a bug.** At grazing angles (eye-level camera looking toward the horizon) reflectivity → ~1.0 regardless of Transmission Weight — the surface mirrors the sky. Transparency only appears looking steeply down.

- **Roughness does NOT change transparency.** It changes reflection *sharpness* (distribution), not the Fresnel reflect/transmit split (set by IOR + angle). Raising roughness softens the mirrored sky; it will not reveal the lakebed.
- Low roughness (≤0.05) + bright HDRI = sharp white mirror that drowns the transmitted signal → water reads blown-out white in flat renders.
- Target look: "reflective glass window on a bright day" — soft reflection superimposed over visible transmission. Requires: transmission ~0.9+, roughness ~0.15–0.25, dark lakebed geometry below the surface to transmit onto, and judging from a perspective render or headset — NOT a flat forward-facing preview (which is 100% grazing angle).

**Time driver terms** (`frame / 24.0 * 0.4`): the divisor converts frames→seconds and MUST match scene fps; the multiplier is the intentional speed factor. Legacy `24.0` in a 30fps scene runs the sim at (30/24)×0.4 = 0.5× — write `frame / <scene_fps> * <speed>` explicitly.

**Wave periodicity (visible repetition in animation).** The Ocean Modifier's FFT is inherently periodic in space — the pattern repeats every `spatial_size` meters. Three factors amplify visible repetition:

1. **Small spatial_size** (e.g. 35m): tile boundary visible in a 30s clip. Increase to 100–200m for large lakes.
2. **repeat_x / repeat_y > 1**: duplicates the tile side-by-side. Set to 1 for large domains.
3. **Shallow depth** (≤2m): all wave components travel at the same phase speed `v = sqrt(g * h)` — lockstep motion makes repetition obvious. Depth 10–15m introduces dispersion (different wavelengths travel at different speeds), breaking coherent repetition.

Estimated repeat period: `T = spatial_size / sqrt(g * depth)`. At 35m/1m → ~11s; at 150m/1m → ~48s (longer than a 30s clip).

## 17. VR180 Fisheye Camera (Cycles PANO)

`FISHEYE_LENS_POLYNOMIAL` maps sensor radius r (mm) → ray angle θ (radians): `θ = k0 + k1·r + k2·r² + k3·r³ + k4·r⁴`. **`sensor_width` is the free parameter that makes it a real fisheye:**

- Default 36 mm sensor with Blender's default K values ⇒ edge pixel at r=18 mm ⇒ θ≈20° ⇒ **~40° total FOV — a telephoto, not a fisheye**. `fisheye_fov=180°` only *clips*; it cannot widen.
- Fix: binary-search the polynomial for r_edge where θ(r_edge) = FOV/2, then `sensor_width = sensor_height = 2 × r_edge` (Blender default Ks @180° ⇒ 201.7 mm). Verify monotonicity: dθ/dr < 0 at r_edge.
- Ground truth in the render: a **circular image with black corners** inscribed in the square frame. A full rectangular image = the sensor math is wrong.
- K coefficients are calibration data — never alter them to change FOV; note the API stores them in radians (UI shows degrees).
- Alternative when no calibration is needed: `FISHEYE_EQUISOLID` matches real fisheye cameras with just lens+FOV.
- Stereo VR180 SBS: `use_multiview=True, views_format='STEREO_3D', stereo_mode='SIDEBYSIDE'`, square per-eye resolution (e.g. 2048×2048 → 4096×2048 SBS).
- Always render ONE test frame and confirm the fisheye circle before committing a multi-hour sequence.

## 18. Encode & Delivery (ffmpeg / VR metadata)

- `-framerate` MUST equal `scene.render.fps` — a 30fps scene was shipped at 24fps once. Check `scene.render.fps` first, never assume.
- Check the actual frame start number (`-start_number 0` vs `1`) against the files on disk.
- Reference VR180 recipe (matches commercial Quest spatial films):
  `ffmpeg -framerate <fps> -start_number 1 -i frames_%04d.png -c:v libx265 -preset slow -crf 18 -pix_fmt yuv420p10le -color_primaries bt709 -color_trc bt709 -colorspace bt709 -tag:v hvc1 -movflags +faststart out.mp4`
- Equirectangular VR180 gets auto-detected on Quest only with injected metadata:
  `python -m spatialmedia -i in.mp4 out.mp4 --stereo=left-right` (google/spatial-media). Dual-fisheye relies on filename convention / manual player mode — commercial VR180 fisheye files ship with NO spherical metadata (byte-grep hits for `st3d`/`equi` inside HEVC bitstreams are false positives).
- **Small file size is a symptom.** CRF assigns bits by content complexity; a 4K clip under ~5 Mbps means large featureless zones (blown-out water, flat sky) — investigate the render.
- **`+faststart` moov atom corruption under concurrent file access.** If another process reads the output MP4 while ffmpeg's second-pass moov relocation is in progress (e.g. a GLM review script or cron polling script launched in parallel), the moov atom can silently fail. ffmpeg reports exit 0 but the file is unplayable (`ffprobe: "moov atom not found"`). Encode WITHOUT `+faststart` to a temp filename, then remux with `-c copy -movflags +faststart` to the final name. Never read the output file until `ffprobe` confirms a valid moov atom.
- **Delivery video must always be full resolution.** `resolution_percentage` is for MCP preview frames only. The final encoded video must be at the scene's native resolution (≥4096×2048 for VR180 SBS). Never deliver a downscaled video — a user caught a 2048×1024 delivery (50% res) that should have been 4096×2048.
- **Rendered video outputs go in `public/assets/renders/`, not `public/assets/`.** Frame sequences go in a subdirectory (e.g. `renders/<world>_VR_180_fisheye/`), and the final encoded MP4 goes directly in `renders/`.
- **`-y` flag is mandatory in non-interactive ffmpeg calls.** Without `-y`, ffmpeg prompts "File already exists. Overwrite? [y/N]" and in cron/background scripts the prompt reads "N" — ffmpeg exits without writing, the script continues, and a stale or missing video gets delivered. Always use `ffmpeg -y` in any script without a human at the terminal. The VR180 recipe with `-y`: `ffmpeg -y -framerate <fps> -start_number 1 -i frames_%04d.png -c:v libx265 ...`
- **`hermes send` MEDIA: syntax.** The `MEDIA:<path>` token must be embedded inside the message text string, not passed as a separate argument. `hermes send --to discord:#general "MEDIA:/path/file.mp4"` alone fails with "No deliverable text or media remained after processing". It needs surrounding text: `hermes send --to discord:#general "Here is the video: MEDIA:/path/file.mp4"`.

## 19. Cron Jobs Must Self-Terminate (Credit Burn Rule)

**Never leave a recurring cron job running after its work is done.** This has repeatedly caused token/credit exhaustion (OpenRouter 402s) and Discord spam when schedules keep firing for hours with nothing productive to do.

- **LLM-driven cron jobs (`no_agent=false`) are the most expensive failure mode.** Every tick spawns a full agent session. Over a multi-hour render at `*/3 * * * *` this becomes hundreds of paid calls, and after completion it continues indefinitely until paused. **Observed 2026-07-06:** a "Batch Render Chain" job exhausted OpenRouter credits this way.
- **Default to `no_agent=true` shell scripts for polling/monitoring.** A pure shell cron job costs zero LLM tokens per tick. It reads state files, checks disk, and exits silently when a done-marker is present.
- **If an LLM agent is required** (e.g. to call MCP tools), the job MUST self-terminate when done:
  1. On every tick, check a done-marker or state file first; if finished, exit immediately without further tool calls.
  2. After the final step (encoding, delivery, handoff), call `cronjob(action='pause')` on itself, or have the script touch a done-marker that causes silent exits on future ticks.
- **Never create a new cron job without first checking for an existing one.** Use `hermes cron list`/`cronjob(action='list')` to avoid duplicate monitors.

`cron` is for durable scheduling; for bounded, multi-hour tasks, consider `terminal(background=True, notify_on_complete=True)` instead — it runs once, reports when finished, and cannot drift into infinite credit burn.

- **Codec compatibility fallback (H.264).** HEVC (H.265) is the VR180 delivery codec, but not all desktop players support it. If the user reports the video won't play (e.g. VLC lacks HEVC decoding), re-encode to H.264: `ffmpeg -y -i <hevc.mp4> -c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p -movflags +faststart <h264.mp4>`. H.264 High profile is universally supported. The H.264 file will be ~50% larger than HEVC at the same CRF.

- **`stereo_mode` attribute does not exist on `ImageFormatSettings`.** When probing stereo settings via MCP, use `scene.render.views_format` (not `scene.render.image_settings.stereo_mode`). The `stereo_mode` property lives on the render settings, not the image format settings — attempting to access `image_settings.stereo_mode` raises `AttributeError`.
- Frames pass `blender-blast-review` inspection BEFORE any encode.

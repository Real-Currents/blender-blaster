---
name: blender-blast-render
description: Render stills and animation sequences to file, including VR180 stereo fisheye/equirect. Never triggers live viewport render. Shows MCP renders in the Rendering workspace, runs long sequences via CLI, and encodes with ffmpeg (fps-matched, VR metadata).
argument-hint: [world-name] [--blend PATH] [--out-dir PATH] [--still] [--anim] [--frames START-END] [--res WxH] [--fps N] [--ffmpeg-encode] [--vr180 fisheye|equirect]
allowed-tools: Read Write Glob Bash(ls *) Bash(ffmpeg *) Bash(ffprobe *) Bash(blender *)
context: fork
agent: blender-blast-render
---

Render output from a Blender scene for world `$0`.

## Instructions

**NEVER** set `space.shading.type = 'RENDERED'` or trigger viewport rendering with heavy assets loaded. This can crash the system via VRAM exhaustion. See `.claude/rules/blender.md §2`.

## MCP Renders: Show the Result in the Rendering Workspace

Users watch renders live in the GUI — a PNG silently written to disk is invisible to them. Every MCP-triggered render must surface in the Rendering workspace:

```python
# before rendering
bpy.context.window.workspace = bpy.data.workspaces['Rendering']
# after bpy.ops.render.render(write_still=True):
for area in bpy.context.screen.areas:
    if area.type == 'IMAGE_EDITOR':
        area.spaces.active.image = bpy.data.images.get('Render Result')
```

Full-res single frames (~35s+) exceed the MCP call timeout — drop `scene.render.resolution_percentage = 50` for MCP previews and restore it after. Full sequences never run through MCP: use the CLI (below).

Always render to file:

```python
code = """
import bpy

scene = bpy.context.scene

# Resolution
scene.render.resolution_x = <width>
scene.render.resolution_y = <height>
scene.render.resolution_percentage = 100

# Output
scene.render.filepath = "<out_path>"
scene.render.image_settings.file_format = 'PNG'

# Camera
scene.camera = bpy.data.objects["<camera_name>"]

# Hide objects not needed in this render
for name in <hide_list>:
    ob = bpy.data.objects.get(name)
    if ob: ob.hide_render = True

# Always verify VideoPlane hide_render (resets to False on restart!)
vp = bpy.data.objects.get("VideoPlane")
if vp: vp.hide_render = True

bpy.ops.render.render(write_still=True)
print(f"Still written to {scene.render.filepath}")
"""
```

### Animation Sequence

```python
code = """
import bpy

scene = bpy.context.scene
scene.frame_start = <start>; scene.frame_end = <end>
scene.render.filepath = "<out_dir>/frame_"
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_depth = '8'

bpy.ops.render.render(animation=True)
print(f"Animation rendered to {scene.render.filepath}")
"""
```

### Long Sequences: Blender CLI, Not MCP

Animation sequences block the MCP thread and time out. Run headless in the background instead — linked module libraries reload from disk automatically:

```bash
blender -b <comp.blend> -S <SceneName> -o "<out_dir>/frame_####" -a
```

### Review BEFORE Encoding (gate)

Frames must pass `blender-blast-review` frame-spread inspection before ffmpeg runs — a 300-frame sequence was once encoded with a broken (~40° FOV) fisheye that inspection would have caught. Check first/25%/50%/75%/last frames; for animated water also run the PSNR motion check.

### FFmpeg encode (run after frames pass review)

**`-framerate` MUST equal `scene.render.fps` — read it, never assume** (a 30fps scene shipped at 24fps once). Also verify `-start_number` against the files on disk.

```bash
# standard preview/delivery
ffmpeg -framerate <scene_fps> -start_number <first_frame> \
  -i "<out_dir>/frame_%04d.png" \
  -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart \
  "<out_dir>/<world_name>_anim.mp4"
```

After encoding, `ffprobe` the result and sanity-check fps and bitrate. **A suspiciously small file is a content symptom** (CRF gives few bits to large flat/blown-out zones), not a compression win — see `.claude/rules/blender.md §18`.

## VR180 Stereo Output (`--vr180`)

Camera contract (see `.claude/rules/blender.md §17`):
- Cycles `PANO` camera; stereo `use_multiview=True, views_format='STEREO_3D', stereo_mode='SIDEBYSIDE'`; square per-eye resolution (2048×2048 → 4096×2048 SBS)
- `fisheye`: `FISHEYE_LENS_POLYNOMIAL` requires `sensor_width = 2 × r_edge` solved from the K polynomial (Blender default Ks @180° → **201.7 mm**, NOT the 36 mm default which yields ~40° FOV). `FISHEYE_EQUISOLID` is the no-calibration alternative. **Render one test frame first — a true fisheye is a circular image with black corners.**
- `equirect`: `panorama_type='EQUIRECTANGULAR'` with ±90° lat/lon. Switchable per-render via CLI:
  `blender -b <blend> --python-expr "import bpy; bpy.data.scenes['<S>'].camera.data.panorama_type='EQUIRECTANGULAR'" -S <S> -o <out> -a`

Encode (matches commercial Quest spatial films — HEVC Main10, BT.709, faststart):

```bash
ffmpeg -framerate <scene_fps> -start_number <first> -i "<dir>/frame_%04d.png" \
  -c:v libx265 -preset slow -crf 18 -pix_fmt yuv420p10le \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -tag:v hvc1 -movflags +faststart "<world>_vr180_<proj>.mp4"
```

Delivery metadata:
- **equirect** → inject spherical metadata for Quest auto-detection: `python -m spatialmedia -i in.mp4 out.mp4 --stereo=left-right`
- **fisheye** → no metadata standard exists; rely on filename convention (`_fisheye180_3dh`) + manual player mode. Commercial VR180 fisheye files ship metadata-free.

## Verification Renders

- **Top-down ortho**: use `TopCam` (or create one), `cam.data.type='ORTHO'`, `ortho_scale=<extent_m>` — shows terrain at correct scale and orientation
- **Oblique**: use `Camera.001` / `ObliqueCam` — shows the scene from viewer perspective
- **Seam check**: top-down ortho at the near/far terrain boundary — look for elevation discontinuities

## Notes

- Long renders block the MCP thread. The connection will time out — this is expected. Wait, then retry with a status-check call.
- For preview renders during development, use resolution 640×360 or lower.
- `scene.eevee.taa_render_samples = 64` for final; `= 8` for fast preview.

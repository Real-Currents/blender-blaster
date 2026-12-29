---
name: blender-blast-render
description: "Render stills and animation sequences to file, including VR180 stereo fisheye/equirect. Never triggers live viewport render. ALL rendering must use mcp_blender_execute_blender_code; blender -b is forbidden. Produces native SBS VR180 output only (no separate L/R files). Encodes with ffmpeg."
version: 2.0.0
argument-hint: [world-name] [--blend PATH] [--out-dir PATH] [--still] [--anim] [--frames START-END] [--res WxH] [--fps N] [--ffmpeg-encode] [--vr180 fisheye|equirect]
allowed-tools: Read Write Glob Bash(ls *) Bash(ffmpeg *) Bash(ffprobe *) Bash(hermes *)
context: fork
agent: blender-blast-render
---

Render output from a Blender scene for world `$0`.

**CRITICAL — NEVER use `blender -b` headless CLI for rendering.** The user explicitly forbids it: "You should ALWAYS use mcp_blender_execute_code and NEVER use `blender -b ...`". Always render via `mcp_blender_execute_blender_code`. This keeps renders visible in the user's Blender GUI and matches the reference `Lake_Champlain.blend` workflow.

**CRITICAL — VR180 output must be a SINGLE combined SBS image per frame.** Do not render separate `frame_####_L.png` / `frame_####_R.png` files and do not ffmpeg `hstack` them. Use Blender's native multiview SBS output. The correct combined output is `frame_####.png` at 4096×2048 (2048×2048 per eye).

## Instructions

**NEVER** set `space.shading.type = 'RENDERED'` or trigger viewport rendering with heavy assets loaded. This can crash the system via VRAM exhaustion. See `.claude/rules/blender.md §2`.

## MCP Renders: Show the Result in the Rendering Workspace

Users watch renders live in the GUI — a PNG silently written to disk is invisible to them. Every MCP-triggered render should surface in the Rendering workspace when practical:

```python
bpy.context.window.workspace = bpy.data.workspaces.get('Rendering', bpy.context.window.workspace)
```

Full-res single frames (~35s+) exceed the MCP call timeout — drop `scene.render.resolution_percentage = 50` for MCP previews and restore it to 100 before any sequence or final video output. Never use reduced resolution for final delivery.

Always render to file:

```python
import bpy

scene = bpy.context.scene
scene.render.resolution_x = <width>
scene.render.resolution_y = <height>
scene.render.resolution_percentage = 100
scene.render.filepath = "<out_path>"
scene.render.image_settings.file_format = 'PNG'
scene.camera = bpy.data.objects["<camera_name>"]

vp = bpy.data.objects.get("VideoPlane")
if vp: vp.hide_render = True

bpy.ops.render.render(write_still=True)
print(f"Still written to {scene.render.filepath + '.png'}")
```

### Animation Sequence

```python
import bpy

scene = bpy.context.scene
scene.frame_start = <start>; scene.frame_end = <end>
scene.render.filepath = "<out_dir>/frame_####"
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_depth = '8'

# Native SBS stereo output
scene.render.use_multiview = True
scene.render.views_format = 'STEREO_3D'
scene.render.image_settings.views_format = 'STEREO_3D'
scene.render.image_settings.stereo_3d_format.display_mode = 'SIDEBYSIDE'

bpy.ops.render.render(animation=True)
print(f"Animation rendered to {scene.render.filepath}")
```

### Long Sequences: MCP 5-Frame Chunks (CLI forbidden)

Animation sequences block the MCP thread and time out. Render in 5-frame chunks via `mcp_blender_execute_blender_code`. Do not use `blender -b`.

For each chunk:
- Determine the next start frame by checking the output directory for existing `frame_####.png` files.
- Set `scene.frame_start` and `scene.frame_end` to cover exactly 5 frames.
- Save the .blend file before rendering (`bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)`).
- Call `bpy.ops.render.render(animation=True)` — it will likely timeout at 300s, but Blender keeps rendering in its main thread.
- Wait, reconnect, verify frames on disk, then start the next chunk.

Example chunk setup:

```python
import bpy, os, glob

scene = bpy.context.scene
render_dir = "<out_dir>"

existing = sorted(
    int(os.path.basename(f).split('_')[-1].split('.')[0])
    for f in glob.glob(os.path.join(render_dir, "frame_*.png"))
)
last = existing[-1] if existing else 0
start = last + 1
end = min(start + 4, <total_frames>)

scene.frame_start = start
scene.frame_end = end
scene.render.filepath = f"{render_dir}/frame_####"
scene.render.use_file_extension = True
scene.render.image_settings.file_format = 'PNG'
scene.render.use_multiview = True
scene.render.views_format = 'STEREO_3D'
scene.render.image_settings.views_format = 'STEREO_3D'
scene.render.image_settings.stereo_3d_format.display_mode = 'SIDEBYSIDE'

bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
bpy.ops.render.render(animation=True)
print(f"Rendered chunk {start}-{end}")
```

For fully autonomous multi-hour chunk rendering, dispatch a background subagent or use `cronjob(...)`; if using cron, ensure it pauses itself on completion so it does not burn credits indefinitely.

### Review BEFORE Encoding (gate)

Frames must pass `blender-blast-review` frame-spread inspection before ffmpeg runs — a 300-frame sequence was once encoded with a broken (~40° FOV) fisheye that inspection would have caught. Check first/25%/50%/75%/last frames; for animated water also run the PSNR motion check.

### FFmpeg encode (run after frames pass review)

**`-framerate` MUST equal `scene.render.fps` — read it, never assume** (a 30fps scene shipped at 24fps once). Also verify `-start_number` against the files on disk.

**Encode directly from the single-image SBS sequence. Do not use `hstack`.**

```bash
ffmpeg -y -framerate <scene_fps> -start_number <first_frame> \
  -i "<out_dir>/frame_%04d.png" \
  -c:v libx265 -preset slow -crf 18 -pix_fmt yuv420p10le \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -tag:v hvc1 -movflags +faststart \
  "<out_dir>/<world_name>_vr180.mp4"
```

After encoding, `ffprobe` the result and sanity-check fps and bitrate. **A suspiciously small file is a content symptom** (CRF gives few bits to large flat/blown-out zones), not a compression win — see `.claude/rules/blender.md §18`.

**CRITICAL — `+faststart` moov atom corruption.** If another process reads the output file while ffmpeg is still writing it, the second-pass moov atom relocation can fail silently. Encode to a temp file and remux:

```bash
ffmpeg -y -framerate <fps> -start_number 1 \
  -i "<dir>/frame_%04d.png" \
  -c:v libx265 -preset medium -crf 18 -pix_fmt yuv420p10le \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -tag:v hvc1 "<output>_tmp.mp4"

ffmpeg -y -i "<output>_tmp.mp4" -c copy -movflags +faststart "<output>.mp4"
rm "<output>_tmp.mp4"
```

## VR180 Stereo Output (`--vr180`)

Camera contract (see `.claude/rules/blender.md §17`):
- Cycles `PANO` camera; stereo `use_multiview=True, views_format='STEREO_3D', image_settings.views_format='STEREO_3D', stereo_3d_format.display_mode='SIDEBYSIDE'`; square per-eye resolution (2048×2048 → 4096×2048 SBS)
- `fisheye`: `FISHEYE_LENS_POLYNOMIAL` requires `sensor_width = 2 × r_edge` solved from the K polynomial (Blender default Ks @180° → **201.7 mm**, NOT the 36 mm default which yields ~40° FOV). `FISHEYE_EQUISOLID` is the no-calibration alternative. **Render one test frame first — a true fisheye is a circular image with black corners.**
- `equirect`: `panorama_type='EQUIRECTANGULAR'` with ±90° lat/lon. Switchable per-render via MCP:
  ```python
  import bpy
  bpy.data.scenes['<S>'].camera.data.panorama_type = 'EQUIRECTANGULAR'
  bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
  ```

Delivery metadata:
- **equirect** → inject spherical metadata for Quest auto-detection: `python -m spatialmedia -i in.mp4 out.mp4 --stereo=left-right`
- **fisheye** → no metadata standard exists; rely on filename convention (`_fisheye180_3dh`) + manual player mode. Commercial VR180 fisheye files ship metadata-free.

## Verification Renders

- **Top-down ortho**: use `TopCam` (or create one), `cam.data.type='ORTHO'`, `ortho_scale=<extent_m>` — shows terrain at correct scale and orientation
- **Oblique**: use `Camera.001` / `ObliqueCam` — shows the scene from viewer perspective
- **Seam check**: top-down ortho at the near/far terrain boundary — look for elevation discontinuities

## Notes

- Long renders block the MCP thread. The connection will time out — this is expected. Wait, then verify frames on disk before continuing.
- Always save the .blend file before rendering after any material/scene change.
- For preview renders during development, use resolution 640×360 or lower.
- `scene.eevee.taa_render_samples = 64` for final; `= 8` for fast preview.

## Truth / Scene Render Pairs (benchmarking against footage)

Used by `blender-blast-integrate`:

- Render truth and scene at the **same** frame, camera, per-eye resolution, samples and view transform. Only the content differs.
- Scene render: `VideoPlane.hide_render = True`. Restore it to False afterwards, and save only after restoring.
- Truth render via a camera-coincident plane: store `vp.matrix_world` before moving it and restore it exactly (<1e-6). `cc_bench/work/make_truth.py` does NOT restore it. Never save in truth mode.
- An MCP render call blocks ~150 s and then times out while Blender keeps rendering. Poll for the PNG on disk (`Image.verify()`), and never re-issue the call.

### Iteration 9 measurements (2026-11-16)

- **Truth footprint from alpha.** With `film_transparent = True` and `color_mode = 'RGBA'`, the plane-only truth render's alpha is the footprint, BUT the area outside the fisheye image circle comes out opaque black. AND the alpha mask with the circle (r < 0.493 × eye size), or the mask covers 34% of the eye instead of 13%.
- **Timing.** Cycles 8 spp, 1024² per eye SBS: ~35–40 s per frame. A two- or three-variant sweep in one MCP call times out but finishes; poll for the LAST PNG.
- **Run the plane-on guard BEFORE saving.** One round was saved and then failed its seam check, so it had to be re-saved at the previous state.
- **To revert rejected rounds, reload the last verified checkpoint.** This is clean only when the file is dirty with nothing but your own rejected edits. Say so in the payload.

### Iteration 10 measurements (2026-11-16)

- **Deleting datablocks used by a render can crash the next render.** After a probe render with a temporary sphere, material and loaded EXR that were then removed (`persistent_data` was off), the next scene render SEGFAULTED in a TBB worker (`/tmp/<blend>.crash.txt`). After any render that uses temporary datablocks, reload the file (it's clean if you never saved the temps) before rendering again.
- **Make the liveness diff a habit.** It caught a no-op (a coverage edit masked by a `max()` term): pixel-identical, so not a real "no gain".

### Iteration 11 measurements (Lake Champlain, 2026-11-16)

- **Delivery cost on this machine (RTX 4070 Laptop 8 GB, Lake Champlain bench, iteration 15).** VR180 SBS 4096×2048, Cycles fisheye, 8 spp adaptive + OIDN, VideoPlane on: 100.7 s/frame fresh, ~90 s with `use_persistent_data` (identical pixels, mean |d| 0.000); 2048×1024 SBS 43 s. Splitting by resolution: ~24 s fixed per frame, ~76 s pixel work at full size. 2430 frames (27 s at 90 fps) ≈ 61 h with persistent data, ≈ 26–29 h at half size. Time one frame at the delivery settings before quoting any sequence.
- **Mono = left eye when the stereo pivot is LEFT.** `use_multiview = False` renders the camera itself: window-alone truth mean diff 9e-6 against the stereo left half, identical score. Cost at 1024 px, 8 spp: scene 37 s/frame, plane-alone truth 11 s/frame. Use mono for scoring sequences; keep stereo for delivery.
- **A render border isn't free accuracy-wise.** Bordering to the window bbox + 16 px changed the score by −0.0015 (sampling differs) and saved only 28% (27 s vs 37.5 s). The terrain BVH and scene sync dominate.
- **Long batches through MCP:** the call times out after ~2 min but the render loop keeps running. Write outputs (and a `_done.json` marker) to disk, skip frames already on disk so a batch can resume, and wait on the marker.

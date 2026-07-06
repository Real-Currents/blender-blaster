---
name: blender-blast-render
description: "Render stills and animation sequences to file, including VR180 stereo fisheye/equirect. Never triggers live viewport render. Shows MCP renders in the Rendering workspace, renders animation sequences via MCP in 5-frame chunks, and encodes with ffmpeg (fps-matched, VR metadata). NEVER use `blender -b` headless CLI — always use mcp_blender_execute_blender_code."
version: 1.0.0
---
Render output from a Blender scene for world `$0`.

## Instructions

**NEVER** set `space.shading.type = 'RENDERED'` or trigger viewport rendering with heavy assets loaded. This can crash the system via VRAM exhaustion. See `.claude/rules/blender.md §2`.

**CRITICAL — Recurring cron jobs must self-terminate.** Never leave a recurring cron job running after its work is done. LLM-driven `no_agent=false` cron ticks spawn a full agent session every time, burning OpenRouter credits indefinitely once the task completes. **Observed 2026-07-06:** a "Batch Render Chain" job exhausted OpenRouter credits this way. Prefer `no_agent=true` shell scripts with a done-marker, `cronjob(action='pause')` when an LLM agent finishes its task, or `terminal(background=True, notify_on_complete=True)` for bounded multi-hour work. See `.claude/rules/blender.md §19`.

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

Full-res single frames (~35s+) exceed the MCP call timeout — for MCP preview stills only, you may temporarily reduce `resolution_percentage` to avoid the timeout, but ALWAYS restore it to 100 before any animation sequence or video delivery. Never use reduced resolution for animation sequences or final video output. Full sequences never run through MCP: use the CLI (below).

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

### Pre-Flight: Verify Scene is VR180-Ready

Before rendering, inspect the scene via MCP to avoid re-discovering a configuration that's already set. Check these in a single `execute_blender_code` call:

- `scene.render.engine` — must be `'CYCLES'` (EEVEE does not support PANO cameras)
- `scene.camera.data.type` — must be `'PANO'`
- `scene.camera.data.panorama_type` — `'FISHEYE_LENS_POLYNOMIAL'` (or `'FISHEYE_EQUISOLID'`)
- `scene.camera.data.sensor_width` — must be `~201.7` for polynomial fisheye at 180° (NOT the 36mm default)
- `scene.camera.data.fisheye_fov` — should be `pi` (3.14159...) for 180°
- `scene.render.use_multiview` — must be `True`
- `scene.render.views_format` — must be `'STEREO_3D'`
- `scene.render.image_settings.stereo_3d_format.display_mode` — must be `'SIDEBYSIDE'`
- `scene.render.fps`, `frame_start`, `frame_end`, `resolution_x/y`, `resolution_percentage`

If any of these are wrong, fix them before rendering. If the scene is already configured (common when iterating), skip straight to the test-frame render.

**CRITICAL — Read the actual reference .blend file, never fabricate "should be" values.** When comparing render settings between .blend files, ALWAYS read the reference file programmatically via `execute_blender_code_for_cli` (for a file on disk) or `execute_blender_code` (for the open file). Never state "should be X" without having read the actual reference file in the current session. A previous session fabricated resolution/fps/codec values (claiming 8192×2048, 30fps, HEVC, multiview) that came from nowhere — the user caught it and said "why are you still making shit up?" The correct reference values for Lake Champlain are in `Lake_Champlain.blend` at `src/assets/`. Read THAT file, report what it actually says, and sync the detail file to match. Do not rely on memory entries or previous-session claims for render property values.

**CRITICAL — Find the correct file path before reading.** The same session that fabricated values also read a `Lake_Champlain.blend` at the WRONG PATH (`xr-experiential-baselines/public/assets/videos/`) instead of the correct one (`webxr-champlain-portal/src/assets/`). This produced wrong settings (1920×1080, 24fps, EEVEE, no multiview) that were confidently presented as the reference. The user's screenshot showed the real file open at `src/assets/Lake_Champlain.blend` with settings 2048×2048, 30fps, CYCLES, multiview+spherical stereo. Always verify the file path exists and matches what the user has open before reading it. When in doubt, `find` for all `.blend` files and read each one to identify the correct reference by matching the user's description or screenshot. The user said "The reference is Lake_Champlain.blend and not bullshit that you made up during the previous session. Read the reference, please" — this happened after TWO rounds of fabricated values.

**CRITICAL — Sync ALL scene properties, not just render settings.** When syncing a detail file to a reference, check these categories:
1. **Render properties** (resolution, fps, frame range, engine, multiview, spherical stereo, color mode, filepath)
2. **Camera data properties** (type PERSP→PANO, panorama_type, sensor_width/height, fisheye_fov, fisheye_polynomial_k0–k4, stereo interocular/convergence) — a detail file may still have a plain PERSP camera with 36mm sensor instead of the reference's PANO fisheye with 201.7mm sensor
3. **World/HDRI nodes** (environment texture image, mapping rotation, background strength — a detail file may have a gray ColorRamp/gradient instead of the reference's HDRI sky, producing a flat gray sky)
4. **Cycles samples** (match the reference file's `cycles.samples`, not what you think is "fast enough")
All four categories diverged independently in the Lake Champlain detail file. Each required a separate read-and-sync pass. The user discovered each one by looking at the Blender UI and asking "why is the sky still gray?" and "why are all the images rendered a different resolution."

### Syncing World/HDRI Between Blend Files

**Reading World settings from a reference .blend (headless inspection is OK):**
`blender -b <reference.blend> -P <inspect_script.py>` is fine for *reading* scene data — the prohibition on `blender -b` is specifically for *rendering*, not inspection. Use this to read World node trees, light settings, and view settings from the comp/reference file without opening it in the GUI.

**Blender 5.1 World node API pitfalls (cost 3 failed inspection attempts in one session):**
- `ShaderNodeBackground.strength` does NOT exist as an attribute — it's an input: `node.inputs['Strength'].default_value`
- `ShaderNodeMapping` has NO `.rotation` attribute — use `node.inputs['Rotation'].default_value` (or `node.inputs[2].default_value`)
- `ShaderNodeMapping` inputs are indexed: `[0]=Vector, [1]=Location, [2]=Rotation, [3]=Scale`
- `World.use_nodes` works but is deprecated (Blender 6.0 removal warning) — check `world.node_tree` instead

**Applying World/HDRI settings to a module via MCP:**
When the user asks you to "add the same sky environment from file A to file B," the procedure is:
1. Read the reference file's World node tree headlessly (`blender -b -P`): get node types, connections, HDRI image path, Mapping scale, Background color/strength, Sun light settings, and view transform/exposure/look.
2. Read the target file's current World node tree (via MCP if open, or headless if not).
3. Via MCP `execute_blender_code`: remove nodes that don't exist in the reference (e.g. Sky Texture), add missing nodes (e.g. TexCoord, Mapping, Environment Texture), load the HDRI image, reconnect the node chain, and update Sun light + view settings to match.
4. See `references/world-hdri-sync.md` for the full code template and a worked example.

**CRITICAL — Never lower render quality settings for speed.** This includes resolution_percentage (already covered above) AND Cycles samples AND any other quality-affecting setting. The user caught a session that lowered `cycles.samples` from the file's value to 8 "for speed" and said: "Remember that I already told you to never make adjustments for the sake of speed?" The correct samples value is whatever the reference file (`Lake_Champlain.blend`) uses — read it and match it. If the reference uses 8 samples, use 8. If it uses 4096, use 4096. Do not decide on your own what's "fast enough."

**CRITICAL — Do not change object transforms the user has set.** When the user says they have something "set perfectly," do not touch its location, rotation, or scale — only modify material/shader/settings. This applies to `lc_water` position in `Lake_Champlain_detail.blend` and any other object the user explicitly positions.

**CRITICAL — Camera Z must be above water plane Z.** If the scene has an Ocean Modifier water plane, the camera Z must be ABOVE the water surface Z. A camera at Z=1.67 with a water surface at Z=2.5 produces an entirely underwater render (avg brightness ~11/255, vision analysis reports "underwater scene with caustics"). Always verify: `cam.location.z > water_plane_world_z`. The water plane world Z = instance Empty Z + local Z offset (check via `bpy.data.objects['WaterPlane'].matrix_world.translation.z`). If the camera is below, raise it before rendering. This wasted a full 25-minute 60-frame test render in one session.

### Blender 5.1 Stereo API Pitfalls

When configuring VR180 stereo programmatically, several attributes differ from older Blender versions:

- **`scene.render.stereo_mode` does NOT exist.** The SBS mode is set via `scene.render.image_settings.stereo_3d_format.display_mode = 'SIDEBYSIDE'` (NOT `'SIDEBYEYE'` — the enum is `SIDEBYSIDE`).
- **`scene.render.use_spherical_stereo` is read-only.** It auto-enables when the camera is `PANO` + `use_multiview=True`. Do not try to set it.
- **`bpy.ops.file.reload()` does not exist** in Blender 5.1. To reload linked libraries after editing a module, just call `bpy.ops.wm.open_mainfile(filepath=...)` — it re-reads all linked `.blend` files automatically. Or iterate `bpy.data.libraries` and call `lib.reload()` on each.
- **VR180 camera setup (complete):**
  ```python
  scene.render.engine = 'CYCLES'
  scene.cycles.device = 'GPU'
  scene.cycles.samples = 8
  scene.cycles.use_denoising = True
  scene.render.resolution_x = 2048
  scene.render.resolution_y = 2048  # square per-eye → 4096×2048 SBS total (NOT 8192×2048)
  scene.render.resolution_percentage = 100  # ALWAYS 100. Never deliver or test at reduced resolution.
  scene.render.fps = 30
  cam.data.type = 'PANO'
  cam.data.panorama_type = 'FISHEYE_LENS_POLYNOMIAL'
  cam.data.sensor_width = 201.7  # 180° FOV
  scene.render.use_multiview = True

  # === OPTION A: Separate L/R files (for ffmpeg hstack pipeline) ===
  scene.render.views_format = 'MULTIVIEW'
  scene.render.image_settings.views_format = 'INDIVIDUAL'
  scene.render.views[0].use = True  # left
  scene.render.views[1].use = True  # right
  # Produces: frame_NNNN_L.png (2048×2048), frame_NNNN_R.png (2048×2048)

  # === OPTION B: Combined SBS output (single image per frame) ===
  # scene.render.views_format = 'STEREO_3D'
  # scene.render.image_settings.views_format = 'STEREO_3D'
  # scene.render.image_settings.stereo_3d_format.display_mode = 'SIDEBYSIDE'
  # Produces: frame_NNNN.png (2048×4096 SBS)
  ```
  **Always use Option A** when the ffmpeg hstack pipeline is the downstream encoding step, since hstack expects separate L/R inputs.
- **CLI render produces separate L and R frames:** `frame_0001L.png` and `frame_0001R.png`. These are NOT SBS-combined. To produce a single SBS video, either use the CLI `-F PNG` (produces separate L/R) and combine with ffmpeg, or render directly from Blender GUI with the stereo3d format set to SIDEBYSIDE (produces combined SBS PNGs). The CLI `-a` flag with multiview produces separate per-eye files.
  - **Per-eye resolution equals the full render resolution.** When `resolution_x=2048, resolution_y=2048` with stereo SBS, each eye PNG is 2048×2048. The hstacked SBS video is therefore 4096×2048. This is the correct VR180 delivery resolution. **NEVER use `resolution_x=4096` — that produces 8192×2048 SBS which the user has explicitly forbidden.** The reference file (`Lake_Champlain.blend`) uses 2048×2048.

  **CRITICAL — Two settings control stereo output format (Blender 5.1).** `scene.render.views_format` and `scene.render.image_settings.views_format` are DIFFERENT properties that must be set together:
  - `scene.render.views_format`: `'STEREO_3D'` or `'MULTIVIEW'` — controls the multiview mode
  - `scene.render.image_settings.views_format`: `'STEREO_3D'` or `'INDIVIDUAL'` — controls the OUTPUT FORMAT (combined vs separate files)

  For **separate L/R files** (`frame_NNNN_L.png` + `frame_NNNN_R.png`, each 2048×2048) needed by the ffmpeg hstack pipeline:
  ```python
  scene.render.views_format = 'MULTIVIEW'
  scene.render.image_settings.views_format = 'INDIVIDUAL'
  # Views must be configured with filename suffixes:
  # scene.render.views[0].file_suffix = '_L'  (left)
  # scene.render.views[1].file_suffix = '_R'  (right)
  ```

  For **combined SBS output** (single `frame_NNNN.png` at full SBS resolution):
  ```python
  scene.render.views_format = 'STEREO_3D'
  scene.render.image_settings.views_format = 'STEREO_3D'
  scene.render.image_settings.stereo_3d_format.display_mode = 'SIDEBYSIDE'
  ```

  **Pitfall:** Setting only `scene.render.views_format = 'MULTIVIEW'` WITHOUT `scene.render.image_settings.views_format = 'INDIVIDUAL'` produces combined SBS images (e.g. `frame_0630.png` at 2048×4096) instead of separate `_L`/`_R` files. This was discovered during batch rendering when existing frames 0-629 were separate L/R (4.4 MB each) but new frames 630+ came out as combined SBS (8.9 MB each) — the `image_settings.views_format` was still `'STEREO_3D'` from a previous session's settings. Always verify BOTH properties when resuming a batch render, and check the first output frame's dimensions/naming against existing frames before proceeding with the full chunk.

  **Pitfall:** `scene.render.image_settings.stereo_3d_format.interlace_type` only accepts `'ROW_INTERLEAVED'`, `'COLUMN_INTERLEAVED'`, `'CHECKERBOARD_INTERLEAVED'` — NOT `'ROW'`. Attempting to set `interlace_type = 'ROW'` raises a TypeError.

  **Combining separate L/R frames into SBS video with ffmpeg hstack:**
  ```bash
  ffmpeg -y -framerate <scene_fps> \
    -i "<dir>/frame_%04d_L.png" \
    -framerate <scene_fps> \
    -i "<dir>/frame_%04d_R.png" \
    -filter_complex "[0:v][1:v]hstack=inputs=2" \
    -fps_mode cfr \
    -c:v libx264 -pix_fmt yuv420p -crf 18 -preset fast \
    -r <scene_fps> -movflags +faststart \
    "<output>.mp4"
  ```
  **CRITICAL — `-fps_mode cfr` (after `-filter_complex`, before `-c:v`) is REQUIRED.** Without it, the `hstack` filter combined with ffmpeg's default `-vsync auto` silently drops 12–36 frames from a 900-frame encode (900→884). The `duration` field in ffprobe is NOT reliable for detecting this — it shows 30.0s even with 884 frames. Always verify with `ffprobe -count_frames -show_entries stream=nb_read_frames`. See `blender-blast-batch-render/references/final-encoding-pipeline.md` failure mode #6 for full diagnostics. NOTE: `-fps_mode cfr` and `-r` together work fine (CFR + explicit output framerate); the contradictory error only occurs with VFR modes.
  **Pitfall:** Blender multiview writes `frame_NNNN_L.png` / `frame_NNNN_R.png` — there IS an underscore before the `L`/`R` view suffix. The ffmpeg `-i` pattern must be `frame_%04d_L.png`, NOT `frame_%04dL.png` (which matches zero files silently). Same for the HEVC SBS encode below.
  **Pitfall:** Without `-r <scene_fps>` on the output, ffmpeg may infer a wrong framerate (e.g. 150fps instead of 30fps) from the PNG sequence timing. Always set `-r` explicitly on output when using hstack. Also, `-framerate` must be specified before EACH input that needs it — it's a per-input option, not global.

### Long Sequences: MCP Chunked Rendering

**CRITICAL — NEVER use `blender -b` headless CLI for rendering.** The user has explicitly forbidden this: "You should ALWAYS use mcp_blender_execute_code and NEVER use `blender -b ...`". Always render via `mcp_blender_execute_blender_code` (the MCP Blender connection). This keeps the render visible in the user's Blender GUI, lets the render preview timer show each frame, and lets the user watch progress in real time.

**The problem:** `bpy.ops.render.render(animation=True)` for a full 900-frame sequence blocks the MCP connection and times out at 300s (~40s/frame × 8 samples = ~10 frames per 300s window).

**The solution: Render in 5-frame chunks.** The user explicitly directed this: "render in chunks of 5 frames."

```python
import bpy, os, glob

sc = bpy.context.scene
render_dir = "<out_dir>"
sc.render.filepath = f"{render_dir}/frame_"

# Determine where to resume from (check existing frames on disk)
existing = sorted(glob.glob(os.path.join(render_dir, "frame_*.png")))
last_done = -1
for f in existing:
    fname = os.path.basename(f)
    try:
        num = int(fname.replace("frame_", "").split("_")[0])
        if num > last_done:
            last_done = num
    except:
        pass

start = last_done + 1
end = min(start + 4, sc.frame_end)  # 5-frame chunk

sc.frame_start = start
sc.frame_end = end
bpy.ops.render.render(animation=True)

result = {"start": start, "end": end, "frames_rendered": end - start + 1}
```

**Chunking workflow:**
1. Call `mcp_blender_execute_blender_code` with the 5-frame chunk code above
2. If it times out, reconnect — the render continues in Blender's main thread
3. Wait for the MCP connection to come back, then check which frames completed
4. Resume from the last completed frame + 1 with the next 10-frame chunk
5. Repeat until all 900 frames are done

**MCP timeout behavior:** When `bpy.ops.render.render(animation=True)` is called via MCP, Blender's main thread is blocked for the duration of the render. The MCP connection may time out (300s), but the render continues in Blender. When the render finishes, MCP calls will succeed again. Do NOT kill the Blender process or start a new render — just wait and reconnect.

**Typical per-frame times** (Cycles GPU, stereo SBS fisheye, denoising):
- 50% res (1024×1024/eye, 4 tiles/eye): ~18s/frame at 22 samples; ~15s at 8 samples
- 100% res (2048×2048/eye, 16 tiles/eye): ~40s/frame at 8 samples (~2.6 min)
- A 900-frame full-res sequence = ~8.75 hours; plan accordingly.

**Render preview timer:** Register a timer that polls the render output directory every 2 seconds and displays the latest frame in the Rendering workspace's Image Editor. This lets the user watch progress live. See `blender-blast-monitor` skill for the timer code.

**NEVER deliver a video at reduced resolution.** The `resolution_percentage` knob is for MCP single-frame preview stills only (and even then, only when the MCP call would timeout) — the final encoded video must always be at full resolution (2048×2048 per eye = 4096×2048 SBS for VR180, matching the reference `Lake_Champlain.blend`). A user caught a 2048×1024 delivery (50% res) that should have been 4096×2048 — this is a hard rule, not a preference. **Never set `resolution_x=4096` — that produces 8192×2048 SBS which is wrong.**

**Time is NOT a parameter to optimize.** Never cut corners, reduce resolution, or skip steps to "save time." The user has explicitly stated this. A 25-minute test render at 50% res that has to be re-rendered at 100% costs MORE time than just rendering at 100% from the start. Always render at `resolution_percentage = 100`.

### Review BEFORE Encoding (gate)

Frames must pass `blender-blast-review` frame-spread inspection before ffmpeg runs — a 300-frame sequence was once encoded with a broken (~40° FOV) fisheye that inspection would have caught. Check first/25%/50%/75%/last frames; for animated water also run the PSNR motion check.

### FFmpeg encode (run after frames pass review)

**`-framerate` MUST equal `scene.render.fps` — read it, never assume** (a 30fps scene shipped at 24fps once). Also verify `-start_number` against the files on disk.

```bash
# standard preview/delivery
ffmpeg -y -framerate <scene_fps> -start_number <first_frame> \
  -i "<out_dir>/frame_%04d.png" \
  -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart \
  "<out_dir>/<world_name>_anim.mp4"
```

After encoding, `ffprobe` the result and sanity-check fps and bitrate. **A suspiciously small file is a content symptom** (CRF gives few bits to large flat/blown-out zones), not a compression win — see `.claude/rules/blender.md §18`.

**CRITICAL — `+faststart` moov atom corruption.** If another process reads the output file while ffmpeg is still writing it (e.g. a GLM review script launched in parallel, or a cron polling script), the second-pass moov atom relocation can fail silently. ffmpeg reports exit 0 but the file is unplayable (`ffprobe: "moov atom not found"`). Two-step workaround:

```bash
# Step 1: Encode WITHOUT +faststart to a temp filename
ffmpeg -y -framerate <fps> -start_number 1 \
  -i "<dir>/frame_%04d.png" \
  -c:v libx265 -preset medium -crf 18 -pix_fmt yuv420p10le \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -tag:v hvc1 \
  "<output>_tmp.mp4"

# Step 2: Remux with +faststart to the final filename
ffmpeg -y -i "<output>_tmp.mp4" -c copy -movflags +faststart "<output>.mp4"
rm "<output>_tmp.mp4"
```

Never launch GLM video review (`npx tsx scripts/review_final_vr180.ts`) or any process that reads the output MP4 until the encode is fully complete and `ffprobe` confirms a valid moov atom. The `-y` (overwrite) flag on the second step prevents "File already exists. Overwrite? [y/N]" interactive prompts from hanging the process.

**CRITICAL — `-y` flag on ALL ffmpeg calls in non-interactive scripts.** Without `-y`, ffmpeg prompts "File already exists. Overwrite? [y/N]" and in a non-interactive context (cron job, background script, no_agent shell) the prompt reads "N" and ffmpeg exits without writing. The script continues merrily, reports "sent" to Discord, but the video file is stale or missing. This happened twice in one session before being caught. Always use `ffmpeg -y` in any script that runs without a human at the terminal.

**`hermes send` MEDIA: syntax.** The `MEDIA:<path>` token must be embedded inside the message text string, not passed as a separate positional argument. `hermes send --to discord:#general "MEDIA:/path/file.mp4"` alone fails with "No deliverable text or media remained after processing". It needs surrounding text: `hermes send --to discord:#general "Here is the video: MEDIA:/path/file.mp4"`. Passing `"MEDIA:..."` as a second positional argument after the message also fails — `hermes send` takes only one positional message argument.

## VR180 Stereo Output (`--vr180`)

Camera contract (see `.claude/rules/blender.md §17`):
- Cycles `PANO` camera; stereo `use_multiview=True, views_format='STEREO_3D', stereo_mode='SIDEBYSIDE'`; square per-eye resolution (2048×2048 → 4096×2048 SBS)
- `fisheye`: `FISHEYE_LENS_POLYNOMIAL` requires `sensor_width = 2 × r_edge` solved from the K polynomial (Blender default Ks @180° → **201.7 mm**, NOT the 36 mm default which yields ~40° FOV). `FISHEYE_EQUISOLID` is the no-calibration alternative. **Render one test frame first — a true fisheye is a circular image with black corners.**
- `equirect`: `panorama_type='EQUIRECTANGULAR'` with ±90° lat/lon. Switchable per-render via MCP:
  ```python
  import bpy
  bpy.data.scenes['<S>'].camera.data.panorama_type = 'EQUIRECTANGULAR'
  ```

Encode (matches commercial Quest spatial films — HEVC Main10, BT.709, faststart):

```bash
ffmpeg -y -framerate <scene_fps> -start_number <first> -i "<dir>/frame_%04d.png" \
  -c:v libx265 -preset slow -crf 18 -pix_fmt yuv420p10le \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -tag:v hvc1 -movflags +faststart "<world>_vr180_<proj>.mp4"
```

Delivery metadata:
- **equirect** → inject spherical metadata for Quest auto-detection: `python -m spatialmedia -i in.mp4 out.mp4 --stereo=left-right`
- **fisheye** → no metadata standard exists; rely on filename convention (`_fisheye180_3dh`) + manual player mode. Commercial VR180 fisheye files ship metadata-free.

## Verification Renders

**CRITICAL — `render_viewport_to_path` renders the VIEWPORT, not the CAMERA.** The MCP tool `mcp_blender_render_viewport_to_path` captures whatever the 3D viewport is showing — which may be a different angle, zoom, or view mode than the camera. A user asked for "a single frame from the current camera position" and received a viewport screenshot showing a flat white water plane instead of the camera's perspective with wave displacement. For camera-based renders, ALWAYS use `bpy.ops.render.render(write_still=True)` inside `mcp_blender_execute_blender_code`:

```python
import bpy
scene = bpy.context.scene
scene.frame_set(<frame>)  # set to a frame with good displacement (e.g. 15)
scene.render.filepath = "/tmp/blender_mcp/<name>"
scene.render.image_settings.file_format = 'PNG'
bpy.ops.render.render(write_still=True)
# Result is at scene.render.filepath + ".png"
```

This renders from `scene.camera` at the specified frame, producing a true camera-perspective image. Only use `render_viewport_to_path` when you specifically want the viewport's current view (e.g. for UI screenshots or viewport lighting previews).

**ALWAYS save the .blend file after making changes via MCP.** The user has explicitly stated: "Yes, ALWAYS save changes to the scene." After any modification — material edits, World/HDRI sync, driver fixes, object additions — call `bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)` before doing anything else (rendering, reporting, etc.). Do not ask whether to save; just save.

- **Top-down ortho**: use `TopCam` (or create one), `cam.data.type='ORTHO'`, `ortho_scale=<extent_m>` — shows terrain at correct scale and orientation
- **Oblique**: use `Camera.001` / `ObliqueCam` — shows the scene from viewer perspective
- **Seam check**: top-down ortho at the near/far terrain boundary — look for elevation discontinuities

## Autonomous Post-Processing & Delivery (cron + `hermes send`)

**NOTE:** The polling patterns below were designed for `blender -b` CLI rendering, which the user has explicitly forbidden. All rendering must use MCP (`mcp_blender_execute_blender_code`). However, the post-processing pipeline (PSNR check, ffmpeg encode, Discord delivery) is still valid for use after MCP-rendered frames complete. The cron polling approach for milestone updates may still be useful if adapted to check frame counts on disk rather than `pgrep` for Blender CLI processes.

Long renders (hours) require the session to stay active across many MCP chunk calls. Progress updates can be sent via `hermes send --to discord:#general` between chunks.

**Script pattern** (`~/.hermes/scripts/<name>.sh`):

```bash
#!/bin/bash
RENDER_DIR="<out_dir>"
OUTPUT_MP4="<output.mp4>"
DONE_MARKER="/tmp/<name>_done"
DISCORD_TARGET="discord:#general"
EXPECTED_FRAMES=<N>

# Already processed? Stay silent (no_agent = empty stdout = no message)
if [ -f "$DONE_MARKER" ]; then exit 0; fi

FRAME_COUNT=$(ls "$RENDER_DIR"/frame_*.png 2>/dev/null | wc -l)

# Still rendering? Stay silent
if pgrep -f "blender -b.*<blend_name>.*-a" > /dev/null 2>&1; then exit 0; fi

# Render process gone but incomplete? Alert
if [ "$FRAME_COUNT" -lt "$EXPECTED_FRAMES" ]; then
    echo "RENDER_INCOMPLETE: $FRAME_COUNT/$EXPECTED_FRAMES frames"
    hermes send --to "$DISCORD_TARGET" "Render incomplete: $FRAME_COUNT/$EXPECTED_FRAMES frames"
    touch "$DONE_MARKER"; exit 0
fi

# All frames present — PSNR, encode, deliver
ADJ_PSNR=$(ffmpeg -i "$RENDER_DIR/frame_0001.png" -i "$RENDER_DIR/frame_0002.png" \
  -filter_complex psnr -f null - 2>&1 | grep -oP 'average:\K[0-9.inf]+')
# ... encode with ffmpeg, ffprobe sanity, then:
hermes send --to "$DISCORD_TARGET" "<report text>"
hermes send --to "$DISCORD_TARGET" "MEDIA:$OUTPUT_MP4"
touch "$DONE_MARKER"
```

**Cron job creation** (via `cronjob` tool):

```
action=create, no_agent=true, schedule='*/15 * * * *',
script='<filename>.sh'  # relative to ~/.hermes/scripts/
```

Key design points:
- `no_agent=true` — the script's stdout IS the delivery; empty stdout = silent (no Discord message)
- `DONE_MARKER` file prevents re-processing on subsequent ticks
- **Stale done-marker trap.** If the script runs, sets the done-marker, but then crashes or is killed during encoding (e.g. by a session crash), the marker blocks all future runs from re-processing. The output video stays stale. Always remove the done-marker before re-running post-processing after a crash, and verify the output file is valid with `ffprobe` before trusting a done-marker that was set by a previous (possibly failed) run.
- `pgrep -f "blender -b.*<blend>.*-a"` detects if the render process is still alive
- `hermes send --to discord:#general "MEDIA:<path>"` sends a file attachment
- Script filename must be relative to `~/.hermes/scripts/` for the cron tool
- Set `repeat` high enough to cover the expected render duration (e.g. 50 runs × 15min = 12.5h)

**CRITICAL — cron schedule format:** `15m` and `once in 15m` are ONE-SHOT, not recurring. A no_agent script job created with `schedule='15m'` runs once and marks itself `completed`. For a recurring polling job that checks every 15 minutes, use 5-field cron syntax: `schedule='*/15 * * * *'`. This was discovered the hard way — the polling job ran once, silently stopped, and no milestones or completion notification fired for hours.

**Milestone progress updates during long renders:** For multi-hour renders, users want to know progress. Add milestone checks inside the "still rendering" branch of the polling script:

```bash
# Milestone markers (one-shot each, touch file prevents repeat)
MILESTONE_50="/tmp/render_milestone_50"
MILESTONE_75="/tmp/render_milestone_75"
MILESTONE_90="/tmp/render_milestone_90"
M50=$((EXPECTED_FRAMES * 50 / 100))
M75=$((EXPECTED_FRAMES * 75 / 100))
M90=$((EXPECTED_FRAMES * 90 / 100))

if [ "$FRAME_COUNT" -ge "$M90" ] && [ ! -f "$MILESTONE_90" ]; then
    PCT=$((FRAME_COUNT * 100 / EXPECTED_FRAMES))
    hermes send --to "$DISCORD_TARGET" "Render progress: ${PCT}% (${FRAME_COUNT}/${EXPECTED_FRAMES}). Almost there!"
    touch "$MILESTONE_90"
elif [ "$FRAME_COUNT" -ge "$M75" ] && [ ! -f "$MILESTONE_75" ]; then
    # ... similar pattern for 75% and 50%
fi
```

Each milestone fires exactly once (marker file guard), then the script exits silently for subsequent ticks while the render continues.

**Discord file upload limit:** Bot uploads are capped at 25 MB (100 MB in Nitro-boosted servers). A 30s 4096×2048 HEVC video at CRF 18 can exceed this. Add a size check with CRF-28 re-encode fallback:

```bash
FILESIZE_BYTES=$(stat -c%s "$OUTPUT_MP4")
DISCORD_LIMIT=$((25 * 1024 * 1024))
if [ "$FILESIZE_BYTES" -gt "$DISCORD_LIMIT" ]; then
    # Re-encode with higher CRF to fit
    ffmpeg -y -i "$OUTPUT_MP4" -c:v libx265 -crf 28 -pix_fmt yuv420p10le \
      -tag:v hvc1 -movflags +faststart "/tmp/<name>_discord.mp4"
    hermes send --to "$DISCORD_TARGET" "Compressed video: MEDIA:/tmp/<name>_discord.mp4"
    hermes send --to "$DISCORD_TARGET" "Full-quality version preserved at: $OUTPUT_MP4"
else
    hermes send --to "$DISCORD_TARGET" "Final video: MEDIA:$OUTPUT_MP4"
fi
```

**Overnight gap detection:** If the machine sleeps/suspends during a long background render, frames stop being written but the Blender process survives (it resumes on wake). A ~7h gap between consecutive frame timestamps is a sleep indicator, not a crash — check whether the process is alive and the latest frame is recent before declaring a render stalled.

**Render interruption recovery:** If an MCP chunked render is interrupted (Blender crash, MCP disconnect, user stops), detect incomplete frames on disk and resume from the last completed frame + 1. The chunked rendering code above already handles this by checking existing frames on disk before each chunk. Do NOT use `blender -b` CLI to resume — use MCP with the chunked approach.

**CRITICAL — no_agent cron jobs have a 3-minute hard timeout.** A `no_agent=true` script job is killed after ~3 minutes. This is enough for polling (check frame count, send milestone) but NOT enough for ffmpeg encoding of a 900-frame 4096×2048 sequence (~2-4 min even at `-preset medium`). If the script starts encoding and hits the timeout, it gets killed mid-encode, the done-marker may or may not get set, and the output video is corrupt or missing. Two strategies:

1. **Split polling from encoding:** Use the cron job ONLY for polling + milestone updates + render-complete detection. When the render is done, have the cron script send a Discord notification ("render complete, starting encoding") and touch a separate marker file (e.g. `/tmp/<name>_ready_to_encode`). Then either (a) run encoding manually from the session, or (b) use a second cron job (or the same one with a branch) that detects the ready-marker and runs encoding — but even encoding alone can exceed 3 minutes for large sequences.

2. **Run encoding from the agent session:** After the cron job reports render completion (via Discord message), the agent (or user) manually runs the PSNR check + ffmpeg encode + ffprobe + Discord delivery from the session, where timeouts are much longer (600s for background terminal). This is the most reliable approach for large sequences.

Never rely on a no_agent cron job to complete an ffmpeg encode of more than ~50 frames at full resolution. The 3-minute limit is a hard wall.

**Full template script:** See `templates/long-render-poll-template.sh` for a complete, copy-and-fill polling script with milestone updates, PSNR check, HEVC encode, Discord 25MB fallback, and completion delivery. Note: the template includes encoding steps for completeness, but if the encode exceeds 3 minutes (likely for 100+ frames at full res), run encoding from the agent session instead of the cron job.

**Session handoff to Discord after delivery:** When the user wants to continue the conversation on Discord after the render pipeline completes, the delivery script can programmatically request a session handoff by writing `handoff_state='pending'` directly to `state.db`. See `references/session-handoff-via-state-db.md` for the technique and integration pattern.

## Output Path

**Rendered video outputs always go in `public/assets/renders/`, never directly in `public/assets/`.** This is a hard convention — the user corrected this explicitly. Frame sequences go in a subdirectory (e.g. `renders/Lake_Champlain_VR_180_fisheye/`), and the final encoded MP4 goes directly in `renders/`.

## Post-Render Delivery Order (CRITICAL)

When a render completes, follow this order — the user has explicitly stated it:

1. **Upload the video to Discord FIRST.** Always upload results immediately. Do not compress, crop, or downscale — upload the original full-resolution encode.
2. **Verify frame dimensions** (2048×2048 per eye for VR180 SBS).
3. **Run PSNR motion check** (adjacent + far frames).
4. **Encode to HEVC** (full resolution, no compression).
5. **Run GLM-5V-Turbo comparison** vs reference video.

Never reverse this order. The user wants to see the video result immediately — verification and analysis come after delivery, not before.

**CRITICAL — verify the upload actually landed before claiming it did.** Saying "Video uploaded above ✅" when no upload went through is a trust violation that forces the user to double-check your work. The `MEDIA:<path>` token in a Discord message is a delivery instruction, not a confirmation — if the file path is wrong, the file is too large, or the gateway silently drops the attachment, the message appears without the video and the user has no way to know it failed. After sending a `MEDIA:` message:
1. Check whether the file exists at the path you specified (`ls -la <path>`).
2. For Discord specifically, verify the bot's message actually contains an attachment (the Discord API returns attachment metadata; if using `hermes send`, check the command exit code and output for errors).
3. If the upload was via a cron script, check the script's stdout/stderr for delivery failure.
4. Never write "uploaded above ✅" or "video attached" in the same message as the `MEDIA:` token — wait until you have confirmation, or simply let the attachment speak for itself. If you're not sure it uploaded, say "attempting to upload" and verify on the next turn.
This happened in a real session: the agent reported a successful 9.8 MB HEVC video upload to Discord, but the file never appeared in the channel. The user had to ask "the video you said you uploaded does not appear anywhere in this Discord channel."

## Fetching External References (tutorials, docs)

When the user references a YouTube tutorial or external resource, check `~/.claude/settings.json` and `~/.hermes/config.yaml` for **MCP server configurations** before defaulting to the built-in Chromium browser tool. The user may have a Firefox MCP server or other browser backend configured. If the built-in browser times out on a JavaScript-heavy page (e.g. YouTube), alternatives:

1. `curl -s <url>` to extract page metadata (descriptions, titles) from the raw HTML
2. `yt-dlp --dump-json <url>` if installed (gives full video metadata + subtitles)
3. Check for a Firefox MCP server in the user's Claude/Hermes config
4. Use `web_search` to find blog posts or Stack Exchange summaries of the same technique

Never claim to have watched a video you couldn't actually load. Be upfront: "I couldn't load the video directly, here's what I found from the description and general knowledge of the technique." Presenting inferred knowledge as if it came from the source is a trust violation — the user will catch it and it damages the working relationship.

## Notes

- The MCP `execute_blender_code` tool has a 300s timeout. For animation sequences, render in 5-frame chunks (user's explicit directive). The render continues in Blender's main thread even if MCP times out — reconnect and check disk for completed frames. NEVER use `blender -b` CLI as an alternative — the user has explicitly forbidden it.
- **Render preview timer:** Register a `bpy.app.timers` callback that polls the render output directory every 2 seconds and loads the latest frame into the Image Editor in the Rendering workspace. This lets the user watch each frame appear as it renders. See `blender-blast-monitor` skill for the timer code.

**Batch render state file:** For cron-driven chunked rendering across sessions, see `references/batch-render-state-format.md` for the state file schema, resume verification protocol, and encoding pipeline.
- For preview renders during development, use resolution 640×360 or lower. **Delivery renders must be full resolution** — see the resolution rule above.
- `scene.eevee.taa_render_samples = 64` for final; `= 8` for fast preview.
- VR180 fisheye renders have large black-corner areas (outside the circular projection). CRF bitrates will be low (1–2 Mbps for 2048×1024 SBS at 50% res) — this is expected, not a content problem. See `§18` of blender-rules.md.
- `ffprobe` can be run via `execute_code` (Python subprocess) if the terminal tool is unavailable or blocked.
- **GLM-5V-Turbo video comparison payload limit:** The `compare_videos_glm.ts` script sends both videos as base64 data URLs in a single API call. Large reference videos (8+ MB) cause `SyntaxError: Unexpected end of JSON input` from the OpenRouter SDK. Fix: compress the *reference* video (not the render) before sending — scale to 640px wide, trim to 2s, CRF 28. The render video should never be compressed or downscaled. See `references/iter1-water-material-edits.md` for the full GLM comparison workflow.
- **Codec compatibility fallback.** HEVC (H.265) is the VR180 delivery codec, but not all desktop players support it. If the user reports the video won't play (e.g. VLC lacks HEVC decoding), re-encode to H.264: `ffmpeg -y -i <hevc.mp4> -c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p -movflags +faststart <h264.mp4>`. H.264 High profile is universally supported. The H.264 file will be ~50% larger than HEVC at the same CRF.
- **Discord file truncation on delivery.** Discord can silently truncate large file uploads — a 13MB video arrived as 6MB on the user's desktop, missing the moov atom and unplayable in VLC. If the user reports a corrupt download, re-upload the file. For files near the 25MB Discord limit, consider an H.264 re-encode (smaller at low CRF for flat content) or a file-sharing URL as fallback.
- **Water material reflection fix.** If water renders with zero reflections (flat, matte, non-reflective), check whether a Diffuse BSDF is mixed into the water shader — Diffuse BSDF cannot reflect anything. Replace it with a Glossy BSDF (roughness ~0.05), connect the Bump normal chain to it, and lower the Principled BSDF roughness to ~0.02. Also verify the World has an HDRI environment texture (not a gray ColorRamp gradient) — without HDRI, even a correct water shader has nothing to reflect. See `references/water-reflection-fix.md` for the full fix and node setup.
- **MCP chunked rendering.** The user explicitly forbade `blender -b` headless CLI rendering. Always use `mcp_blender_execute_blender_code`. For animation sequences, render in 5-frame chunks — the user's explicit directive. The MCP timeout is 300s; ~5 frames at 8 samples fits within this window. If MCP times out, the render continues in Blender's main thread — reconnect and check disk for completed frames, then resume from the next chunk.
- **Render preview timer for MCP renders.** Register a `bpy.app.timers` callback that polls the render output directory every 2 seconds and loads the latest frame into the Image Editor in the Rendering workspace. This lets the user watch each frame appear as it renders. See `blender-blast-monitor` skill for the timer code.
- **Scene property sync checklist.** When a detail file produces wrong renders, check ALL four categories: render settings, camera data (PANO/fisheye/sensor), World/HDRI nodes, and Cycles samples. Each can diverge independently. See the "Sync ALL scene properties" section above.
- **`blender -b` for inspection is OK.** The prohibition on `blender -b` is specifically for *rendering*. Using `blender -b <file.blend> -P <script.py>` to read scene data (World nodes, light settings, render properties) without opening the GUI is fine and fast. This is the standard way to inspect a reference file's settings without disrupting the user's Blender session.
- **Discord delivery of large renders.** A full 900-frame 4096×2048 HEVC render can be 100+ MB, far exceeding Discord's 25 MB limit. Create a Discord-friendly preview at reduced resolution: `ffmpeg -y -i <full.mp4> -vf "scale=1920:960" -c:v libx265 -preset medium -crf 28 -tag:v hvc1 -pix_fmt yuv420p -an <discord.mp4>`. A 30s 4096×2048 render compresses to ~8-9 MB at 1920×960 CRF 28. Upload this to Discord, then keep the full-res original at its path. See `references/world-hdri-sync.md` for World/HDRI sync procedure.

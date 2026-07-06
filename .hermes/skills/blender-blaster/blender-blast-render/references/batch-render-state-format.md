# Batch Render State File Format

When rendering long animation sequences (900 frames) via MCP chunked rendering, a state file tracks progress across cron invocations.

## File Location

`<project>/public/assets/renders/render_batch_state.json`

## Schema

```json
{
  "blend_file": "/path/to/scene.blend",
  "render_dir": "/path/to/renders/output_dir",
  "render_prefix": "frame_",
  "render_filepath_pattern": "frame_####",
  "scene": "SceneName",
  "total_frames": 900,
  "chunk_size": 5,
  "current_frame": 635,
  "fps": 30,
  "output_mp4": "/path/to/output.mp4",
  "status": "rendering",
  "discord_target": "discord:#general"
}
```

## Cron Job Workflow

1. Read state file
2. If `status == "done"`, exit silently
3. If `current_frame >= total_frames`, set `status = "done"`, run encoding pipeline, exit
4. Otherwise: set `frame_start = current_frame`, `frame_end = min(current_frame + chunk_size - 1, total_frames - 1)`, render via MCP
5. After render (or timeout): verify frames on disk, then update `current_frame += chunk_size`
6. Check for milestone crossings (50%, 75%, 90%) and report to Discord

## Resume Verification (CRITICAL)

Before rendering a chunk, **always verify the stereo output format matches existing frames on disk**:

```python
import os, glob
render_dir = state["render_dir"]
existing_L = sorted(glob.glob(os.path.join(render_dir, "frame_*_L.png")))
existing_R = sorted(glob.glob(os.path.join(render_dir, "frame_*_R.png")))
existing_combined = [f for f in sorted(glob.glob(os.path.join(render_dir, "frame_*.png")))
                     if not f.endswith("_L.png") and not f.endswith("_R.png")]
```

If existing frames use `_L`/`_R` suffixes (separate per-eye files), ensure BOTH:
- `scene.render.views_format = 'MULTIVIEW'`
- `scene.render.image_settings.views_format = 'INDIVIDUAL'`

If a previous run produced combined SBS frames (wrong format), delete them before re-rendering:
```python
for i in range(frame_start, frame_end + 1):
    f = os.path.join(render_dir, f"frame_{i:04d}.png")
    if os.path.exists(f):
        os.remove(f)
```

## MCP Timeout Handling

- `mcp_blender_execute_blender_code` times out at 300s
- For 5-frame chunks at ~60s/frame, this fits within the window (~300s)
- If timeout occurs, check disk for completed frames after a short wait (~30-60s)
- If frames are missing after 2+ minutes post-timeout, retry the same chunk
- The render may or may not continue in Blender's main thread after MCP timeout — verify on disk

## Encoding Pipeline (when all 900 frames complete)

```bash
# hstack L and R frames into SBS
ffmpeg -y -framerate 30 -i "<render_dir>/frame_%04d_L.png" \
  -framerate 30 -i "<render_dir>/frame_%04d_R.png" \
  -filter_complex "[0:v][1:v]hstack=inputs=2" \
  -c:v libx265 -preset medium -crf 18 -pix_fmt yuv420p10le \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -tag:v hvc1 "<output_mp4>_tmp.mp4"

# Remux with faststart
ffmpeg -y -i "<output_mp4>_tmp.mp4" -c copy -movflags +faststart "<output_mp4>"
rm "<output_mp4>_tmp.mp4"
```

Upload to Discord IMMEDIATELY using `MEDIA:<output_mp4>` in a message.

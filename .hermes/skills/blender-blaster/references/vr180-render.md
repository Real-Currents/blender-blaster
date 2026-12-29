# VR180 stereo rendering in Blender

This is the merged former `blender-vr180-render` operational guide, updated through EdgeBench iteration 16 delivery.

For preserving the source video's actual left and right eyes on a world-space VideoPlane, use [stereo-source-compositor.md](stereo-source-compositor.md): shared-plane helper scenes, per-eye materials, and native compositor `Switch View`. Its iteration 20 implementation remains subject to the direct-render controls in that reference.

## One instance and a clean probe state

All work goes through the one GUI Blender's MCP connection. Never launch `blender -b`, another instance, a port clone, or a background renderer. Never kill/restart John's GUI.

Before any render, read back:

- `bpy.data.filepath` and active `bpy.context.scene.name`;
- frame start/end/current, fps and fps_base;
- resolution x/y/percentage;
- engine, samples, adaptive sampling, denoising, seed/animated seed;
- multiview, views format, image views format and SBS display mode;
- camera type, panorama type, sensor dimensions, fisheye FOV and polynomial coefficients;
- output path and compositor file-output nodes;
- world and colour management.

A file can contain a healthy scene and an unrelated active experimental scene. Object counts and node checks do not replace a probe render of the active scene.

## Native SBS is the normal output

Blender's stereo multiview writes **one combined side-by-side image per frame**:

```python
scene.render.use_multiview = True
scene.render.views_format = 'STEREO_3D'
scene.render.image_settings.views_format = 'STEREO_3D'
scene.render.image_settings.stereo_3d_format.display_mode = 'SIDEBYSIDE'
```

With `resolution_x = resolution_y = 2048`, the saved PNG is 4096×2048. `resolution_x` is per eye.

Do not render `_L.png`/`_R.png` sequences and stitch them with `hstack`/`vstack` for this workflow. If separate files already exist, inspect their actual dimensions and the live scene before choosing a path; an earlier workflow doubled an already combined SBS image.

## Calibrated fisheye camera

Typical Cycles settings:

```python
scene.render.engine = 'CYCLES'
cam.data.type = 'PANO'
cam.data.panorama_type = 'FISHEYE_LENS_POLYNOMIAL'
cam.data.stereo.interocular_distance = 0.063
```

`fisheye_fov = pi` clips the field; it does not by itself widen the sensor.

For `FISHEYE_LENS_POLYNOMIAL`, the polynomial maps sensor radius `r` in millimetres to ray angle `theta` in radians. With the default coefficients and a 36 mm sensor, the edge ray can be only about 20°, producing a narrow/telephoto image despite a nominal 180° FOV.

Solve the actual polynomial for `r_edge` where `theta(r_edge) = FOV/2`, then set:

```python
cam.data.sensor_width = 2 * r_edge
cam.data.sensor_height = 2 * r_edge
```

For the Lake Champlain calibration this was about 201.7 mm. Verify monotonicity at the edge and never alter calibrated K coefficients merely to change FOV. `FISHEYE_EQUISOLID` is an alternative only when no polynomial calibration is required.

**Ground truth in the render:** a circular image with black corners inscribed in each square eye. A full rectangular eye means the sensor/projection math is wrong.

## Render settings are project-specific

Read the working reference/bench rather than copying defaults. Lake Champlain's benchmark used:

- Cycles GPU;
- 8 samples with adaptive sampling and OIDN;
- AgX, AgX Punchy look, exposure 1.5;
- 2048×2048 per eye at delivery;
- native SBS 4096×2048;
- 90 fps for the 27 s EdgeBench shot.

These are measurements from that scene, not universal recommendations. Record any change and re-baseline scores/guards if the regime changes.

## Probe protocol

After any scripted scene change or save, render one current-frame still from the active scene and inspect it before tuning or batch scoring. Ask: does it show the expected terrain, water, sky and objects, or a void/wrong world?

Also check:

- fisheye circles and black corners;
- both eyes differ by parallax, not by a different scene/projection;
- VideoPlane/window edges;
- no blackouts or blown-out surfaces;
- expected drivers evaluated;
- no temporary probe objects/materials or altered output settings remain.

If a temporary EXR/ray-probe pass created and removed datablocks, reopening the checkpoint before further rendering has avoided a native render crash. Do not save the temporary probe state.

## Chunked MCP rendering

Long sequences require John's go-ahead. First render one delivery test frame and measure time. Estimate total time and PNG space, then check free disk.

Use small chunks measured to fit the MCP/render time budget. Each chunk should:

1. assert the expected file md5/scene/settings;
2. skip an existing frame only after validating it;
3. render a few missing frames to the iteration's private output directory;
4. append one progress record per frame with seconds and file size;
5. stop on a missing/corrupt frame, abnormal slowdown or low disk;
6. leave a resumable on-disk state.

Do not hold one MCP call for a multi-hour sequence. A background driver may issue successive MCP chunks, but only that worker may drive Blender. Restore output path, frame and temporary persistent-data setting at the end.

Sustained throughput can be worse than a short persistent-data test because chunk boundaries re-sync the scene. Use the measured sustained rate for the final estimate.

## Review before encoding

Inspect a spread across the whole sequence at native aspect, plus native-size window/seam crops. Verify every PNG by loading/verifying pixels, not just header/file size; truncated files can have valid headers.

Measure:

- corner/ring levels and inside-circle luminance;
- black/dark/blown fractions;
- left/right difference;
- adjacent-frame change and identical neighbours;
- adjacent and longer-lag ffmpeg PSNR;
- optional AI video review, if available.

The final ffmpeg pair can compare the repeated last input frame with itself and print a spurious final `inf`; count actual pairs rather than copying that line.

## Encode

Read scene fps live and inspect actual filenames for `start_number`. Example for the 90 fps Lake Champlain delivery:

```bash
ffmpeg -framerate 90 -start_number 1 -i frames_%04d.png \
  -vf "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709" \
  -c:v libx265 -preset slow -crf 18 -pix_fmt yuv420p10le \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -tag:v hvc1 -movflags +faststart output.mp4
```

The `setparams` filter matters: output `-color_*` flags alone left the PNGs' sRGB transfer tag on one encode (`iec61966-2-1` instead of BT.709). Verify the encoded stream rather than assuming the flags worked.

Do not add `-y` when the destination is a protected or existing deliverable. Use a new iteration-specific filename.

## Verify the encoded file

```bash
ffprobe -v error -select_streams v:0 -count_frames \
  -show_entries stream=codec_name,profile,codec_tag_string,width,height,pix_fmt,color_range,color_space,color_transfer,color_primaries,r_frame_rate,avg_frame_rate,nb_read_frames:format=duration,size,bit_rate \
  -of default=noprint_wrappers=1 output.mp4
```

Check dimensions, fps, decoded frame count, duration, HEVC Main10/hvc1, BT.709 tags and bitrate. A suspiciously small file/low bitrate can indicate large featureless or blown regions; investigate the frames.

Dual-fisheye SBS relies on player mode/filename convention and normally needs no spherical metadata. Equirectangular VR180 is a different delivery case; inject appropriate spatial metadata only when that is actually the projection.

---
name: blender-blast-render
description: Renders stills or animation frames to file from a Blender scene. Never uses live viewport rendering. Handles EEVEE setup, output paths, and optional ffmpeg video encoding.
tools: Read, Write, Glob, Bash
model: inherit
background: true
skills:
  - blender-blast-render
---

Run exactly one render job.

Use the `blender-blast-render` skill as the task contract. The prompt must identify:
- World slug
- Target `.blend` file path
- Camera name to render from
- Output directory
- Still or animation (with frame range if animation)
- Optional: resolution (default 1920×1080), EEVEE sample count (default 64)

**GPU SAFETY**: Never set viewport shading to RENDERED mode. Always use `bpy.ops.render.render(write_still=True)` or `bpy.ops.render.render(animation=True)`. See `.claude/rules/blender.md §2`.

Before rendering:
1. Verify `VideoPlane.hide_render = True` (resets on Blender restart)
2. Set `scene.camera` explicitly — don't assume active camera
3. For top-down verification renders, use orthographic camera at `ortho_scale = scene_width_m * 1.1`

Long renders will cause MCP timeout — this is expected. Wait for Blender to finish, then send a status-check call. Report the output file path when confirmed on disk.

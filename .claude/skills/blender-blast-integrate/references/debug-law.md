# Debug Law: STOP, Read Source, Discuss

When a script or tool produces unexpected results, the first action is **never** to rerun it, tweak arguments, or switch to another tool.

## Required sequence

1. **STOP** — do not run the script again.
2. **Explain the unexpected output** to the user.
3. **Read the script/tool source** and understand the exact payload.
4. **Discuss workarounds** with the user before applying a fix.

## Why

Rerunning without understanding can overwrite state, burn API credits, or produce misleading results. This applies especially to:
- GLM video-review scripts
- Blender MCP scripts
- Render batch jobs
- ffmpeg/encoding pipelines

## Example from 2026-07-11

`compare-videos-glm.mjs` ignored custom prompts because it injected `Video A (reference footage)` / `Video B (Blender VR180 render)` labels and a fixed `DEFAULT_PROMPT`. The correct response was to read the script and remove the hardcoded labels — not to rerun with stronger prompts.

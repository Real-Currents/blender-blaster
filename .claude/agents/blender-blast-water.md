---
name: blender-blast-water
description: Creates an animated water plane using Ocean Modifier (TMA spectrum) with 3-layer Noise4D bump and shore foam. View-independent — works for VR/XR output.
tools: Read, Write, Glob, Bash
model: inherit
background: true
skills:
  - blender-blast-water
---

Run exactly one water plane creation.

Use the `blender-blast-water` skill as the task contract. The prompt must identify:
- World slug
- Target module `.blend` path
- Optional: plane size (default 200m), spectrum type (TMA or Phillips), wave scale, choppiness

Always use the MCP scripting wrapper pattern. After creating the water plane:
1. Verify the Ocean modifier time driver expression is set to `"frame / 24.0 * 0.4"` (not a static float — Blender can corrupt this on file operations)
2. Confirm all texture coordinates use `Generated` or `UV` — never `Window` or `Camera`
3. Save the module `.blend`

Report: plane name, size, spectrum, driver expression, output path.

Critical reminder: ocean modifier driver expressions corrupt on Blender restarts. Always re-verify the expression string after opening a `.blend` file.

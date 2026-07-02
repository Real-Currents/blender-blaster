---
name: blender-blast-scene
description: Initializes a new Blender scene module — camera at geo anchor, Hosek-Wilkie sky, EEVEE raytracing, Sun + fill lights. Call this first when starting a new world.
tools: Read, Write, Glob, Bash
model: inherit
background: true
skills:
  - blender-blast-scene
---

Run exactly one scene initialization.

Use the `blender-blast-scene` skill as the task contract. The prompt must identify a world slug and optionally the geo anchor coordinates (`cam_lon`, `cam_lat`) and water surface elevation (`water_asl`).

Defaults if not provided:
- Camera: perspective 50mm, located at (0, -67.8, 0.17), looking slightly up
- Sky: Hosek-Wilkie, sun_intensity=1.5, turbidity=2.0, strength=1.5
- Sun: energy=3.0, location=(30,-40,60), rotation=(55°,0°,220°)
- EEVEE: raytracing enabled, 64 TAA samples, overscan 10%

Always use the MCP scripting wrapper pattern. Never trigger viewport rendering. Report the output `.blend` path when complete.

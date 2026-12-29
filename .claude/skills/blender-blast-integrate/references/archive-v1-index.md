%s
---
name: blender-blaster
description: "Image-to-Blender-scene pipeline. Generate 3D meshes, terrain, water, and materials via AI services, then assemble in Blender using the MCP scripting interface. Includes VR180 fisheye rendering and objective render review."
version: 1.0.0
---

# Blender-Blaster

Image-to-Blender-scene pipeline. Give it a description and an input image (optionally supplemented by DEMs, video, or other datasets) and it produces a full, detailed Blender `.blend` file — composed, lit, and ready for rendering or XR export.

## Architecture

### Modular Linked Libraries

Each world element lives in its own `.blend` module:

| Module | Contains |
|--------|---------|
| `lc_scene.blend` | Camera, lights, sky world, EEVEE settings |
| `lc_terrain.blend` | NearShore + FarTerrain displaced grid meshes |
| `lc_water.blend` | WaterPlane with Ocean Modifier + procedural water shader |
| `lc_foreground.blend` | GLB-imported objects (trees, dock, props) |
| `lc_detail.blend` | Composition — links all modules via collection-instance Empties |

Modules can be rebuilt independently. The composition file auto-refreshes linked libraries on open.

### Blender MCP Server

- All Blender code uses the MCP scripting wrapper pattern (see references/blender-rules.md §1)
- MCP tools: execute_blender_code, get_objects_summary, render_viewport_to_path, etc.
- Port 9876 (localhost only)

## Sub-Skills

| Skill | Purpose |
|-------|---------|
| blender-blast-scene | Create/reset a module .blend with Camera, sky, EEVEE settings, Sun light |
| blender-blast-terrain | Import PNG heightmap + JSON sidecar as displaced grid mesh with Bryce material |
| blender-blast-water | Create Ocean Modifier water plane with 3-layer Noise4D bump and foam |
| blender-blast-material | Apply/tune PBR/procedural shaders — bryce, water, video, rock, bark presets |
| blender-blast-import | Import GLB mesh, apply 180° X rotation fix, scale and place via camera-ray projection |
| blender-blast-compose | Link module collections into composition file via instance Empties |
| blender-blast-render | Render stills and animation sequences, including VR180 stereo fisheye/equirect |
| blender-blast-review | Review rendered frames and videos — frame inspection, PSNR motion, GLM-5V-Turbo video review |
| image-blast-project | Create/inspect/manage an IMAGE-BLASTER project envelope |
| image-blast-uncover | Main image analysis, object generation, plate decisionmaking |
| image-blast-world | Generate 3D static environment from source/plate image via World Labs |
| image-blast-3d | Generate one specified atomic 3D object via Hunyuan 3D / FAL |
| image-blast-image-edit | Generate one image edit from explicit input images and prompt |
| image-blast-plate | Generate clean plate/source cleanup image |
| image-blast-sfx | Generate sound effects, object impacts, ambient loops |
| image-blast-wildcard | Generic FAL escape hatch for arbitrary model/operation requests |

## Key Rules (see references/blender-rules.md for full detail)

0. Always inspect uploaded images directly — call `vision_analyze` instead of relying on platform-generated descriptions
1. MCP scripting wrapper — always inject into text editor before exec
2. GPU safety — never switch to RENDERED viewport mode with heavy assets
3. GLB import orientation — 180° X rotation after import
4. +Y=North, +X=East orientation contract — rotate camera, never terrain
5. View-independence for VR — no screen-space texture coordinates
6. Modular linked-library architecture
7. Preservation invariant — comp-side Empty transforms are user-tuned
8. Water datum — Z=0 is water surface, not sea level
9. DEM→Blender georeferencing via JSON sidecar
10. Ocean modifier gotchas (driver corruption, spectrum enum values)
11. Blender 5.x API changes
12. MCP port 9876 behaviour
13. Terrain material coordinate pitfall — sample heightmap via UV, never world Position
14. Module collection linking — explicitly link new objects into the asset collection
15. Linked-module orphan trap — edit module .blend headlessly (see `templates/edit_ocean_module.py` for a reusable headless-edit script)
16. Water physics & look — per-vertex crests vs camera Z; Fresnel: roughness ≠ transparency; wave periodicity (spatial_size, repeat_x/y, depth)
| 17. VR180 fisheye camera — `sensor_width = 2·r_edge` from the K polynomial (201.7mm, not 36mm)
| 18. Encode & delivery — fps must match scene, VR180 metadata, small-file-as-symptom. **Delivery video must always be full resolution** (≥4096x2048 for VR180 SBS) — `resolution_percentage` is for MCP preview frames only, never for the final encode
| 19. Cron jobs must self-terminate — never leave a recurring job running after its work is done. LLM-driven `no_agent=false` cron ticks burn credits indefinitely; prefer `no_agent=true` shell scripts with done-markers, or `terminal(background=True)` for bounded tasks.

## Providers

- 3D objects: Hunyuan 3D v3 via FAL AI (FAL_KEY env var)
- Image editing/mattes: fal-ai/nano-banana-2/edit
- Worlds: World Labs (WORLD_LABS_API_KEY env var)
- Video review: z-ai/glm-5v-turbo via OpenRouter (OPENROUTER_API_KEY env var)

## Render Review Pipeline

Every render goes through review before delivery:
1. Frame-spread inspection (blackouts, projection, stereo, blown-out surfaces) — BEFORE encoding
2. ffmpeg PSNR motion measurement (inf = static; finite dB = animating)
3. ffprobe encode sanity (fps must match scene fps; small file = content symptom)
4. GLM-5V-Turbo video review via video_analyze tool or scripts/check_glm_video.ts

PSNR and GLM have fixed roles: PSNR is the arbiter of whether motion exists;
GLM judges whether the output reads right visually. Use both, never one for the other's job.

## Iterative Convergence Loop

When a render needs to match a reference video, use the iterative convergence loop: inspect → implement → render → compare → improve → repeat until GLM-5V-Turbo finds no major content differences. See `references/iterative-convergence-loop.md` for the full pattern, prioritization strategy, and the Lake Champlain baseline gap analysis.

## Project Directory

Default: /home/revlin/Projects/Currents/blender-blaster/

Load the project rules by running Hermes from that directory (CLAUDE.md auto-loads as project context).

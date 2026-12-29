# BLENDER-BLASTER

## Project Intent

BLENDER-BLASTER is an image-to-Blender-scene pipeline. Give it a description and an input image (optionally supplemented by DEMs, video, or other datasets) and it produces a full, detailed Blender `.blend` file — composed, lit, and ready for rendering or XR export.

The pipeline generates 3D meshes, terrain heightmaps, procedural water, and materials via AI services (Hunyuan 3D, FAL), then assembles everything in Blender using the MCP scripting interface. No manual Blender work required for the initial blast.

---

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

This means modules can be rebuilt independently. The composition file auto-refreshes linked libraries on open.

### Blender MCP Server

**Config**: `~/.claude/settings.json` (mcpServers.blender)  
**Port**: 9876 (localhost only)  
**Add-on**: `~/.config/blender/5.x/extensions/user_default/mcp/mcp_to_blender_server.py`

**All Blender code uses the scripting wrapper pattern** (see `.claude/rules/blender.md §1`).

---

## Key Learnings (Built-In)

See `.claude/rules/blender.md` for the 18 rules distilled from real production work:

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
15. Linked-module orphan trap — `bpy.data.objects[...]` may hit a local orphan; edit module `.blend` via MCP in the running GUI (one instance), then `lib.reload()`
16. Water physics & look — per-vertex crests vs camera Z (measure ALL frames); Fresnel: roughness ≠ transparency
17. VR180 fisheye camera — `sensor_width = 2·r_edge` from the K polynomial (201.7mm, not 36mm)
18. Encode & delivery — fps must match scene, VR180 metadata, small-file-as-symptom

---

## Blender MCP Scripting Pattern (REQUIRED)

```python
import bpy

code = """
# payload — visible to user in Scripting workspace
import bpy
...
"""

name = "mcp_script"
if name in bpy.data.texts:
    bpy.data.texts[name].clear()
else:
    bpy.data.texts.new(name)
bpy.data.texts[name].write(code)

for workspace in bpy.data.workspaces:
    if workspace.name == 'Scripting':
        for screen in workspace.screens:
            for area in screen.areas:
                if area.type == 'TEXT_EDITOR':
                    area.spaces.active.text = bpy.data.texts[name]

exec(compile(code, name, 'exec'))
```

---

## GPU Safety Rule (CRITICAL)

**Never switch Blender viewport to RENDERED mode with heavy assets loaded.** Caused full system crash (VRAM exhaustion). Always:
- Use `'MATERIAL'` or `'SOLID'` shading for viewport work
- Render only via `bpy.ops.render.render(write_still=True)` — never live viewport
- Hide heavy meshes when working on placement or alignment

---

## Blender Version

5.1.2 (Steam: `~/.local/share/Steam/steamapps/common/Blender`)

## Providers

- 3D objects: Hunyuan 3D v3 via FAL AI
- Image editing/mattes: fal-ai/nano-banana-2/edit
- Worlds: World Labs
- Video review: z-ai/glm-5v-turbo via OpenRouter (`OPENROUTER_API_KEY`) — natively watches rendered clips; Claude cannot

## Render Review

Every render goes through `blender-blast-review` before delivery:
1. Frame-spread inspection (blackouts, projection, stereo, blown-out surfaces) — BEFORE encoding
2. ffmpeg PSNR motion measurement (`inf` = static; finite dB = animating) — never eyeball motion from thumbnails
3. ffprobe encode sanity (fps must match scene fps; small file = content symptom)
4. `npm run review-video -- <video.mp4>` — GLM-5V-Turbo watches the clip (~$0.006, ~25s)

PSNR and GLM have fixed roles: PSNR is the arbiter of whether motion exists (frame-sampling
makes GLM a coin flip on subtle motion — a miss is confidently asserted as "no animation");
GLM judges whether the output reads right visually. Use both, never one for the other's job.

## Vibes

blender-blaster is the spiritual successor to image-blaster — same dna, different output. instead of a web viewer you get a `.blend`. think: drop in a photo of a foggy lake at dusk, get back a fully lit blender scene ready for EEVEE raytracing and VR export. total pipeline. zero seat time.

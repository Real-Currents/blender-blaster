---
name: blender-blast-integrate
description: "Complete Blender-Blaster skill set for Claude Code: build, source, assemble, integrate, render, review and deliver Blender scenes from images, video, DEMs and generated assets. Includes MCP-only editing, modular libraries, footage-to-CG convergence, coherent stereo geometry, VR180 native SBS, resumable delivery, the domain skill family and the EdgeBench ledger."
version: 2.0.0
argument-hint: [world-name] [--source-video PATH] [--blend PATH]
---

# Blender-Blaster

**Claude Code packaging:** this skill mirrors the definitive set at `~/.hermes/skills/blender-blaster`, including the complete domain subskill family. For footage-integration work, read [IMPROVEMENTS.md](IMPROVEMENTS.md) before repeating any lever; its current content is identical to [references/integration-ledger.md](references/integration-ledger.md). The root `measure_footprint.py` remains for compatibility with [scripts/measure_footprint.py](scripts/measure_footprint.py).

The top-level rules below override historical subskill documents wherever they conflict, including any legacy headless-Blender, one-shot-subprocess or separate-eye rendering instructions.

Blender-Blaster turns source images, video and terrain data into an assembled, lit, renderable Blender scene. It also closes the loop: **source footage → measured scene graph → real 3D scene → stereo render → objective comparison → targeted revision**.

This is the single Blender skill set. The former `blender-vr180-render` skill is merged here.

## Non-negotiable operating rules

### 1. One GUI Blender, through MCP

- Use only John's running GUI Blender and its MCP add-on on `127.0.0.1:9876`.
- **Never** launch `blender -b`, another background Blender, a port clone, or a render daemon. Never kill or restart John's GUI Blender.
- All probes, edits and renders go through `mcp__blender__execute_blender_code`, wrapped as described in [references/mcp-scripting-rules.md](references/mcp-scripting-rules.md).
- If MCP is unavailable, ask John to start Blender/the add-on. Do not substitute a headless process.
- Only one worker may drive Blender. Stop or wait for any other worker first.
- Never select the RENDERED viewport with heavy assets. Use SOLID or MATERIAL; render to file only.

### 2. Preserve John's scene and state

Before editing:

1. Read `bpy.data.filepath`, `bpy.context.scene.name`, `bpy.data.is_dirty`, frame range, fps and render settings.
2. Confirm the expected file and **active scene** are loaded. A `.blend` can contain several scenes.
3. Back up the working `.blend` before the first edit. Record its md5.
4. Record user-tuned transforms, especially cameras, VideoPlane and collection-instance Empties. Do not overwrite them.
5. Keep every candidate change reversible. Save only a measured, guarded, accepted state; never save a rejected experiment merely to "be safe".

`bpy.data.is_dirty` does not reliably track every scripted datablock edit. Use named/idempotent build scripts and explicit checkpoints, not that flag alone.

### 3. Show and reproduce every payload

- Write the payload into Blender's `mcp_script` text block, select it in the Scripting workspace, then `exec(compile(...))`.
- Save non-trivial payloads as descriptively named `.py` files in the project's iteration/work directory before running them.
- Return structured data in `result`; do not rely on scraped print output.
- After edits, read back the actual rendered datablocks. A local orphan with the same name as a linked object is a classic silent no-op.

### 4. Verify on disk, not from reports

- A successful operator or save call is not proof that a render changed. Render-diff every lever.
- Check frame files, counts, timestamps, dimensions and checksums directly.
- A monitor dying is not a render failure; MCP being unreachable is not proof that no frames landed.
- Check free disk before and during sequences. Stop before the filesystem fills.
- Do not claim an unrun render, review or score. Record skipped checks explicitly.

## Choose the workflow

| Need | Read |
|---|---|
| Understand source format and construct a scene graph | [references/scene-graph-and-sourcing.md](references/scene-graph-and-sourcing.md) |
| Link modules and preserve composition transforms | [references/scene-graph-assembly.md](references/scene-graph-assembly.md) |
| Match CG to source video with measured iterations | [references/integration-loop.md](references/integration-loop.md), then [references/integration-ledger.md](references/integration-ledger.md) |
| Apply techniques from EdgeBench iterations 7–18 | [references/benchmark-techniques.md](references/benchmark-techniques.md) |
| Build foliage or other geometry that must fuse in stereo | [references/stereo-geometry.md](references/stereo-geometry.md) |
| Water, lakebed, waves, refraction, shadows and caustics | [references/water-and-lakebed.md](references/water-and-lakebed.md) |
| Configure VR180 cameras and native SBS output | [references/vr180-render.md](references/vr180-render.md) |
| Preserve separate left/right source-video eyes with native compositor Switch View | [references/stereo-source-compositor.md](references/stereo-source-compositor.md) |
| Review frames, measure motion, encode and verify delivery | [references/delivery-verification.md](references/delivery-verification.md) |
| AI video review scripts | [references/video-review-scripts.md](references/video-review-scripts.md) |
| Unexpected output or an apparent tool/script malfunction | [references/debug-law.md](references/debug-law.md) |
| Poly Haven assets | [references/poly-haven-api.md](references/poly-haven-api.md) |
| image-blaster lineage and providers | [references/image-blaster-upstream.md](references/image-blaster-upstream.md) |
| Relationship to the repo at `Projects/Currents/blender-blaster/` (v1 ancestor, unabsorbed scripts, rule-15 conflict) | [references/repo-lineage-map.md](references/repo-lineage-map.md) |

## Pipeline

```text
[1] Inspect source
    ffprobe + extracted frames; identify stereo layout, projection, fps and frame count
    ↓
[2] Build/revise the scene graph
    typed objects, geospatial anchors, camera calibration, materials, temporal behaviour
    ↓
[3] Source assets
    DEM terrain / CC0 library / generated site-specific mesh / procedural water and materials
    ↓
[4] Assemble modularly
    module .blend collections linked through collection instances; preserve comp transforms
    ↓
[5] Establish valid ground truth
    project the real footage through the same render camera; inspect it before scoring
    ↓
[6] Localise the gap
    footprint metrics, luminance grids, region/blur oracles, ray surveys, stereo crops
    ↓
[7] Change one measured lever group
    prove it is live → score spread frames → guard seams and physics → keep or revert → log
    ↓
[8] Verify stereo and sequence quality
    both eyes/anaglyph, all required gate frames, frame spread, motion, crest/bed clearance
    ↓
[9] Deliver only with approval
    one delivery test frame → time/disk estimate → resumable MCP chunks → review → encode
```

## Source-format rule

Never infer the camera rig from a filename or caption. Run `ffprobe` and inspect extracted frames.

- VR180 fisheye: circular content with black corners; use a calibrated Cycles PANO fisheye and native stereo SBS.
- Narrow-FOV stereographic: rectilinear content into the corners, often portrait per eye; use the source's actual perspective/stereo model.
- Record scene frame ↔ video frame mapping from movie `image_user` and fps. Do not assume 30 fps or frame zero.
- For integration scoring, the source camera pose is unnecessary if the footage can be rendered through the CG camera on its existing VideoPlane. Source unprojection is needed for placing geometry, which is a separate task.

## Scene graph and sourcing

The scene graph is the persistent, editable description between iterations; the `.blend` is its materialisation. Update the graph and idempotent build scripts, not only unexplained live datablocks.

| Element | Preferred source |
|---|---|
| Terrain | DEM/LiDAR/SRTM with a JSON sidecar; never invent site topography |
| Common materials/objects | CC0 library such as Poly Haven |
| Unique site-specific objects | Generated mesh or measured/traced real geometry |
| Water and ripple motion | Procedural Ocean plus view-independent shader motion |
| Surrounding vegetation | Structurally coherent 3D trees, linked variants |
| Sky/lighting | Measured sky model/HDRI and lights, validated by render |

**Lake Champlain exception:** no billboards or distant-vegetation cards. See below.

## Permanent Lake Champlain scene rule

**No rectangular meshes or surfaces except the VideoPlane.** This includes hidden objects, cards, billboards, quads, helper planes, stand-ins, rectangular water/lakebed sheets, Ocean Generate grids and camera-facing ribbons disguised as curves.

- Bound water and lakebed by shoreline/terrain/bathymetry; run Ocean in Displace mode on that mesh.
- Replace cards with coherent 3D structure, not random-depth particles.
- Judge changes in both eyes. The mono score cannot see flatness.
- **The rule beats the score.** Never restore a rectangle to recover points.
- Inventory every mesh, including hidden and instanced objects, and evidence any claim that an edge is never visible.

## Benchmark integration essentials

The detailed procedure and full ledger are linked above. The short version:

1. **Truth must actually contain the footage.** Two smooth gradients can score highly while both are wrong.
2. **Calibrate the metric against the footage itself.** Full-resolution SSIM rewards blur; EdgeBench uses coarse 8× SSIM inside the window footprint, divided by the footage's measured ceiling.
3. **Locate before tuning.** Region and blur-scale oracles rank possible gains; ray surveys identify what actually renders.
4. **One lever, one hypothesis, one render diff.** Keep/revert on spread frames, not one lucky still or seed.
5. **Guard the whole result.** Seam edges, side-water reflections, voids, blown pixels, crest clearance and both eyes.
6. **Label footage-derived content.** Static fitted detail is not modelled geometry; include an on/off honesty switch.
7. **Stereo coherence is a separate acceptance test.** Attached 3D structure fuses; independent random depths read as static.
8. **Log failures too.** Do not repeat a rejected lever unless the regime changed; state what changed.

## Rendering and delivery

- Native `STEREO_3D` produces one SBS image per frame. Never stitch separate eye sequences for the normal VR180 path.
- For a calibrated polynomial fisheye, solve `sensor_width = sensor_height = 2 × r_edge`; the default 36 mm sensor can turn a nominal 180° camera into a telephoto.
- Render one delivery test frame first: confirm the fisheye circle, both eyes, window edges and exposure, and measure its time.
- Long renders need John's go-ahead. Use small, resumable MCP chunks that skip existing valid frames; restore temporary settings afterwards.
- Review frames **before** encoding. PSNR establishes motion; the video-review model judges visual quality. Neither substitutes for the other.
- Encode with the live scene fps and actual first filename. Verify codec, pixel format, colour tags, dimensions, frame count, duration and bitrate with `ffprobe`.
- Never overwrite source footage or an earlier deliverable. Write benchmark output to its own iteration directory, not the public delivery folder.

## Project paths

| Purpose | Path |
|---|---|
| Definitive skill and project repo | `/home/revlin/Projects/Currents/blender-blaster/` — the definitive Hermes package is at `.hermes/skills/blender-blaster/`; this complete Claude package is at `.claude/skills/blender-blast-integrate/`. See [references/repo-lineage-map.md](references/repo-lineage-map.md) for packaging and legacy conflicts. |
| EdgeBench work and evidence | `/home/revlin/Projects/Currents/cc_bench/work/` |
| Lake Champlain bench arena | `/home/revlin/Projects/Currents/webxr-champlain-portal/src/assets/bench_Lake_Champlain_nicole.blend` |
| Modules | `/home/revlin/Projects/Currents/webxr-champlain-portal/src/assets/modules/` |
| DEM heightmaps | `/home/revlin/Projects/Currents/webxr-champlain-portal/data/heightmaps/` |
| Protected public deliveries | `/home/revlin/Projects/Currents/webxr-champlain-portal/public/assets/renders/` |

Do not edit module `.blends` or `Lake_Champlain*.blend` from a benchmark iteration unless John explicitly changes that boundary.

## Included tools

- `scripts/measure_footprint.py` — calibrated coarse/strict footprint SSIM, PSNR and band profiles.
- `scripts/verify_cycles_water_settings.py` — read-only live scene/render/Ocean/material report; assign its result to `result` through the MCP wrapper.

## Providers

- 3D objects: Hunyuan 3D via FAL
- Image editing/mattes: FAL
- Worlds: World Labs
- Optional video review: `z-ai/glm-5v-turbo` via OpenRouter

Provider availability is not evidence. If a review cannot run, report that and use the local frame/motion checks that did run.

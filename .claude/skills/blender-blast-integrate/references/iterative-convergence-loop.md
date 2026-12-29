# Iterative Convergence Loop: Render → Compare → Improve → Repeat

## When to Use

When a Blender render needs to match a reference video as closely as possible. The goal is convergence: GLM-5V-Turbo finds no major content differences between the reference and the render.

## Pattern

The loop is: inspect → implement → render → compare → improve → repeat.

### Iteration Structure

Each iteration addresses a batch of related gaps (not one-at-a-time, which is too slow):

1. **RESEARCH**: Analyze the specific gap — what does the reference show? What does the render show? What module/material/geometry needs to change?
2. **IMPLEMENT**: Edit the relevant module `.blend` in the running GUI Blender via MCP (`wm.open_mainfile` → edit → `wm.save_mainfile`; never a second Blender). Follow preservation invariant (§7) and linked-module orphan trap (§15).
3. **RENDER**: Short test render (60 frames, 50% res) to check the change quickly. Full 900-frame 100% res render only when test passes.
4. **COMPARE**: Run `video_analyze` (GLM-5V-Turbo) comparing the test render to the reference video. Use `scripts/compare_videos_glm.ts` or two separate `video_analyze` calls.
5. **EVALUATE**: Did the gap close? If yes, move to next gap. If no, go back to step 1 with more specific research.
6. **PSNR CHECK**: Always run PSNR between adjacent and far-apart frames to verify water is still animating (Ocean time driver corrupts on restart — §10).
7. **FULL RENDER**: When all identified gaps are closed, do a full 900-frame 100% res render and final GLM comparison.
8. **FINAL CHECK**: If GLM-5V-Turbo identifies new gaps in the full-res render, loop back to step 1.
9. **CONVERGENCE**: The loop terminates when GLM-5V-Turbo finds NO MAJOR CONTENT DIFFERENCES. Minor differences (exact color matching, compression artifacts) are acceptable.
10. **DISCORD REPORT**: After completing each full iteration, send a progress message to Discord summarizing: iteration number, changes made, GLM comparison results, PSNR check, convergence status, and next iteration focus.

### Prioritization

Group gaps by visual impact and dependency:
- **Iteration 1**: Highest-impact gaps (e.g. water material color, tree positioning) — the elements that make the scene recognizable
- **Iteration 2**: Medium-impact gaps that depend on Iteration 1 being correct (e.g. shoreline transition needs water material fixed first)
- **Iteration 3**: Detail enrichment (e.g. terrain texture, bark detail)
- **Iteration 4+**: Convergence refinement — fix whatever GLM still flags

### Key Constraints

- GLM-5V-Turbo frame-sampling limitation: may report zero motion even when PSNR proves otherwise. PSNR is the arbiter of motion. Never let GLM motion verdict override PSNR.
- GLM-5V-Turbo cannot be trusted for subtle water-surface presence detection. Use it for qualitative element assessment (color, texture, shape, placement).
- Module edits go through the running GUI Blender via MCP (never a second Blender); linked values are stale until `lib.reload()` or comp reopen (§15).
- Comp-side Empty transforms are user-tuned — never modify from module scripts (§7).
- Each iteration should produce a short test render BEFORE committing to a full 900-frame render.
- Full resolution (4096x2048 SBS minimum) for all delivery video.

## Lake Champlain Scene: Iteration 0 Baseline Gaps

From GLM-5V-Turbo comparison of reference footage vs Blender VR180 render:

1. **Water material**: reads as solid white (Fresnel at grazing angle + low roughness). Need depth-gradient color, higher roughness, dark lakebed.
2. **Tree detail**: bare cylinders, PBR textures may not be loading (filepath empty in inspection). Need bark normal maps, branching density.
3. **Terrain texture**: flat green plane, no ground detail. Need procedural noise, dirt/mud ColorRamp.
4. **Shoreline**: missing wet-to-dry transition and debris. Need shoreline strip mesh, foam line.
5. **GLM motion**: reported zero motion (PSNR proved 39dB adjacent — water IS animating). No action needed.
6. **Tree positioning**: single cluster, should be multiple instances progressing towards shore.

## Scene Architecture (Lake_Champlain_detail.blend)

- lc_water.blend → WaterPlane (54m, Ocean+Subsurf+Dynamic Paint, DynamicWaterMaterial, 23 nodes, 4 noise drivers)
- lc_foreground.blend → DeadTrees (40K verts, Material.001 PBR), WoodenDock (31K verts, Material.002), SubmergedLogs (34K verts, Material.003)
- lc_terrain.blend → Terrain (9.2M verts, 30km Displace, TerrainBryce material with heightmap ColorRamp)
- Comp-side instance transforms: lc_water_instance (0,0,2.5) scale 10, lc_foreground_instance (10.4,-25.8,-1.0) rot Z=0.84, lc_terrain_instance (0,0,-2.5) scale Z=1.025

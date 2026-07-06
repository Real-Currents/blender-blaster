# Lake Champlain Scene Analysis: Reference vs Render Gaps

Comparative video analysis (GLM-5V-Turbo, 2026-07-03) between the original reference footage (`Lake_Champlain_av1_16_9.mp4`) and the Blender VR180 fisheye render. Documents the 6 key gaps and the scene architecture for future improvement sessions.

## Scene Architecture (Lake_Champlain_detail.blend)

Primary composition file links 3 modules via collection-instance Empties:

| Module | File | Objects | Key Details |
|--------|------|---------|-------------|
| lc_water | `src/assets/modules/lc_water.blend` | WaterPlane (54m) | Ocean + Subsurf + Dynamic Paint modifiers; DynamicWaterMaterial (23 nodes, 4 animated noise drivers); spatial_size=150m, repeat=1, TMA spectrum |
| lc_foreground | `src/assets/modules/lc_foreground.blend` | DeadTrees (40K verts), WoodenDock (31K verts), SubmergedLogs (34K verts) | Each mesh has PBR material (albedo + metallic/roughness + normal map) but texture filepaths were empty in inspection |
| lc_terrain | `src/assets/modules/lc_terrain.blend` | Terrain (9.2M verts, 30km) | Displace modifier with lc_terrain.png heightmap; TerrainBryce material (6 nodes: heightmap → ColorRamp → Principled BSDF) |

Comp-side instance transforms (preservation invariant §7):
- `lc_water_instance`: location (0, 0, 2.5), scale (10, 10, 10)
- `lc_foreground_instance`: location (10.4, -25.8, -1.0), rotation Z=0.84 rad
- `lc_terrain_instance`: location (0, 0, -2.5), scale (1, 1, 1.025)
- Camera.001: location (10.6, -35.4, 1.67), PERSP, 28mm lens, FISHEYE_EQUISOLID
- Sun: location (10, -10, 100), SUN type, 2.5 energy

## Gap 1: Water Material — Reads as Solid White

**Reference:** Deep steel-blue to slate-gray water, murky olive-brown shallows, specular highlights on crests, foam line at shoreline, caustic lighting through translucent shallows, visible turbidity.

**Render:** Flat, opaque white-to-light-gray plane. GLM reported "zero motion" (known frame-sampling limitation — PSNR proved 39 dB adjacent, 28 dB far).

**Root cause:** Per §16, at grazing angles (eye-level camera), Fresnel reflectivity → 1.0. Low roughness (0.04) + bright HDRI = sharp white mirror that drowns transmitted signal. This is Fresnel physics, not a material bug.

**Fix (lc_water.blend):**
- Raise Principled BSDF roughness from 0.04 → 0.20 (softens sky reflection)
- Add depth-gradient ColorRamp: map vertex Z through ColorRamp from brown-green (shallow) to steel-blue (deep)
- Add dark lakebed plane below WaterPlane (Z=-0.5m) so transmission has something to show
- Verify from a perspective render or headset, NOT flat forward-facing preview (100% grazing angle)

## Gap 2: Tree Detail — Bare Cylinders, No Bark Texture

**Reference:** Birch-like deciduous hardwoods. Light tan to silvery-gray bark, smooth to slightly furrowed. Delicate lacy twig silhouettes, varied trunk diameters (5-20cm), natural lean angles, snag characteristics with broken tops.

**Render:** 5-7 bare cylindrical trunks, minimal tapering, no bark texture, smooth matte gray-brown. Sparse branching (straight shafts with Y-splits). Low-poly appearance.

**Root cause:** Material.001 has PBR texture nodes (albedo + metallic/roughness + normal map) but image filepaths were empty in headless inspection — textures may be broken or embedded.

**Fix (lc_foreground.blend):**
- Verify texture_pbr_20250901 image is not missing (re-import if broken)
- Increase Normal Map strength to 1.0-2.0 for visible bark relief
- Consider regenerating dead-trees mesh via image-blast-3d skill (clean matte pipeline)

## Gap 3: Terrain Texture — Flat Green Plane

**Reference:** Mudflat/sandy shoreline with wet dark silt, organic debris (twigs, leaf litter). Low rolling hills with mixed northern hardwood-conifer forest.

**Render:** Smooth rolling hills, uniform sage green color, zero texture detail. Featureless shader.

**Root cause:** TerrainBryce material has only 6 nodes — heightmap → ColorRamp → Principled BSDF. No procedural noise or ground-level detail. The 30km mesh (9.2M verts) is too large for high-res texture.

**Fix (lc_terrain.blend):**
- Add Noise Texture → Bump → Principled BSDF Normal input (small-scale surface roughness)
- Add ColorRamp with dirt/mud/sand colors driven by distance from waterline (Z proximity)
- Add scattered debris geometry near shoreline
- Consider secondary high-res near-shore terrain patch (2m resolution)

## Gap 4: Shoreline — Missing Wet-to-Dry Transition

**Reference:** Wet dark silt at waterline, foam line (1-2cm), debris accumulation (twigs, branches).

**Render:** Hard geometric boundary between water and terrain, no visual blending.

**Fix (lc_foreground.blend or new lc_shoreline.blend):**
- Create shoreline strip mesh following water-terrain intersection contour
- Wet-sand material: dark brown diffuse, high roughness, slight specular from wetness
- Foam line: thin white emission/diffuse strip at exact waterline Z=0
- Scatter debris via particle system
- Consider Dynamic Paint for wet/dry zones from wave action

## Gap 5: GLM Motion Detection Limitation

PSNR proved water IS animating. GLM reported zero motion due to frame-sampling. No action needed — PSNR is the arbiter. Future: run GLM at higher resolution / longer duration to improve frame-sampling odds.

## Gap 6: Tree Positioning — Should Be More Trees Towards Shore

**Reference:** Foreground dead stump/snag, mid-ground cluster of 3-4 birch in water, right bank dense stand of 15+ trees.

**Render:** Single DeadTrees instance at (10.4, -25.8, -1.0), rotation Z=0.84. One cluster, no shoreline progression.

**Fix (comp-side, Lake_Champlain_detail.blend):**
- Add 2-3 additional DeadTrees instances (duplicate Empty + link same collection)
- Place mid-ground trees in shallow water (Z slightly below 0) with water staining on lower trunks
- Place background treeline as dense strip (billboard or low-poly)
- Use camera-ray projection to position trees matching 2D appearance in reference frame
- Vary scale and rotation per instance

## Priority Order

1. Water material (GAP 1) — highest visual impact, fixes white plane
2. Tree positioning (GAP 6) — fixes spatial composition
3. Shoreline transition (GAP 4) — connects water to land
4. Tree detail (GAP 2) — texture/normal improvements
5. Terrain texture (GAP 3) — ground detail enrichment
6. GLM limitation (GAP 5) — no action needed

## Iteration 1 Status (2026-07-03) — COMPLETE

GAP 1 (Water Material) and GAP 6 (Tree Positioning) were implemented. See `references/iter1-water-material-edits.md` for the exact changes, parameters, and code patterns used.

### Full-Resolution Test Render
- 60 frames, 4096×2048 per eye (8192×2048 SBS), Cycles GPU, 8 samples, denoising
- Render time: ~71 minutes (1:11:40)
- HEVC 10-bit encode: 9.4 MB, 2.0s, 30fps

**Note on per-eye resolution:** When `resolution_x=4096, resolution_y=2048` with stereo SBS, the CLI produces per-eye frames at 4096×2048 (the full render resolution per eye, NOT halved). The resulting SBS video after hstack is 8192×2048. This exceeds the 2048×2048-per-eye minimum. If exactly 4096×2048 SBS is desired, set `resolution_x=2048, resolution_y=2048` so each eye gets 2048×2048.

### PSNR Motion Check (full-res)
| Pair | PSNR |
|------|------|
| Adjacent 1-2 | 32.43 dB |
| Mid 30-31 | 33.25 dB |
| Far 1-60 | 31.63 dB |

All finite — water is genuinely animating.

### GLM-5V-Turbo Comparison Results
- **WATER: Poor** — Still "blown-out white or extremely pale grey." The ColorRamp approach at 0.20 roughness did not overcome Fresnel sky reflection. The depth gradient IS connected (vision_analyze confirmed), but specular highlights dominate GLM's frame samples.
- **TREES: Fair** — Dead tree clusters visible and correctly positioned along shoreline, but "simplified, dark silhouettes without bark texture."
- **TERRAIN: Low** — "Smooth, rolling green mounds, lack textural detail, artificially clean."

### Top 3 Remaining Gaps (per GLM, unchanged from Iteration 0)
1. Water still blown-out white — Fresnel reflection dominates at 0.20 roughness
2. Flat overcast lighting — reference has vibrant blue sky with harsh directional sun
3. No atmospheric perspective — reference has depth haze

### Convergence: NOT CONVERGED
The ColorRamp-on-Base-Color approach cannot overcome Fresnel reflection at grazing angles. The user identified that a **volume-based water approach** (cube with Volume Absorption + Volume Scatter, as demonstrated in the BlenderHack/picxolab tutorial https://youtu.be/XnU2J1eZoCk) is the correct direction for a future iteration. Volume absorption produces physically accurate depth-dependent color that doesn't fight Fresnel — light is absorbed as it passes through the volume, naturally creating the steel-blue to teal gradient. Future research needed on volumetric rendering and lighting for water surfaces.

# Integration loop: CG environment versus source video


Close the gap between the CG environment and the source video for the named world.

**Before doing anything, read [integration-ledger.md](integration-ledger.md).** It is the ledger of levers already tried: what each changed, the exact property or node edit, the before/after numbers, and whether it was kept. Don't repeat a lever it records as failed unless the conditions have changed, and say what changed.

## Step 1: Ground truth comes from the real source video

The video is the truth and the CG is the deliverable. The truth image must be built from the actual footage, and you must check that it shows the footage's content before scoring anything against it.

- Probe the source: `ffprobe -show_entries stream=width,height,r_frame_rate,nb_frames`. Note the stereo layout (e.g. 2064×2208 = side-by-side, 1032×2208 per eye).
- Extract matched frames per eye with `ffmpeg -vf "select=eq(n\,N)" -vframes 1`. Map scene frames to video frames through the material's `image_user` (`frame_start`, `frame_offset`) and the fps ratio. Read these values; don't assume them.
- Project the footage through the scene's real camera (fisheye included) so truth and scene renders share one geometry. If that means temporarily moving the VideoPlane onto the camera, store `matrix_world` first and restore it exactly (<1e-6). Never save the file in truth mode.
- **Vision-check the truth render against the extracted frame** (do the trees, ridge, dock and other named features show up?) before using it.
- Score = luminance SSIM (Wang, Gaussian 11×11, σ 1.5) **only inside the footage's footprint mask**. Exclude the black fisheye corners. Also report full-frame SSIM, PSNR and an 8-band row-error profile, for comparison with older numbers.

### Working method (validated on EdgeBench iteration 9; tool: [measure_footprint.py](../scripts/measure_footprint.py))

**1. Truth render: the window alone.** When the footage sits in the scene as a VideoPlane window, the window's own placement defines where the footage belongs in the camera view, so render the plane by itself. Set the opacity Mix to pure Emission (`VP_MixOpacity` fac 0), hide every other object, and set `film_transparent = True` with `color_mode = 'RGBA'`. Use the same camera, frame, per-eye resolution, samples and view transform as the scene renders. Restore every setting in a `finally:` block and never save in truth mode. The plane's transform is never touched, so pitfall 4 can't happen. Only for full-frame footage with no window, use a camera-coincident plane instead (pitfall 4 applies then).

```python
code = """
import bpy, os
sc = bpy.context.scene; r = sc.render; vp = sc.objects['VideoPlane']
mix = vp.active_material.node_tree.nodes['VP_MixOpacity']   # Shader in 1 = Emission, 2 = Transparent
others = [o for o in sc.objects if o is not vp and o.type in ('EMPTY', 'MESH', 'LIGHT')]
saved = (mix.inputs[0].default_value, {o.name: o.hide_render for o in others}, vp.hide_render,
         r.film_transparent, r.image_settings.color_mode, r.filepath, r.resolution_percentage)
try:
    mix.inputs[0].default_value = 0.0; vp.hide_render = False
    for o in others: o.hide_render = True
    r.film_transparent = True; r.image_settings.color_mode = 'RGBA'
    r.resolution_percentage = 50; sc.frame_set(1)
    r.filepath = '<out>/truth_f1'; bpy.ops.render.render(write_still=True)
finally:
    mix.inputs[0].default_value = saved[0]
    for o in others: o.hide_render = saved[1][o.name]
    vp.hide_render, r.film_transparent, r.image_settings.color_mode, r.filepath, r.resolution_percentage = saved[2:]
"""
```

**2. Footprint mask.** Alpha > 250 AND inside the fisheye image circle (r < 0.493 × eye size). The area outside the circle renders opaque even with a transparent film, so alpha alone covered 34% of the eye instead of 13%. Keep the part of the plane that lies below the CG waterline: the CG there must look like the footage's near water.

**3. Compare like with like at the border.** Outside the footprint, fill the truth with the scene's own pixels before computing the SSIM map, then average the map inside the footprint only.

**4. Calibrate before you set a target.** Score the footage against itself: frame 0 against later frames, drift-aligned, single eye, resized to the window's size. Run `measure_footprint.py calibrate --size WxH --k 8 f0.png fA.png fB.png`.

On Lake Champlain:

| Scale | Footage vs itself | Wrong layout (mirror / 40 px shift) |
|---|---|---|
| Full res | 0.665 / 0.675 | — |
| 8× | 0.851 / 0.797 | 0.41 / 0.27 |

Smooth CG outscored the footage at full res. So the **primary score is coarse SSIM (8× box-downsampled bbox) ÷ the footage's own coarse score**. Strict footprint SSIM and PSNR get logged alongside: `measure_footprint.py score --truth truth_f1.png --ceil 0.824 scene.png`.

**5. Locate before you lever.**
- **12×8 luminance grid** (truth | scene) over the window: shows where the CG is wrong.
- **Region oracle** (paste the truth into one region, re-score): ranks regions by potential gain.
- **Ray survey** (camera → point on the VideoPlane quad → `scene.ray_cast`, passing through the plane): says which object renders there and at what distance.

On EdgeBench these exposed bare lakebed beyond the Ocean patch and the misplaced DeadTrees, the two biggest wins. Tools: `cc_bench/work/iter9_grid.py`, `guard_v2.py`.

## Step 2: Map the footage to a scene tree

Write `scene_tree.md` for the world from what the footage actually shows. For each layer, record: what it is, where it sits in the frame (rows/cols), its distance, its material/tone, and which module collection it belongs to (`lc_terrain`, `lc_water`, `lc_foreground`...). Then put a table beside it of how the current CG render differs. Rank the gaps by **frame area**: the biggest wrong region gives the largest SSIM gain.

## Step 3: The iteration loop

For each round:

1. **One lever group, one written hypothesis** ("raising water z floods the near bank, so the lower 40% becomes water like the footage").
2. **Prove the lever is live before measuring it.** Render, then diff against the previous render: mean |diff| must be > 0. A pixel-identical render means the edit went to data that doesn't render (see pitfall 2).
3. Render the scene (VideoPlane hidden) at the fixed truth resolution, measure the footprint SSIM, and look at the row-band error to see where the error is.
4. **Keep if the primary score improves, otherwise revert.** The file must always end at the best measured state.
5. Guardrails on every kept state: full-frame gates (void guard, terrain band, water band, no blown or black frame), plane-on seam limits (per edge ≤ +3 dLum / +0.03 dS vs baseline), and placement SSOT diff (<1e-4; <1e-3 after reopen).
6. Log the round in the project's scores log, then **append the lever to IMPROVEMENTS.md**, kept or not, with the exact edit and the numbers.
7. Checkpoint: save, reopen-verify (`is_dirty` false), record the md5. Usage quotas cut runs mid-flight, so never leave unlogged state.

Stop when the primary score reaches the target on a fresh measurement from files on disk, or when you are out of ideas. Then write `final_report.md` (rounds, numbers, what moved the score, the remaining gap).

## Scene rule: Lake Champlain has no rectangles (John, 2026-11-21; permanent)

**No rectangular meshes or surfaces in the Lake Champlain scene, except the VideoPlane.** That means no cards, billboards, flat planes or quads, stand-in or helper planes, flat rectangular water or lakebed sheets, Ocean grids in Generate mode, and no rectangular probe or diagnostic geometry, hidden or not. Never reintroduce one to recover score: **the rule beats the score.**

Why:
- **VR180 is stereo.** A flat card has no parallax and reads as a cardboard cutout in the headset, however well it scores in a mono still.
- **The landscape has no straight edges.** The Ocean grid's 300 m square edge, 13 m left of the camera, and the WallMass card's edge both betrayed the CG.
- **Hidden stand-ins corrupt the light.** FarWater, 6 cm under the waves, made the water milky through iteration 12.
- **The mono-still score can't see flatness,** so keep-or-revert kept rewarding these shortcuts. Judge geometry in both eyes too.

How:
- Water and lakebed are bounded by the shoreline of the rendered terrain plus circles the camera never sees (`cc_bench/work/lakemesh_iter16.py`).
- Ocean runs in **Displace** mode on that mesh.
- Foliage that was a card becomes attached 3D tree structure (trunk → branches → branchlets/twigs → needles). The iteration 16 random-depth clumps are a rejected stereo shortcut; see pitfall 37 and `stereo-geometry.md`.
- Audit with `inventory_iter16.py` (planarity, hull-vs-rectangle fill, generator modifiers) and `visibility_iter16.py` (first-hit ray casts over the fisheye hemisphere: which surfaces and edges the camera actually sees).

## Pitfalls (each one cost real time)

1. **A truth render that isn't the video.** EdgeBench's `truth_f0267_.png` was a hazy sky over a navy gradient: the plane never showed the footage. Two smooth gradients that share black corners scored SSIM 0.874, so the "baseline" and the 0.9 target meant nothing. Vision-check the truth (Step 1).
2. **Make-local leaves an orphan.** Making a linked module collection local creates a LOCAL copy, but the collection-instance Empty (itself linked) still instances the LINKED collection. Edits to the local copy never render: `water_tint1` came out pixel-identical. Get the edited data into the rendered scene inside the comp file (a local instance pointing at the local collection), and confirm with a render diff. See `.claude/rules/blender.md §15`.
3. **Linked scenes can't be overridden.** When the scene itself is linked (`scene.library` set), no object in it can take a library override ("one of its parents is not overridable"). Make-local of the scene's objects and materials (Option D) is the only in-file route, and it breaks the live link. That's the owner's call.
4. **`make_truth.py` doesn't restore the VideoPlane.** It sets `vp.matrix_world = cam.matrix_world` and never puts it back. Wrap it: save the matrix, restore it, verify.
5. **Sky saturation on the world is a bad lever.** A HueSat node on the world raised sky S by about 0.5 per unit, but crushed the R channel (139→56 at 1.9) and broke the seam (top-edge dLum 6→23.6 at 1.4). Sky color has to come from the sky model or HDRI, not a saturation boost.
6. **Exposure doesn't move the seam.** AgX Punchy at 1.5, 1.0 and 0.7 gave the same per-edge seam. Exposure shifts everything, including the window, so it can't close a content gap.
7. **Gates are regime-specific.** The 132–134 window-luminance gate was defined for frame 0 at exposure 0.2. At frame 1 and exposure 1.5 the window reads ~170. Re-derive a gate when the frame, exposure or placement changes; never carry one across regimes.
8. **Proxy metrics drift away from the goal.** The seam score and sky/water band RGB distances are guardrails. The score is the footage comparison. Iterations 7–8 tuned the proxies and never once measured the CG against the footage.
9. **Strict SSIM rewards blur.** The footage scores 0.665 against itself at full resolution, and smooth CG scored higher than that. Calibrate (Step 1.4) and steer by the coarse score; adding real-looking fine texture lowered strict SSIM (0.603 → 0.567) even as the layout improved.
10. **Deleting wrong structure beats adding new structure.** Removing the CG's misplaced dark DeadTrees gained +0.135, the largest single round. Four procedural tree walls never beat the baseline once the seam held. Check the luminance grid for CG features in places the footage doesn't have them.
11. **Procedural clusters are noisy, and they break the seam at the window border.** Seed-to-seed variance was about ±0.01. A cluster that stops at the border creates a seam step, because the window blends 35% footage over the CG. Judge clusters over 2–3 seeds and continue them past the frame.
12. **Run the guard before saving.** One round was saved and then failed its seam check. Order: render → measure → guard → save → reopen-verify. Revert rejected rounds by reloading the last verified checkpoint, but only when the file is dirty with nothing except your own rejected edits.
13. **Check which properties the chosen model reads.** Hosek-Wilkie ignores `sun_rotation` (three values gave pixel-identical renders); it uses `sun_direction`, which had been left at the zenith. The liveness diff (Step 3.2) catches this, but only if you run it.
14. **Place by a rendered ray probe, not by the quad.** A 500 m emissive sphere around the camera, coloured by Object coordinates and rendered to EXR, maps every pixel to its exact ray (`blender-blast-import`, iteration 10). Re-placing two iteration-9 objects that were ~28 px off gained +0.035, more than any material lever.
15. **Steer SSIM by structure, not mean error.** Matching region means moved little. Removing a "too dark" area that correlated with the footage lost 0.013. Use region splices and blur-graded oracles (`blender-blast-review`) to choose levers.
16. **The seam guard caps levers that change the CG near the border.** The window blends 35% footage, so a CG change shifts the inside and outside of the border unequally. A water lever worth +0.016 had to stop at +0.009 until a wall change freed seam headroom. Track every edge's margin after each kept round.
17. **Know the floor set by the window itself.** On Lake Champlain the footage, pasted flat on the VideoPlane, puts the far-shore waterline ~8 px (1.8°) below the CG camera's true horizon. The ridge band (oracle +0.04) can't close without moving the camera or VideoPlane, which is the owner's call. A whole-image shift test separates this from placement error.
18. **Temporary datablocks can crash the next render.** After a probe render, reload the file before rendering again (`blender-blast-render`).

19. **A per-frame sequence gate is limited by the static look, not by the waves.** On Lake Champlain the 3 s min-frame gate (0.9) needed the near water's *average* appearance within a σ 4 px blur of the footage's; real-statistics but uncorrelated waves on top still passed (0.919). Uncorrelated motion always costs SSIM, so match motion only after the static look is near-exact. Bound it with sequence oracles before grinding levers (IMPROVEMENTS, iteration 11 method; `cc_bench/work/oracle_iter11.py`, `oracle2_iter11.py`).
20. **Recalibrate the ceiling for the time span you gate on.** The footage vs itself ≥ 1 s apart within 3 s scores coarse 0.873 (min 0.802), against 0.824 for frames 9–27 s apart. Report the score at both ceilings.
21. **`bpy.data.is_dirty` doesn't track script edits.** It stayed False after a script added nodes and a driver. Revert rejected rounds by reloading the checkpoint, never by "it's not dirty".
22. **Score sequences in mono.** With the stereo pivot LEFT, a mono render (multiview off) equals the left eye (truth mean diff 9e-6, identical score) at half the cost. A render border around the window is *not* equivalent (−0.0015 from changed sampling) and saves only ~28%.
23. **A shadow has to remove light the region already gets.** Iteration 12's near water was already brighter than the footage, so a new shadow-casting sun only brightened it (f1 0.81 at energy 8). The fix was rerouting: exclude the receiver from the old sun (its light-linking collection, EXCLUDE), give a new sun at the footage's direction that receiver plus a blocker collection (casters + every in-frame solid object, not the water surface), and match energy by sin(elevation). Before building casters, measure each lamp's share of the region with a one-frame exclude test (the scene Sun gave 41 of the water's 152 levels). Then raise the shadow sun for streak contrast (energy 7 → 12 helped).
24. **Find what the refracted rays actually hit before tuning anything under water.** Iteration 12 concluded "a lit bed barely shows through the water (~10 %)". The real cause, found in iteration 13: a stand-in plane (FarWater) sat 6 cm under the Ocean surface, so every refracted ray hit its sky mirror (the "milky" look), and the water surface blocked the sun from the bed. Ray-cast the window's pixels through the surface and list *every* hit (don't skip "water" objects). Make stand-ins invisible to transmission/shadow/diffuse rays rather than cutting holes (an Ocean patch may not cover every far ray). Keep the bed geometry above any flattened DEM floor (the DEM has no bathymetry), and carry the real depth as an attribute that drives absorption (`cc_bench/work/build_bed_iter13.py`).
25. **Shadow casters are the scene, not props: build the surrounding forest, then let the footage clear it.** Streaks back-projected onto Z = 0 through probe rays give the sun azimuth (parallel trunk shadows). Build the real surroundings (Lake Champlain: a continuous leaf-bare shore forest all round the camera; John: what is inside the frame extends outside it). Fold fitted trees in, exclude trees visible through the window (test against the window mesh's *loop triangles*), and remove only trees whose sun-shadow footprint lands on water the footage shows unshaded (`clear_forest_iter12.py`). Bare crowns must be thin (limbs ~2 cm, twigs ≥ 3 mm), or their shadows come out 5× too dark. `cc_bench/work/fit_iter12.py`, `build_forest_iter12.py`, `attrib_iter12.py`.
26. **Replace cards with real geometry by coverage, not count.** Twigs at 13 m are sub-pixel. Match the card's coverage band and tone (density ×2 lost 0.028; tone has a narrow optimum), and keep any silhouette channel the card also carried as its own card (`build_wall_iter12.py`).
27. **`guard_v2.py` reads the left half of an SBS image.** Wrap a mono render first (`cc_bench/work/sbs_iter12.py`). Fed raw, it reports a false FAIL (frac_black 0.087).
28. **Screen water levers on spread frames, never on frame 1 alone.** A clear-water variant scored f1 +0.0084 and grid −0.0072 / −0.0185: the wave state differs per frame. Screen on 10 frames spread over the sequence, confirm on the 30-frame grid, and split the SSIM terms (l, c, s) per region (`cc_bench/work/lcs_iter13.py`) to see whether a loss is level or structure.
29. **Bound the gate with a blur-scale oracle before building albedo or bed levers.** Correct the water with G_σ(footage mean − CG mean) at σ = 4…64 px. On Lake Champlain the gate needs σ ≈ 8 px (the footage's own pattern); σ ≥ 16 is worth ≤ +0.02. That is a rules question for the owner (no footage pixels), not more rounds.
30. **Re-test "visible_glossy off" whenever the water's reflectance changes.** Iteration 10 hid tree and snag reflections because the water was a near-mirror. With clear water (iteration 13) letting everything reflect gained +0.0086 / +0.0080 on all 30 frames and halved the side-water seam step. Check the side water with `cc_bench/work/guard_side_iter13.py`.
31. **Clear water exposes the surface's normal noise.** Strong bump layers (Distance 1 m) tilt facets into high-Fresnel sky reflection and scramble the refracted bed. Calm the bumps inshore and keep ripples beyond a fetch distance (`cc_bench/work/ripple_iter13.py`, a DEM shore-distance lookup by world position, packed into the .blend).

32. **When the owner allows footage-derived detail, fit it through the renders; never paste the footage.** Project once from the camera to learn which surface point each pixel sees (through refraction: a temporary emission-of-world-xy material on the target, a pure Refraction BSDF on flat water, EXR), bake into a world-anchored texture, and fit a *gain* on the target's albedo with Newton steps against the CG median of spread frames: dG = (footage temporal median − CG median) / (CG(G=2) − CG(G=1)). The CG's own reflection, haze and shadows stay on top, so nothing is baked twice. Feather the gain to 1 inside the window edge and keep an amount switch to report the score with and without it (`cc_bench/work/bedmap_iter14.py`, `lbfd_iter14.py`, `install_lbfd_iter14.py`; Lake Champlain +0.060 mean / +0.062 min, all gain from the texture).
33. **A gain map can't go below the floor.** If many pixels hit the gain's lower clamp while still too bright, some other term (turbidity, haze, reflection) puts light under the target. Lower that term, then refit (Lake Champlain: 14 % of bed pixels at the floor; turbidity 5 % → 1.5 % gained +0.008 / +0.013 after the refit, and was slightly negative before it).

34. **Fit a static texture to the length you deliver, and measure the footage camera's drift first.** Lake Champlain's lakebed gain, fitted on the first 3 s, scored 0.886 mean / 0.818 min over the 27 s shot. Refitting on the 81-frame median of the whole shot (every 30th frame) lifted it to 0.900 / 0.835, at the cost of the 3 s margin (grid min 0.927 → 0.906). The rest is the footage camera wandering up to 5.6 px (~1°) while the CG camera is fixed: per-second score vs |drift| r = −0.74, about −0.013 per pixel. Phase-correlate the textured static content of the window (far shore, snag, trees) against frame 1 before fitting (`cc_bench/work/drift_iter15.py`); no static scene lever recovers drift.
35. **Re-packing a packed image keeps its OLD bytes.** `img.pixels.foreach_set(...)` + `img.save()` + `img.pack()` on an image that was already packed renders the new pixels in this session, but saves the previous packed data: the reopened bench carried iteration 14's texture byte for byte. Remove and recreate a packed image before writing new pixels (`install_lbfd_iter15.py`), and always compare the reopened image's pixels against the source array.

36. **Stabilise the footage, not the camera, and feather only outside the image.** Lake Champlain's camera drifted up to 29 video px, with 0.7° of roll, over 27 s.
   - Measure: phase-correlate 56 tiles of the static rows against frame 0 and fit a per-frame affine (`drift_video_iter16.py`); it agreed with the render-space drift at r 0.995.
   - Smooth (`drift_smooth_iter16.py`), then keyframe the six affine terms on the VideoMaterial UV (`install_stab_iter16.py`).
   - Result: residual ≤ 0.21 px. A clamp at the image edge smeared a darker band, and the score's ~88 px SSIM window spread its cost over the whole top band (−0.12 there). Fade to the CG only *beyond* the image edge (4 px) instead; fading inside it also softened the undrifted window (f1 −0.003).
   - Re-render the truth after stabilising: the window shows the stabilised footage.

37. **Random per-point depth is not 3D: geometry must be structurally coherent to fuse in stereo.** Lake Champlain iteration 16 replaced a conifer card with 27 k tiny clumps, each pushed to its own random depth along its camera ray. The left eye kept the card's silhouette, so the mono score barely moved. In John's red-cyan anaglyph it read as static: neighbouring specks disagreed in depth by up to 3 m and the eyes could not fuse them.
    - Build foliage as structure: needles attached to branchlets, branchlets to branches, branches to the trunk. Then neighbouring points share a depth.
    - Check with an anaglyph crop and a block-matched disparity map, before and after (`cc_bench/work/stereo_iter17.py`).
    - A mono score can't see this. Iteration 17's real conifers fused (in-frame outliers 5.0 % → 1.5 %) but cost −0.038 per frame.
    - The cost came from losing what the speck haze had been faking: the footage's dense twig mesh in front of the tree. When a "3D" replacement scores suspiciously like the card it replaced, find out what the card was standing in for.

38. **A score that rewards noise can be imitating a real missing object: find the object.** Then split SSIM into luminance, contrast and structure before trusting the fix. Lake Champlain iteration 16's pale random-depth specks scored well because they stood in for a dense pale twig mesh in front of the footage conifer. Iteration 18 built that mesh for real (recursive tube twigs on the traced trees) and recovered tone and contrast (l 0.991, c 0.930), but only +0.011 of the score. The specks' structure term (0.64 vs 0.45) came from copying the footage's exact layout through a traced card, which no honest, untraced geometry can reproduce. Also: compare seeds before crediting a parameter (±0.007 spread on one setting), and run the seam guard on every changed state (iteration 17 skipped it and hid a +42 dLum right-edge failure).

## Related

- `blender-blast-review`: frame-spread and GLM qualitative review before any encode.
- `blender-blast-render`: render settings, VR180 fisheye, SBS.
- `.claude/rules/blender.md`: MCP wrapper (§1), GPU safety (§2), preservation invariant (§7), orphan trap (§15), fisheye (§17).

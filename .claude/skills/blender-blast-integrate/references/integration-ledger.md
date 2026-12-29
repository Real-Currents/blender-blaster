# Integration improvements ledger

Every lever tried while matching CG to source footage, whether kept or not. Each entry records **how**: the exact property or node edit, the measurement before and after, and where the evidence lives. Append a new entry after every round. Never rewrite old entries; if a later round overturns one, add a new entry that says so.

Format:

```
### <date> · <world> · <round id> · KEPT | REVERTED | NO EFFECT
Lever: <one line>
How: <exact datablock.property = value, node graph edit, or operator>
Measured: <metric: before → after> (<region / frame / eye / resolution>)
Why it worked / failed: <one or two lines>
Evidence: <scores log line, render paths>
```

---

## Lake Champlain (EdgeBench, `bench_Lake_Champlain_nicole.blend`)

### 2026-11-15 · lake-champlain · repair Option D · KEPT
Lever: Make the VideoPlane window persist in a comp file whose scene is linked.
How: `LakeChamplain3D` is a linked scene (`scene.library` set), so every override route fails. Make-local of Camera.001, VideoPlane and VideoMaterial (+ their data). Then `VideoPlane.hide_render = False` and a 65/35 Transparent-BSDF Mix (Fac 0.65) on the local VideoMaterial.
Measured: placement SSOT diff 89 fields, 0 fails <1e-4; reopen keeps hide_render False and opacity 0.65.
Why it worked / failed: Library overrides can't take an object whose parent scene is linked. Make-local is the only in-file route, and it breaks the live link to `Lake_Champlain.blend`.
Evidence: `cc_bench/work/repair_report.md` (Option A, A′, D sections), `repair_ssot_check.json`.

### 2026-11-15 · lake-champlain · arena r6 step 1 · KEPT
Lever: Water to the lens (flood the near bank).
How: `lc_water_instance.location.z = 0.3` (was −0.5).
Measured: env water-band RGB distance to footage water (113,124,134): 77 → 55.4 (frame 0, left eye, rows 1500–1750 at 2048²).
Why it worked / failed: In the footage the water runs to the lens with no near bank. Raising the instance floods the low near-shore terrain. The near-field band got slightly darker and more flooded (63,78,95 vs 66,82,99).
Evidence: `cc_bench/work/scores_log.md` ARENA ROUND 6.

### 2026-11-15 · lake-champlain · arena r6 step 2 · NO EFFECT (kept as neutral)
Lever: Water glossy color toward the footage tone.
How: DynamicWaterMaterial glossy color (0.92,0.95,1.0) → (0.70,0.78,0.88).
Measured: water band identical (87.5,108.8,132.5) at frame 0.
Why it worked / failed: At this camera height and angle the glossy lobe doesn't reach the sampled band.
Evidence: `scores_log.md` ARENA ROUND 6 isolation findings.

### 2026-11-15 · lake-champlain · arena r6 step 3 · REVERTED
Lever: Lower world strength to bring sky R down to the footage.
How: world Background strength 2.4 → 2.2.
Measured: sky R 127.1 → 122.5 (footage 126), but G −26 and B −39; sky distance 57.2 → 67.8; combined error 109.4 → 131.5.
Why it worked / failed: Strength scales every channel. The sky's hue/saturation error isn't a brightness error.
Evidence: `scores_log.md` ARENA ROUND 6 (r6-full vs r6-str24).

### 2026-11-15 · lake-champlain · iteration 7 · REVERTED
Lever: Saturate the sky with a HueSat node on the world.
How: World `LakeChamplainSky`: Sky Texture → Hue/Saturation/Value (Saturation 1.9) → Background.
Measured: sky S 0.262 → 0.712 (footage 0.458; overshoot), R 139 → 56 (footage 114), top-edge seam dLum 6.0 → 25.5, dS 0.005 → −0.246.
Why it worked / failed: S responds about +0.5 per unit of Saturation, but the boost crushes R and makes the CG sky stand out from the window.
Evidence: `scores_log.md` ITERATION 7, `renders/iter7/tuned_sat19_*`.

### 2026-11-15 · lake-champlain · iteration 8 sat14 · REVERTED
Lever: Same HueSat lever, calibrated to Saturation 1.4.
How: as above, Saturation 1.4.
Measured: sky S 0.603 (still overshoots 0.458); seam top dLum 23.6, dS −0.217; left/right dS −0.068/−0.072 (limits +3 / +0.03).
Why it worked / failed: A sky-only saturation boost is the wrong lever at any strength. Sky color has to come from the sky model or HDRI.
Evidence: `scores_log.md` ITERATION 8, `renders/iter8/sat14_*`.

### 2026-11-15 · lake-champlain · iteration 8 exposure · REVERTED
Lever: Lower the AgX Punchy exposure.
How: `scene.view_settings.exposure` 1.5 → 1.0 and → 0.7 (measured separately).
Measured: seam per edge unchanged (top dLum 6.0 / 6.6 / 6.9); window lum 169.9 → 153.6 → 143.1; sky V moved away from the footage 0.854.
Why it worked / failed: Exposure shifts CG and window together, so it can't close a content gap at the seam.
Evidence: `scores_log.md` ITERATION 8, `renders/iter8/exp1p0_*`, `exp0p7_*`.

### 2026-11-15 · lake-champlain · iteration 8 water_tint1 · NO EFFECT
Lever: Tint the water toward the footage water (113,124,134).
How: `Water_ToneTint` on the make-local'd DynamicWaterMaterial.
Measured: render pixel-identical to the baseline (mean |diff| 0.000).
Why it worked / failed: Orphan trap. Make-local produced a local `lc_water` copy, but `lc_water_instance` still instances the linked `lc_water` from `modules/lc_water.blend`, so the edited copy never rendered. Always prove a lever is live with a render diff before measuring it.
Evidence: `scores_log.md` ITERATION 8 close-out, `renders/iter8/water_tint1_*`.

### 2026-11-15 · lake-champlain · metric · VOIDED
Lever: (metric, not scene) The truth render behind "13.76 dB / 0.874 SSIM".
How: `make_truth.py` placed the VideoPlane on the camera and rendered at frame 267.
Measured: the truth image shows a hazy sky over a navy gradient, with none of the footage's trees, ridge or dock.
Why it worked / failed: The plane never showed the footage. Two smooth gradients that share black fisheye corners score high SSIM. All scores against this truth are void; rebuild the truth from the real video (SKILL.md Step 1).
Evidence: `cc_bench/work/renders/compare/truth_f0267_.png`, `cc_bench/work/scene_tree.md`.

### 2026-11-16 · lake-champlain · iteration 9 r1 · KEPT
Lever: Brighten the sky to the footage (metric v2: CG vs the real video inside the window).
How: World `LakeChamplainSky` (Hosek-Wilkie Sky Texture → Background) `Background.inputs['Strength']` 3.0 → 3.7.
Measured: integration 0.515 → 0.526 (coarse SSIM 8× 0.4247 → 0.4338; strict footprint SSIM 0.5168 → 0.5194); top window band lum 155 → 165 (truth 170); plane-on seam top dLum 6.0 → 2.2 (frame 1, left eye, 1024²).
Why it worked / failed: The CG sky was uniformly ~10% darker than the footage in all three channels and at every row, a pure brightness error. This is unlike arena r6 step 3, a strength *cut* on the old HDRI world, where the error was hue and not brightness.
Evidence: `cc_bench/work/scores_log.md` ITERATION 9 r1, `renders/iter9/scene_r1_sky37.png`, `planeon_r1_sky37.png`.

### 2026-11-16 · lake-champlain · iteration 9 r2/r2c · KEPT (r2c)
Lever: Fill the lake where the Ocean patch ends (the left of the window showed bare beige LakeBed and sunken terrain).
How: New LOCAL object `FarWater` (8 km quad centred on Camera.001 xy, z −0.06) in a new local collection `lc_iter9_additions` linked to LakeChamplain3D, so no module edit is needed. Material `FarWaterMaterial` Principled: base (0.05,0.08,0.10), Roughness 0.1, Specular IOR Level 0.1, IOR 1.33.
Measured: integration 0.526 → 0.537 (coarse 0.4338 → 0.4425). Sweep: (0.04,0.07,0.09)/r0.2/spec0.5 → 0.529; (0.10,0.14,0.17)/r0.45/spec0.15 → 0.528 (brighter: diffuse lit by sun); (0.02,0.035,0.045)/r0.2/spec0.5 → 0.529; spec 0.2 → 0.531; C → 0.537.
Why it worked / failed: A ray-cast through the VideoPlane quad showed the 300 m Ocean patch's west edge sits at the camera. Every ray toward the left of the window exits the water and hits LakeBed (z −0.5) or terrain (z −3.3). At grazing angles default specular mirrors the near-white horizon sky, so low Specular IOR Level matters more than base colour. A lighter base gets lit by the sun and goes brighter, not darker.
Evidence: `scores_log.md` ITERATION 9 r2–r2c, `renders/iter9/scene_r2*.png`.

### 2026-11-16 · lake-champlain · iteration 9 r3/r3b · REVERTED
Lever: Procedural right tree wall (footage: pale bare trunks + conifer framing the right third of the window).
How: New local mesh `RightTreeWall` (bmesh cylinders along rays through the right of the VideoPlane quad, 10–20 m out, 12–19 m tall) + cone `RightConifer`. r3b: thinner trunks, recursive branches, `visible_glossy = False`.
Measured: integration 0.537 → 0.518 (r3) / 0.514 (r3b); right-third SSIM 0.314 → 0.124 / 0.192.
Why it worked / failed: The footage's wall is subtle (lum 145–165 against sky 166–192). The CG wall came out much darker (99–150) and put structure where the footage has none, and SSIM punishes misplaced structure more than it rewards a closer mean. In r3 the Ocean water also mirrored the trunks into long streaks the choppy footage water doesn't have. Before adding geometry, print the region's luminance layout (12×8 grid) for truth vs scene, and match that layout instead of the feature list.
Evidence: `scores_log.md` ITERATION 9 r3/r3b, `renders/iter9/scene_r3*.png`.

### 2026-11-16 · lake-champlain · iteration 9 r4 · KEPT (largest gain so far)
Lever: Remove the CG's misplaced dark `DeadTrees` cluster (and with it their mirror reflections) from the deliverable scene.
How: Without touching the module or the other scene: `loc = linked_lc_foreground.copy()` (a local collection holding the same linked objects), `loc.objects.unlink(DeadTrees)`, new local empty `lc_foreground_instance_lc3d` (instance_type COLLECTION, instance_collection = loc, `matrix_world` copied from the linked empty, delta 0), then `LakeChamplain3D.collection.objects.unlink(linked_empty)`. Unlinking a linked object from a LOCAL scene collection persists across reopen. `seq000_first_descent` keeps its own empty.
Measured: integration 0.537 → 0.672 (coarse 0.4425 → 0.5535; strict footprint SSIM 0.522 → 0.596; PSNR 16.67 → 17.93; centre third 0.578 → 0.687, right third 0.314 → 0.426).
Why it worked / failed: A luminance grid showed the dark blue-gray DeadTrees (133–142) sitting where the footage shows open sky (187–194), plus their reflections darkening the near water. Deleting wrong structure gained more than any additive lever. This is also the general route around pitfall 2 (make-local orphan): copy the linked collection locally, instance it with a new local empty, and unlink the linked empty from the deliverable scene only.
Evidence: `scores_log.md` ITERATION 9 r4, `renders/iter9/scene_r4_no_deadtrees.png`, `planeon_r4.png`.

### 2026-11-16 · lake-champlain · iteration 9 r5 · KEPT
Lever: Move the snag to where the footage has it.
How: `lc_foreground_lc3d.objects.unlink(SubmergedLogs)` (it sat at window fx .25–.38 where the footage is open water); new local `LeaningSnag`: bmesh cylinder r 0.16 → 0.09 m, base where the camera ray through window (fx .08, fy .77) meets z 0 (~7.4 m out), leaning to the ray point at (fx −.10, fy .50); 9 thin root branches along the water to fx .30; material dark bark (0.07,0.055,0.045); `visible_glossy = False`.
Measured: integration 0.672 → 0.706 (coarse 0.5535 → 0.582; strict 0.596 → 0.602; left third 0.675 → 0.686; left column at fy .67 lum 176 → 129, truth 121).
Why it worked / failed: Placing geometry by casting rays through the VideoPlane quad puts it exactly where the footage shows the feature. Moving wrong-place structure to the right place gains twice: it removes the error and adds the match.
Evidence: `scores_log.md` ITERATION 9 r5, `renders/iter9/scene_r5_snag.png`, `planeon_r5.png`.

### 2026-11-16 · lake-champlain · iteration 9 r6 · KEPT (r6d, haze 0.6)
Lever: Make the far shore read as the footage's hazy forested ridge.
How: (a) Local terrain swap. `Terrain.copy()` gives a local object that shares the linked 9.2M-poly mesh and copies the Displace modifier. Set `material_slots[0].link = 'OBJECT'` with a local copy of TerrainBryce (`TerrainForest_lc3d`), put it in a new local collection, instance that with a new local empty (matrix copied exactly), and unlink the linked empty from the deliverable scene. Verified pixel-identical to the prior render (mean |diff| 0.0) before any edit. (b) `Specular IOR Level` 0.5 → 0. (c) Aerial perspective, view-independent: base = Mix(ramp, (0.30,0.33,0.36)), Factor = MapRange(VectorMath DISTANCE(Geometry.Position, fixed camera anchor (10.574,−35.4302,1.67)), 300 → 3000 m, 0 → 0.6, clamped).
Measured: integration 0.706 → 0.743 (coarse 0.582 → 0.6125; PSNR 18.47 → 18.91). The ramp ×0.6/×0.4 alone gave NO EFFECT (0.7067/0.7058). Spec 0 alone gave 0.724 but overshot the ridge to green 83–103 (footage 131–138). Haze 0.6 put the ridge at (132,149,154); haze 0.85 gave 0.742.
Why it worked / failed: Distant terrain is seen at grazing angles, so its brightness came from the Fresnel sky sheen, not albedo. Darkening albedo does nothing until specular is off. Then the footage's blue-gray needs aerial perspective. A distance-from-fixed-anchor MapRange is safe for VR180 (no camera or window space) and follows blender.md §13 (Position only through an explicit MapRange).
Evidence: `scores_log.md` ITERATION 9 r6a–r6d, `renders/iter9/scene_r6*.png`, `planeon_r6.png`.

### 2026-11-16 · lake-champlain · iteration 9 r7 · KEPT
Lever: Right tree wall, rebuilt to match the footage's luminance GRADIENT, not its feature list.
How: New local `RightTreeWall`: 60 trunks r 2.5–5 cm, fx = 0.70 + 0.33·sqrt(u) (denser toward the right edge), 12–22 m out (base where the camera ray meets the water), 14–20 m tall, 5–9 recursive twig branches each (depth 3), pale bark (0.32,0.28,0.24), `visible_glossy = False`, no conifer. The material must be recreated if a save has purged it (zero-user datablocks are not saved).
Measured: integration 0.743 → 0.753 (coarse 0.6125 → 0.6208, PSNR 18.91 → 19.19); right-column lum at fy .17–.58 = 143–154 (footage 144–149). Strict footprint SSIM fell 0.603 → 0.567 and the right third 0.425 → 0.318.
Why it worked / failed: The footage's wall averages to sky × partial coverage (~0.1 → 0.5 toward the edge). Thin trunks plus fine twigs reproduce that average where thick trunks (r3) or a cone (r3b) cannot. Fine real texture never aligns per pixel, so strict SSIM drops even as the layout improves. Judge by the calibrated metric.
Evidence: `scores_log.md` ITERATION 9 r7, `renders/iter9/scene_r7_lightwall.png`, `planeon_r7.png`.

### 2026-11-16 · lake-champlain · iteration 9 r7–r7d · REVERTED (overturns the r7 KEPT entry above)
Lever: Right tree wall, retried with seam-safe density profiles.
How: As r7, plus: r7b an extension object (60 trunks, fx 1.0–1.35); r7c one wall with density ramping fx .70→.95 then flat to 1.35 (147 trunks); r7d r7's in-window ramp (50 trunks) plus a flat, lower outside density (80 trunks).
Measured: r7 0.753 failed the right-edge seam (|dLum| +6.1, |dS| +0.046). It had been saved BEFORE the guard ran, so always run the guard before saving. r7b 0.754 failed the seam (+12.9: density peak just outside the border). r7c 0.721 passed the seam. r7d 0.739 passed the seam. All below or at r6 (0.743) once the seam holds, so the scene was reverted to r6 (render pixel-identical, diff 0.0).
Why it worked / failed: The wall's coarse-SSIM gain (~+0.01) is about the size of its seed-to-seed variance (r7 0.753 vs r7d 0.739 with similar in-window profiles). Any wall that stops at the window border creates a step at the seam, because the window blends 35% footage over the CG. A wall worth keeping needs a footage-calibrated density that continues past the frame, and should be judged over 2–3 seeds, not one.
Evidence: `scores_log.md` ITERATION 9 r7–r7d, `renders/iter9/scene_r7*.png`, `planeon_r7*.png`.

### 2026-11-16 · lake-champlain · iteration 9 r8 · NO GAIN (water tone; swap kept)
Lever: Pull the CG water's blue cast toward the footage's neutral and warm gray.
How: (a) Local water swap, same route as r4/r6. Copy each object of the linked `lc_water` (`obj.copy()` copies the Ocean modifier AND its `time` driver), use OBJECT-level local material copies, add a new local empty (matrix copied), and unlink the linked empty from the deliverable scene. Verified pixel-identical (diff 0.0). (b) Tone edits on `DynamicWaterMaterial_lc3d`.
Measured: V1 (glossy tint neutral + roughness 0.02 → 0.12 + neutral depth ramp) 0.743 → 0.719. Principled Specular IOR Level 0.3/0.15 → 0.743/0.742 (no effect). Glossy tint alone (0.70,0.74,0.76)/(0.60,0.62,0.62) → 0.740/0.743. These were live (strict SSIM 0.603 → 0.607, PSNR 18.91 → 19.39) but gave no primary gain.
Why it worked / failed: The visible water comes from the Glossy branch of the Mix Shader (Principled specular does nothing). Higher roughness reflects more of the blue upper sky, so the water gets brighter and bluer, not grayer. This overturns "glossy NO EFFECT" from arena r6, which likely edited data that never rendered. At coarse scale the water bands are limited by structure (shadows, snag tangle, sand patches), not mean tone.
Evidence: `scores_log.md` ITERATION 9 r8–r8c, `renders/iter9/scene_r8*.png`.

### 2026-11-16 · lake-champlain · iteration 9 r9 · KEPT
Lever: The footage's dark bottom-right corner (a wet log at the waterline).
How: New local `NearLog`: a 10-segment capped cylinder r 0.17 m between the points where the camera rays through window (fx .84, fy .995) and (fx 1.02, fy .92) reach z 0.1 (3.3–4.3 m out); `visible_glossy = False`; bark (0.12,0.10,0.08), roughness 0.5.
Measured: integration 0.743 → 0.753 (coarse 0.6125 → 0.6206). Bark sweep (0.03,0.025,0.02) 0.750 / (0.06,0.05,0.04) 0.752 / (0.12,0.10,0.08) 0.753. Corner lum 145 → 89 (footage 104).
Why it worked / failed: A large, dark, deterministic feature at a known window position is exactly what coarse SSIM rewards. Wet bark under AgX Punchy at exposure 1.5 needs a lighter albedo than its look suggests.
Evidence: `scores_log.md` ITERATION 9 r9, `renders/iter9/scene_r9*.png`, `planeon_r9.png`.

### 2026-11-16 · lake-champlain · iteration 9 r10 · NO EFFECT → r10b KEPT
Lever: The footage's sky gets brighter toward the left of view; the CG sky was uniform horizontally.
How: r10 `Sky Texture.sun_rotation` 0.1 → 1.8/2.6/3.4 gave pixel-identical renders, because the HOSEK_WILKIE model ignores `sun_rotation` (that's a Nishita property). r10b: `Sky Texture.sun_direction` (0,0,1) → the Sun lamp's toward-sun vector (−0.5265, 0.6275, 0.5736), az 130° el 35°. The sky's sun had been at the zenith, inconsistent with the lamp. Background strength re-swept 3.7/3.0/2.5 → kept 3.0.
Measured: integration 0.753 → 0.755 (str 3.7: 0.752; 2.5: 0.755). The top-row gradient became left 186 → right 149 (footage 178 → 156). Seam top |dS| +0.028 (limit 0.03).
Why it worked / failed: A zenith sun makes Hosek-Wilkie azimuthally symmetric. Aligning it with the lamp gives the brightness gradient the footage shows, and makes sky and sunlight physically consistent. Read which properties the chosen sky model uses before sweeping one.
Evidence: `scores_log.md` ITERATION 9 r10/r10b, `renders/iter9/scene_r10*.png`, `planeon_r10b.png`, `scene_r10b_reopened.png`.

### 2026-11-16 · lake-champlain · iteration 9 r11/r12 · REVERTED
Lever: r11 flood the near-left bank; r12 thicken the snag's root tangle.
How: r11 raised the LOCAL water objects inside their local collection (WaterPlane_lc3d +0.2, LakeBed_lc3d +0.2, FarWater → +0.14), leaving the instance empties alone per the preservation invariant. r12 rebuilt LeaningSnag with 22 branches (r 5–8 cm) along the water at window fx 0–.27, fy .70–.80.
Measured: r11 0.7552 → 0.7545; r12 → 0.7531.
Why it worked / failed: r11: the rising water swallowed the snag's dark tangle, which the coarse metric valued more than the flooded bank corner. r12: branches 2–3 px wide at ~7 m vanish at 8× coarse scale. Lever area must be judged at the metric's scale (~46 px across the window). Reverting by reloading the last verified checkpoint is clean when the only dirty state is the worker's own rejected edits.
Evidence: `scores_log.md` ITERATION 9 r11/r12, `renders/iter9/scene_r11_water_up20.png`, `scene_r12_snag_dense.png`.

### 2026-11-16 · lake-champlain · iteration 9 r13–r15 · REVERTED
Lever: r13 darker far water (FarWater spec 0.05/0); r14 less terrain haze (0.45/0.3); r15 a footage-silhouette LeftHeadland at ~900 m (dark forest, no spec; base sweep).
Measured: r13 0.7545/0.736; r14 0.7538/0.7517; r15 0.739/0.744/0.749 (best r10b 0.7552).
Why it worked / failed: r13: the band left over was Ocean water, not FarWater, and spec 0 over-darkened the left. r14: haze 0.6 was still optimal after the lighting change. r15: the silhouette's cell came out darker than the footage (105 vs 147). Placing by straight lines across the VideoPlane quad drifts from the true fisheye mapping near the window edges, so for edge features place with Blender's own camera ray (or a rendered marker probe), not quad-linear interpolation.
Evidence: `scores_log.md` ITERATION 9 r13–r15, `renders/iter9/scene_r13*`, `scene_r14*`, `scene_r15*`.

### 2026-11-16 · lake-champlain · metric v2 · ADOPTED (replaces the voided truth)
Lever: (metric, not scene) A truth built from the real footage, plus a calibrated primary score.
How: Truth = VideoPlane alone at 100% Emission (`VP_MixOpacity` fac 0), all else hidden, film transparent RGBA, Camera.001, frame 1 (= video frame 0), 1024² per eye, left eye. Footprint = alpha > 250 AND inside the image circle (13.1% of the eye). Primary = SSIM of the 8× box-downsampled bbox ÷ 0.824. Tool: `blender-blast-integrate/measure_footprint.py` (`score`, `calibrate`), which reproduces `cc_bench/work/measure_v2.py` exactly (0.5154 / 0.7552).
Measured: footage vs itself (drift-aligned 17,10 / 15,5 px): full-res SSIM 0.665 / 0.675; 8× 0.851 / 0.797; wrong-layout controls 0.41 (mirror) / 0.27 (40 px shift). Baseline CG: integration 0.515, strict 0.517 (higher than the footage vs itself unaligned, 0.43).
Why it worked / failed: Strict full-resolution SSIM can't reach 0.9 even for reality, and it rewards smooth CG. Calibrating against the footage's own frame-to-frame variation turns the target into "as close to frame 0 as the lake is to itself".
Evidence: `cc_bench/work/metric_v2.md`, `renders/iter9/truth_f1.png`, `scores_log.md` ITERATION 9 r0.

### 2026-11-16 · lake-champlain · iteration 10 r16 · KEPT (right tree wall + conifer + flooded trunks)
Lever: Hand-traced footage trees on the right wall: a coverage card for the twig mass, a near-black conifer, pale trunks, and four flooded trunks, all placed from footage pixels along exact camera rays.
How: (1) A ray probe: a 500 m emissive sphere centred on the camera with Object coordinates as colour, rendered to 32-bit EXR, gives a pixel → world-ray map (`cc_bench/work/probe_ray.py`, ±1 px on the quad corners). (2) A vertical wall plane through the traced waterline (rows 548 → z 0 at 12.4–14.5 m). A card is built as a ray∩plane lattice every 4 px, with per-vertex `cov`/`con` from ~25 hand-traced points (sky edge + conifer outline); `gen_iter10.py` → spec JSON → `build_iter10.py`. (3) Card shader: Mix(Transparent, Diffuse+Translucent 0.2) with fac = max(cov,con) × noise(0.7–1). Mass (0.38,0.33,0.26), conifer (0.05,0.055,0.03) at weight 0.95. Bark 0.5, trunks at 0.6× the traced width. (4) `TreeSun` (az 110, el 40, energy 8) light-linked to the tree collection only; the scene Sun excludes it. Trees `visible_glossy = False`. (5) No card above row 300 (top seam).
Measured: integration 0.755 → **0.811** (coarse 0.622 → 0.668; strict 0.601 → 0.586; PSNR 19.23 → 19.42). First build 0.732; Diffuse+Translucent bright card 0.68; global Sun behind-right 0.70; light-linked TreeSun 0.770 → no glossy 0.776; thinner/darker trunks + darker mass 0.786; near-black conifer 0.800 → second conifer trace 0.807 → pale bark 0.8095 → top-seam fix 0.811.
Why it worked / failed: Coarse SSIM is luminance-only, so the dark conifer column (footage 99–146 vs CG 150–157) was worth more than every colour fix combined. A flat card facing away from the sun reads blue. Lit by a sun it reads near-white under AgX (a red/blue diagnostic showed it opaque but whitened): a card has no self-shadow, so use a dark albedo. Moving the scene Sun to the footage's direction helped the trees but cost the ridge and water more (−0.074 combined), hence the light-linked TreeSun. Mirror streaks of trunks in the near water cost −0.016; the choppy real water barely reflects them.
Evidence: `scores_log.md` ITERATION 10 r16_*, `renders/iter10/scene_r16_*.png`, `planeon_r16_H4.png`, `scene_r16_reopened.png`, `gen_iter10.py`, `build_iter10.py`, `splice_iter10.py`.

### 2026-11-16 · lake-champlain · iteration 10 r17 · KEPT (snag + log re-placed by probe rays)
Lever: Re-place the iteration-9 LeaningSnag and NearLog, which were ~28 px off because quad-linear placement drifts near the window edges.
How: `gen_snaglog.py` → `build_snaglog.py` swaps the objects' mesh data (names, materials, visibility flags kept). Snag trunk traced from (323,512) to its base (358,574), extended outside the window to (300,471); 8 traced root-tangle segments; all on the vertical plane through the base facing the camera; trunk 10 px wide (r 0.17 m at 8.6 m). Log: ends (692,633) and (628,670) both on z 0.05 (3.6–4.1 m out), 14 px wide.
Measured: integration 0.811 → **0.8463** (coarse 0.668 → 0.697; strict 0.586 → 0.592; PSNR 19.42 → 20.21). Base z −0.15: 0.8259 (the tangle sank under the water) → 0.05: 0.8463 → 0.12: 0.8464 → 0.0: 0.8423. Tangle ×1.6 0.8446; trunk ×1.3 0.844; log 18 px 0.8458.
Why it worked / failed: A large dark feature counts for a lot at coarse scale only where it actually is. The same objects moved ~28 px gained more than any material change. Objects at the water line must sit above the Ocean surface (+5 cm) or the waves hide them.
Evidence: `scores_log.md` ITERATION 10 r17*, `renders/iter10/scene_r17*.png`, `planeon_r17.png`, `scene_r17_reopened.png`.

### 2026-11-16 · lake-champlain · iteration 10 r18 · KEPT (near-field glossy share, water tint) — seam-limited
Lever: The bench-local water shader put the Glossy mirror at its strongest right at the lens (`Map Range` distance 5→80 m ⇒ glossy share 1→0, × noise), the opposite of physical Fresnel (the footage looks down through clear shallows there).
How: `DynamicWaterMaterial_lc3d` (bench-local copy, module untouched). `Map Range` To Min 1.0 → 0.6. All `Depth Color Ramp` stops (0.02,0.08,0.12)/(0.05,0.18,0.20)/(0.12,0.15,0.10) → (0.45,0.6,0.8). The ramp is the Principled base colour, i.e. the transmission tint.
Measured: integration 0.8463 → **0.8552** (coarse 0.697 → 0.705; PSNR 20.21 → 20.24). Glossy off with the original dark ramp 0.818. Tint only 0.8464. Glossy 0.15 only 0.8266. Together: To Min 0 → 0.8624, 0.15 → 0.8634, but right-edge seam dS +0.031–0.034; 0.6 is the strongest setting that passes (+0.029).
Why it worked / failed: The two edits only work together. Less mirror alone shows the dark teal transmission tint; a lighter tint alone is hidden by the mirror. The window blends 35% sandy footage, so graying the CG water drops the blended side's saturation faster than the CG side's, and the seam guard caps the lever. Lakebed colour edits did nothing (diff 0.0001): rays through the water hit the near-shore terrain, not LakeBed_lc3d at z −0.5. Letting sunlight through the surface (`visible_shadow` False) scored lower than keeping it blocked.
Evidence: `scores_log.md` ITERATION 10 r18_*, `renders/iter10/scene_r18_*.png`, `planeon_r18*.png`.

### 2026-11-16 · lake-champlain · iteration 10 r19/r20 · REVERTED (wall fine-tuning, dock, foam, snag mirror)
Lever: r19 refine the wall from the coarse mean-error map (conifer fade at the base, dark waterline band, trunk widths); r20 add a traced dock, foam around the log, and the snag's reflection.
Measured: r19 0.833–0.842 (r17 0.8463); trunk width ×0.6 is the optimum (×1.0 0.832, ×0.4 0.842); trunks are worth +0.008, branches +0.004. r20 dock 0.8397, foam 0.8453, snag mirror 0.8437, all 0.8363.
Why it worked / failed: A mean-error map is the wrong guide for SSIM. The base was "too dark" in mean but its dark structure correlated, and removing it lost 0.013. The dock's dark front face mirrored in the water made it 14 px tall against the footage's 5 px. Oracle size (+0.005) does not survive imperfect rendering of small features.
Evidence: `scores_log.md` ITERATION 10 r19/r20, `renders/iter10/scene_r19_*.png`, `scene_r20_*.png`.

### 2026-11-16 · lake-champlain · iteration 10 r21/r22 · REVERTED (underwater sand band, TreeSun angle)
Lever: r21 an underwater sand band in the terrain ramp (the "lakebed" the camera sees through the water is the near-shore terrain); r22 TreeSun elevation/azimuth.
How: r21 `TerrainForest_lc3d` ramp: new stops at 0 and 0.011 (water level = (29.5 − 22.67)/599.6 = 0.0114) in sand (0.30,0.27,0.18)/(0.20,0.19,0.12)/(0.42,0.38,0.26); the forest ramp starts at 0.016. r22 TreeSun el 25/55 at az 110; az 120 at el 40.
Measured: r21 0.8547/0.8548/0.8549 (base 0.8552; live diff 1–3.6). r22 0.8543/0.8518/0.8429.
Why it worked / failed: The underwater colour is live but carries no structure the footage scores on. TreeSun az 110 el 40 is a sharp optimum: +10° in azimuth costs 0.012.
Evidence: `scores_log.md` ITERATION 10 r21/r22, `renders/iter10/scene_r21_*`, `scene_r22_*`.

### 2026-11-16 · lake-champlain · iteration 10 r23 · KEPT (traced conifer clumps)
Lever: The footage's conifer is dark foliage clumps with lighter gaps (coarse 99–135 dips), not a smooth dark cone.
How: `gen_iter10.py clumps=1`: conifer weight × (clump_base + (1 − clump_base) × max Gaussian(r) over 10 hand-traced clump centres (686,359), (671,377), (659,387), (655,419), (643,450), (661,505), (669,512), (688,330), (700,400), (700,460)). Kept clump_base 0.8, r 11 px.
Measured: integration 0.8552 → **0.8612** (coarse 0.7047 → 0.7096). Base 0.65/r7 0.8552 (live, flat), 0.8/r7 0.8597, 0.65/r11 0.8598, 0.9/r9 0.8599. Right seam dS +0.029 → +0.015.
Why it worked / failed: Subtle structure at the right positions helps; strong contrast (base 0.65, small r) moved the wall 15 levels and scored flat. The neutral grayer conifer also eased the right seam, which unlocked r24.
Evidence: `scores_log.md` ITERATION 10 r23, `renders/iter10/scene_r23_K*.png`, `planeon_r23_K4.png`.

### 2026-11-16 · lake-champlain · iteration 10 r24 · KEPT (water glossy share, using r23's seam headroom)
Lever: Push the near-field glossy share further down now that the right seam has headroom.
How: `DynamicWaterMaterial_lc3d` `Map Range` To Min 0.6 → 0.15 (0.3 and 0.45 also tried).
Measured: integration 0.8612 → **0.8674** (coarse 0.7096 → 0.7148; PSNR 20.39 → 20.75). 0.3 → 0.8627, 0.45 → 0.8635. Right seam +0.026, top +0.027. Final from disk (reopened): 0.8674, pixel-identical to the pre-save render; camera/VideoPlane matrix vs SSOT 4e-9; optics exact; VideoMaterial unchanged.
Why it worked / failed: Same physics as r18 (less mirror at the lens, where the footage looks down into the shallows); the seam guard, not the score, had set the limit.
Evidence: `scores_log.md` ITERATION 10 r24 / FINAL, `renders/iter10/scene_r24*.png`, `scene_FINAL_from_disk.png`, `compare_final.png`.

### 2026-11-16 · lake-champlain · iteration 10 r25 · KEPT (window at 65% video, John's instruction) + seam re-baseline
Lever: (presentation, not score) The in-scene video window shows the footage at ~65% opacity instead of 35%.
How: VideoMaterial `VP_MixOpacity` fac 0.65 → 0.35. In this file input 1 = Emission (video) and input 2 = Transparent, so the old 0.65 meant 35% video. Nothing else on VideoMaterial/VideoPlane changed. Plane-on seam guard re-baselined on the r25 plane-on render (`guard_v2.py` `GUARD_BASE=renders/iter10/baseline_35_planeon_r25.png`; old iteration-7 baseline kept as the default for reproducing old numbers).
Measured: integration 0.8674 → 0.8674 (truth and plane-hidden renders don't depend on Fac; scene diff 0.0001). Plane-on diff 0.468. Old vs new baseline seam (dLum/dS): top 6.0/0.005 → 3.5/0.061, bottom −6.6/−0.014 → 1.0/−0.003, left 2.2/0.005 → −0.5/0.040, right −5.1/−0.021 → 6.0/−0.044. Against the old baseline r25 would fail top (+0.056) and left (+0.035) purely from the opacity change. Border-stopping wall test (current wall cut at col 696): right-edge step +8.1 dLum / +0.044 dS at 65% video vs +13.6 / +0.047 at 35%, still FAIL. Re-tested seam-capped levers (water To Min 0, card above the window) now pass but score 0.8668/0.8673, no gain.
Why it worked / failed: A stronger video masks the CG's luminance discontinuity at the border, not its saturation discontinuity, so walls must still continue past the border. Seam limits are opacity-specific: re-baseline whenever the window opacity changes, as with gates (pitfall 7).
Evidence: `scores_log.md` ITERATION 10 r25/r26, `renders/iter10/planeon_r25*.png`, `planeon_r25_clip_v65.png`, `planeon_r25_clip_v35.png`, `planeon_r25_full_v35.png`, `baseline_35_planeon_r25.png`.

### 2026-11-16 · lake-champlain · iteration 11 r1 · KEPT (water time base = video time)
Lever: Make the water's animation run in footage time. Scene frame N shows video frame N−1 (movie image_user frame_start 1, offset 0; video 90 fps), but the Ocean time was a ping-pong ramp `(1 - cos(frame / 900 * 6.28318)) * 15` (0.07× real speed at f1, 9.4× at f225) and the bump-noise W drivers were `(frame/30) * k`.
How: `WaterPlane_lc3d` Ocean time driver → `frame / 90.0 * 1.0`; `DynamicWaterMaterial_lc3d` Noise W drivers `(frame/30) * k` → `(frame/90) * k`. `render.fps` (30) untouched: the timing choice waits on John's fps / movie-speed ruling.
Measured (frame-matched, window-alone truth per frame, every 9th frame of video 0–269): mean 0.8584 → 0.8581, **min 0.8318 → 0.8369**; frame-1 still 0.8674 unchanged. Near-water decorrelation now saturates at ~27 frames (0.3 s), like the footage; the old ramp saturated by lag 9. Crest max 8.5 cm over all 270 frames (clearance 1.585 m). Seam within 0.4 / 0.003 of the r25 baseline.
Why it worked / failed: Random waves can't line up with the footage frame by frame, so speed barely moves the mean; the ramp's 5–9× bursts made the late frames worst. The real time base removes them and is the only physically defensible speed.
Evidence: `scores_log.md` ITERATION 11 r1, `renders/iter11/seq_s_r1_t90.json`, `motion_s_r1_t90.json`, `crest_r1.json`.

### 2026-11-16 · lake-champlain · iteration 11 r2 · REJECTED (Ocean amplitude, both ways)
Lever: Match the footage's water motion amplitude (near-water temporal std 12.3 vs CG 4.9).
How: `WaterPlane_lc3d` Ocean `wave_scale` 0.075 → 0.15 and → 0.0375, 10-frame screen (every 27th frame).
Measured: ×2: mean 0.8507 / min 0.8275, std 6.6 (r1 0.8567 / 0.8369, std 4.9). ×0.5: 0.8618 / 0.8438, std 4.5.
Why it worked / failed: Waves can't align with the footage frame by frame, so wave contrast is uncorrelated structure, and SSIM falls as it rises. ×0.5 scored higher but moves away from the iteration's goal (emulate the footage's motion), so it was not kept silently; it's logged for John. Near-water std barely tracks displacement (floor = bump noise and glint flicker); the footage's motion is broad glint and caustic bands over a visible lakebed.
Evidence: `scores_log.md` ITERATION 11 r2, `renders/iter11/seq_scr_ws150.json`, `seq_scr_ws0375.json`.

### 2026-11-16 · lake-champlain · iteration 11 r3 · REJECTED (animated ripple bump on FarWater)
Lever: Give the static 8 km FarWater motion (far-water std CG 3.4 vs footage 6.5).
How: `FarWaterMaterial` Object-coords Mapping (0.8, 2, 1) → 4D Noise (W = `frame / 90.0 * 0.5`) → Bump 0.25 → Normal.
Measured: 0.8567 / 0.8375 vs 0.8567 / 0.8369; far-water std 3.45; render diff 0.054.
Why it worked / failed: Distant water at grazing angles mirrors a smooth sky; bending its normals changes almost nothing. The footage's far-water motion is sun glints and moving shore reflections.
Evidence: `scores_log.md` ITERATION 11 r3, `renders/iter11/seq_scr_fwbump.json`.

### 2026-11-16 · lake-champlain · iteration 11 · METHOD (sequence gate oracles: is a min-frame gate reachable?)
Lever: (diagnostic) Before grinding motion levers against a per-frame gate, bound what the water can reach.
How: `cc_bench/work/oracle_iter11.py` and `oracle2_iter11.py`. On each scored CG frame, paste into the water rows:
- the matching footage frame (exact);
- the footage's temporal mean (best static water);
- footage 1.5 s away (statistically perfect but uncorrelated waves);
- the blurred mean plus the CG's own motion × m.
Measured (min frame of 30, coarse ÷ 0.824):
- exact 1.077; mean 0.964; offset 0.919.
- mean blurred σ4 + CG motion 0.914; σ8 0.844 (≈ current CG 0.837); σ4 + 2× motion 0.880.
Why it worked / failed: It splits the gap into static look vs motion. Here the gate is blocked by the static near-water look (it needs the footage's lakebed/shadow pattern to ~4 px), not by the wave field. Uncorrelated motion always costs score (offset < tmean), so motion fidelity and a frame-matched SSIM gate conflict until the static look is near-exact.
Evidence: `scores_log.md` ITERATION 11 oracles, `renders/iter11/oracle_s_r25.json`, `oracle2_r1.json`.

### 2026-11-16 · lake-champlain · iteration 11 r4 · KEPT (90 fps scene, John's ruling "Real-time, 90 fps scene")
Lever: (timing) The footage and the CG both play at true speed.
How: LakeChamplain3D `render.fps` 30 → 90 (`fps_base` 1), frame range 0–899 → 1–270 (the 3 s test stretch). Movie mapping unchanged (scene frame N = video frame N−1 is real time at 90 fps). The r1 drivers already divide by 90 (§16).
Measured: render-neutral. Scene f100 mean diff 7e-5, window truth f100 9e-6: motion blur is off, drivers read `frame`, and image-texture movies don't rescale with scene fps. Crest max 8.5 cm over all 270 frames.
Why it worked / failed: It's a playback setting; the per-frame content was already timed to the video in r1. A 30 s shot at 90 fps is 2700 frames but the footage has 2430 (27 s), which is an open question for John.
Evidence: `scores_log.md` ITERATION 11 r4, `renders/iter11/s_r4_fps90/`, `truth_fps90/`, `crest_r4.json`.

### 2026-11-16 · lake-champlain · iteration 11 r5 · REJECTED (water speed factor 1.6)
Lever: Tune the real-time speed factor S (Ocean `frame / 90.0 * S`, noise W × S) to the footage's decorrelation curve.
How: Screened S 0.6 / 1.6 on 10 frames (anchors f1, f55; lags 3/9/27/90), then S 1.6 on the full 30-frame grid.
Measured: screen 0.8615 / 0.8542 (S 0.6), 0.8622 / 0.8561 (S 1), 0.8729 / 0.8576 (S 1.6). Full grid at S 1.6: 0.8593 / **0.8292** vs 0.8581 / 0.8369; f1 0.8638.
Why it worked / failed: With waves that can't align frame-for-frame, the speed factor only changes which random states land on the scored frames. A 10-frame screen can show ±0.01 "gains" that vanish on 30 frames, so judge speed by motion statistics, and confirm any score claim on the full grid. S 1.0–1.6 brackets the footage's decorrelation; 1.0 (true real time) kept.
Evidence: `scores_log.md` ITERATION 11 r5, `renders/iter11/seq_scr_spd*.json`, `seq_s_r5_spd160.json`.

### 2026-11-18 · lake-champlain · iteration 12 r1 · KEPT (off-frame shadow casters; the water's sun term moved to a shadowable caster sun)
Lever: Reproduce the footage's diagonal tree-shadow streaks on the shallows with real caster trees east of the camera, outside the VR180 hemisphere.
How: (1) Fit (`cc_bench/work/fit_iter12.py`): footage temporal-mean water minus an 18 px blur, back-projected through the probe rays onto Z = 0 into a 5 cm top-down map. Three trunk streaks at bearings 287–308° give a sun azimuth of 116° ± 10°, which agrees with iteration 10's TreeSun (az 110). Elevation is unidentifiable from the bed, so it is fixed at TreeSun's 40°. (2) Build (`build_iter12.py`, idempotent): local collection `lc_iter12_casters` linked to the scene, holding `Iter12_casters`, three bare trees 16 m tall placed 10 m up-sun of each streak. Each trunk leans 2–14° so its shadow follows its own streak bearing, and the crowns start at the height whose shadow ends where the streak fades. Bark (0.32,0.28,0.24), `visible_glossy` off. Also in the collection: `CasterSun` (az 116, el 40, angle 0.53°). (3) Light linking: CasterSun receivers = `WaterPlane_lc3d`, blockers = `Iter12_casters`. WaterPlane_lc3d is added (EXCLUDE) to the scene Sun's `LL_sun_exclude_trees`.
Measured: grid-30 mean/min 0.8581/0.8369 → **0.8716/0.8452**, 30/30 frames better; f1 0.8674 → 0.8763. Probes: CasterSun on the bed only (Terrain + LakeBed), e2 → f1 0.8733 with no visible streaks; e8 → 0.8109. With the water hidden the bed shadows are there: the CG water passes only ~10 % of the bed. The scene Sun supplies ~41 of the near water's ~152 luminance levels.
Why it worked / failed: The CG near water is already brighter than the footage, so adding a sun can only hurt. A shadow has to remove light the surface already gets, so the water's existing direct-sun term moves to the footage's sun direction and the casters shade it. Lighting the bed under the water is invisible here: Transmission 0.85 × tint (0.45,0.6,0.8) and the surface's own diffuse/specular dominate. Casters sit 93–113° off the camera axis, outside the 180° frame. The cost is the front-left Sun's glints on the near water (far-water band −0.0014).
Evidence: `scores_log.md` ITERATION 12 r1, `renders/iter12/fit_streaks.json`, `v_fit_topdown.png`, `r1b_e714/`, `v_r1_cgmean_top_footmean_bottom.png`, `diag_nowater_e8/`, `diag_sun_off_water/`.

### 2026-11-18 · lake-champlain · iteration 12 r2 · KEPT (CasterSun energy 12) / REJECTED (penumbra 1.5°, energy 5)
Lever: Shadow contrast and softness.
How: `CasterSun` energy 7.14 → 5 / 9.5 / 12; angle 0.53° → 1.5°. Screened on 10 frames, then 12 on the full grid.
Measured: 10-frame screen vs r1 0.8689/0.8452: e5 0.8606/0.8344, e9.5 0.8719/0.8487, e12 0.8720/0.8509, angle 1.5° 0.8683/0.8419. Full grid e12: **0.8744/0.8509**, 27/30 better; f1 0.8768.
Why it worked / failed: SSIM rewards the streak's structure (covariance) more than it penalizes the brighter mean. The footage streaks look soft because the water moves, not because of a wide penumbra, so a softer sun only blurs a correctly placed edge.
Evidence: `scores_log.md` ITERATION 12 r2, `renders/iter12/scr_e*/`, `scr_ang15/`.

### 2026-11-18 · lake-champlain · iteration 12 r3/r4 · KEPT (every in-frame solid object blocks the caster sun)
Lever: Physical consistency. One sun means all tree mass casts a shadow, not only the off-frame casters.
How: `LL_caster_blockers` += LeaningSnag, NearLog, Iter10_trunks, Iter10_branches, Iter10_flood, Iter10_flood_dark (r3); += WallMass (r4). The water surface stays out of the blocker set.
Measured: r3 0.8744/0.8509 → **0.8785/0.8554** (30/30; f1 0.8799; far water +0.0023, near right +0.0013). r4 → **0.8791/0.8567** (26/30; f1 0.8796).
Why it worked / failed: The flooded trunks and wall cast short ESE-sun shadows into the far band and the right shallows, where the footage has them too.
Evidence: `scores_log.md` ITERATION 12 r3/r4, `renders/iter12/scr_blk_inframe/`, `scr_blk_wall/`.

### 2026-11-18 · lake-champlain · iteration 12 r5–r7 + el · REJECTED (caster shape, extra caster, crown density, sun elevation)
Lever: Refine the caster geometry beyond the three fitted trunks.
How: `build_iter12.py` SPEC overrides, 10-frame screens vs r4 (0.8768/0.8567):
- thin upper stem with a bushier crown;
- trunks ×1.5;
- a 4th tree for a faint parallel streak;
- denser crowns;
- no crowns;
- el 35 / 45 (rebuilt, so the streaks stay put).
Measured: −0.0040/−0.0053, −0.0003/−0.0022, −0.0019/+0.0003, −0.0023/−0.0068, −0.0026/−0.0015, −0.0022/−0.0030, +0.0004/−0.0018.
Why it worked / failed: The three fitted trunks plus the original sparse crowns are a local optimum. Every guessed structure (extra streak, denser dapple) landed partly where the footage has none and cost more than it gained. The crowns do help (removing them −0.0026), and el 40–45 is flat. Across-shadow profiles show the CG streaks in the right place but 1.3–2× darker and narrower: the footage shadow lies on the bed and is smeared by refraction through moving waves, while the CG shadow sits on the surface. A wider sun doesn't reproduce that.
Evidence: `scores_log.md` ITERATION 12 r5–r7, `renders/iter12/scr_crown_a/`, `scr_thick15/`, `scr_tree4/`, `scr_dense/`, `scr_nocrown/`, `scr_el35/`, `scr_el45/`, `profile_iter12.py`.

### 2026-11-18 · lake-champlain · iteration 12 r8 · KEPT (continuous leaf-bare shore forest replaces per-streak casters; John's scene fact)
Lever: John's scene fact: "the shore is covered with trees, including behind the current camera"; early spring, bare deciduous with conifers mixed in. The casters become the forest itself, not props.
How: (1) Shoreline: terrain ray-cast on a 1 m grid within 120 m. (2) `build_forest_iter12.py`: 8 bare deciduous prototypes (12–20 m, PaleBarkMat) and 4 conifers (dark tiers), placed as linked duplicates on a 4 m Poisson scatter over all land within 100 m. A tree is excluded if any of 41 sample points would be seen through the window (VideoPlane loop triangles). The three fitted trees are folded in. (3) `clear_forest_iter12.py`: a tree is removed when its sun-shadow footprint on the visible shallows lands on water the footage shows unshaded (mean footage contrast > −5). This removed 3 trees on the point ESE of the camera. (4) Light follows the TreeSun pattern only: TreeSun receivers = lc_iter10_trees + the forest, and the scene Sun excludes the forest. CasterSun's shadow linking was dropped because it made no difference (mean diff 0.0001).
Measured: grid 0.8791/0.8567 → **0.8783/0.8561** (1/30 better; f1 0.8788). f1 probes:
- first forest 0.837 (dense crowns −0.032 near water; trees seen through the window −0.010, from a 2-triangle VideoPlane bug);
- lacier crowns 0.857; window test fixed 0.866;
- thin limbs 0.869; clearing 0.8785.
Why it worked / failed:
- A random forest puts trunks and crowns in the sun corridor whose shadows the footage doesn't have. Three such trees cost the whole −0.012, while the other 830 are neutral (the near water darkens −4 levels from sky occlusion, at no score cost).
- Bare crowns must be built thin (limbs ≈ 2 cm, twigs ≥ 3 mm). The first crowns shadowed 5× darker than the footage.
- The footage-consistency clearing is a data-driven gap, not hand placement: a tree can't stand where the footage shows sunlit water in its shadow.
Evidence: `scores_log.md` ITERATION 12 r8, `renders/iter12/r8_*`, `forest_shadow_hits2.json`, `terrain_r120.npy`, `attrib_iter12.py`.

### 2026-11-18 · lake-champlain · iteration 12 r9 · KEPT (WallMass card → real leaf-bare thicket; John: "Yes, replace it")
Lever: Replace iteration 10's flat semi-transparent twig-mass card with real branch geometry.
How: `build_wall_iter12.py`. WallMass is hidden. Its conifer silhouette lives on as `Iter10_conifer_card` (alpha from `con` only; out of scope). `Iter12_wall_thicket` holds 70 bare saplings (3.5–7 m, depth-4 twigs to 2.5 mm) on the card plane, x weighted by the card's twig coverage, ±1.5 m depth, tapering into the forest.
Measured (f1 vs r8 0.8788): card colour 0.8752, pale 0.8743, N 140 0.8503, N 45 0.8724, **mid tone (0.48,0.43,0.36) 0.8762**. Grid **0.8775/0.8572** vs 0.8783/0.8561 (−0.0007 mean, +0.0011 min). Seam right dS −0.028 better (the card's hard edge is gone).
Why it worked / failed: Real twigs at 13 m are sub-pixel, so coverage, not twig count, sets the wall's luminance. Twice the density turns the wall dark (−0.028). The card's smooth veil matched the footage's coarse mean slightly better above the waterline (−0.0018), but the real thicket gains in the far band and on the min frame.
Evidence: `scores_log.md` ITERATION 12 r9, `renders/iter12/r9_*`, `v_r9_wall_scene_top_planeon_bottom.png`.

### 2026-11-19 · lake-champlain · iteration 13 · METHOD (sun vs camera bearing; static-look oracle by blur scale)
Lever: (diagnostics) (1) Check a fitted sun against the real camera bearing and site. (2) Before building a parametric lakebed, bound what resolution of static water pattern the gate needs.
How: (1) Camera.001 bearing from its matrix (346.9°); anchor UTM → lat/lon (44.199° N, 73.358° W); solar position for the fitted azimuth over spring dates; footage glitter search (no water pixel ≥ 235 over 12 frames). (2) On each scored frame, add G_σ(footage temporal mean − CG temporal mean) to the water rows, σ = 4…64 px.
Measured: (1) az 116 / el 40 = ~Apr 20, 09:05 solar time; sun 129° off the view axis, no glitter path: consistent. (2) r9 mean/min: σ4 0.959/0.938, σ8 0.926/0.905, σ16 0.895/0.874, σ32 0.881/0.862, σ64 0.878/0.859 (none 0.875/0.857).
Why it worked / failed: The gate needs the footage's own water pattern at ~8 px (the coarse-pixel scale). Region-scale fits (σ ≥ 16) are worth ≤ +0.02. Under "no footage pixels / no projection", the gate is out of reach for lakebed levers alone. Report this before grinding albedo rounds.
Evidence: `cc_bench/work/scores_log.md` ITERATION 13 lever 1 and the static-look oracle.

### 2026-11-19 · lake-champlain · iteration 13 r1 · KEPT (a lakebed actually seen through clear water)
Lever: Lever 2 of the iteration 13 plan: make the near water a view down through clear shallows onto a lit, shelving bed.
How: (a) Findings first. The visible "bed" was a flat plane at −0.5. **FarWater (8 km) sat 6 cm under the Ocean surface**, so every refracted ray hit FarWater's sky mirror: that was the milky look. The water surface blocked the sun from the bed. The DEM has no bathymetry (hydro-flattened −0.5…−0.78). (b) Build: `bedfield_iter13.py` gives a depth profile from the distance to the DEM shoreline (shelf 0.15 m/m to 1.5 m, drop-off to 4 m from 8 m out). `build_bed_iter13.py` builds `Iter13_bed`, a 1 m grid + skirt whose **geometry stays ≥ −0.1** (above the DEM floor, and so the shadows land where the Z = 0 streak fit put them). The full profile lives in a `vdepth` point attribute that drives absorption, T = exp(−σ·vdepth·(1/|I.z| + 1/sin el)), base = albedo·T + deep·(1−T). The bed is a CasterSun receiver and excluded from the Sun. LakeBed_lc3d is hidden, WaterPlane `visible_shadow` off, FarWater transmission/shadow/diffuse-invisible (no mesh hole: the Ocean patch doesn't cover every far ray). (c) `apply_r1_iter13.py`: water transmission 0.85 → 0.95 (5 % turbidity), tint (0.45,0.6,0.8) → (0.24,0.32,0.45), bump strengths 1.2/0.9/0.7 → 0.30/0.225/0.175, CasterSun 12 → 24.
Measured: grid-30 0.8775/0.8572 → **0.8823/0.8595** (21/30); f1 0.8756; seam PASS. Frame-1 probes overfit: P (clear water, f1 0.8846) scored 0.8703/0.8387 on the grid. Screens (10 frames): Q1 (bed under the old water) 0.8720/0.8506; S1 (sun 24, albedo ½) 0.8719/0.8442; S4 (5 % turbidity, white tint) 0.8636/0.8451; S6/S7 (darker tint) 0.8770/0.8528, 0.8776/0.8519; S8/S9 (bumps 0.4×/0.25×) 0.8792/0.8553, 0.8796/0.8576; r1b (terrain visible to refracted rays again) 0.8815/0.8595. Bumps alone on r9: grid 0.8767/0.8599.
Why it worked / failed:
- Fully clear water (P) loses SSIM *structure*: the bed's shadows are diluted by the Fresnel reflection of wavy facets (60–100 levels even with a black bed and zero specular) and replaced by uncorrelated refraction texture. A 5 % turbidity term lit by the caster sun restores in-water shadows; a darker tint holds the levels; calmer bumps cut the uncorrelated texture.
- A bed deeper than ~0.1 m moves the shadows off the Z = 0-fitted streaks (K −0.2 m 0.8757 vs L −0.1 m 0.8789). Above the troughs (−0.06) it pokes through at grazing angles (0.8553).
- Hiding the terrain from refracted rays was only needed while the DEM floor sat above the bed; it left a dark rim at the waterline in the full frame.
Evidence: `scores_log.md` ITERATION 13 r1 probes / screens / r1, `renders/iter13/b1_*`, `s_*`, `diag_*`.

### 2026-11-19 · lake-champlain · iteration 13 levers 3–4 · REJECTED (bed-only shadows, softer sun, more turbidity, caustics, bigger waves)
Lever: Shadows seen through water (lever 3); caustic flicker masked by shadow, and motion amplitude (lever 4).
How: T1 the surface's CasterSun receiver entry → EXCLUDE; T2 CasterSun angle 2°; T3 transmission 0.92. Caustics are `build_bed_iter13.py` CAUSTIC: two 4D Voronoi distance-to-edge layers, W = `frame / 90.0 * speed`, a mean-preserving albedo factor faded by exp(−vdepth/1.5): C1 A 0.6, cells 0.29 m; C2 A 1.0, cells 0.12 m. D1 Ocean wave_scale ×1.5.
Measured (10 frames vs r1 0.8815/0.8595): T1 0.8697/0.8433; T2 0.8789/0.8570; T3 0.8806/0.8609 (1/10); C1 0.8790/0.8538; C2 0.8795/0.8583; D1 0.8774/0.8567.
Why it worked / failed: The in-water (turbidity) shadow carries most of the shadow structure; a bed-only shadow is too diluted. The footage's streaks are crisp in their mean, so a wider penumbra only blurs a correctly placed edge (as in iteration 12). **Masking caustics by shadow doesn't change iteration 11's finding:** motion that can't align frame by frame costs frame-matched SSIM at every amplitude (−0.001…−0.005). r1's calmer bumps lowered near-water motion (10-frame std 0.94 → 0.57; footage 3.49), so restoring motion is a realism-vs-score call for John.
Evidence: `scores_log.md` ITERATION 13 levers 3–4, `renders/iter13/s_T*`, `s_C*`, `s_D1`.

### 2026-11-19 · lake-champlain · iteration 13 r2 · KEPT (wind-ripple boundary: calm sheltered inshore, rippled beyond the fetch)
Lever: Lever 5 (the far-shore band; John: not a reflection). Test a depth drop-off and a wind-ripple boundary.
How: E1 removed the optical drop-off (1.5 m constant). `ripple_iter13.py`: a DEM shore-distance EDT image (`shore_dist_241m_1m.png`, 1 m grid, 16-bit, packed) looked up by world position. Each bump strength = calm (r1) + smoothstep(6 m, 14 m, d)·(rough (r9) − calm).
Measured: E1 vs r1 +0.0001 (no effect). r2 10 frames 0.8819/0.8608; grid **0.8828/0.8608** (+0.0005/+0.0013, 22/30); far band −0.0002.
Why it worked / failed: At the band's 82–88° incidence the CG water is reflection plus water colour, so neither the bed depth nor the ripple boundary can produce the footage's ~13-level darker band. The ripple boundary is physically sound for a sheltered cove and gives a small, consistent near-water gain. The band's cause is open: a question for John.
Evidence: `scores_log.md` ITERATION 13 lever 5, `renders/iter13/s_E1`, `s_F1`.

### 2026-11-19 · lake-champlain · iteration 13 r3 · KEPT (everything reflects: forest, traced trees, snag, log)
Lever: Lever 6: the side water reflects the shore forest. Extend the seam check to the side water.
How: `visible_glossy` True on every scene mesh except VideoPlane: `lc_iter12_forest` (840), `lc_iter10_trees`, LeaningSnag, NearLog. All had been off since iterations 10/12, when the water was a near-mirror. `cc_bench/work/guard_side_iter13.py` gives the left/right window edges restricted to water rows (≥ 520) vs the r25 baseline.
Measured: 10 frames G1 forest 0.8834/0.8618 → G2 + traced trees 0.8849/0.8636 → G3 + snag/log 0.8902/0.8692. Grid **0.8914/0.8688** (+0.0086/+0.0080 vs r2, 30/30); f1 0.8865. Side-water seam: left dLum −20.5 → −8.3, right 11.6 → 6.0.
Why it worked / failed: Once the water stopped being a near-mirror (r1), hiding reflections became a mismatch: the footage's dark snag reflection and the darker side water are reflections of real objects. Re-test every "visible_glossy off" decision after the water's reflectance changes (iteration 10 r16/r20 rejected these under the old water).
Evidence: `scores_log.md` ITERATION 13 lever 6 / r3, `renders/iter13/s_G*`, `r3_planeon/`, `v_full_r2_r3.png`.

### 2026-11-19 · lake-champlain · iteration 14 r1 · KEPT · **FOOTAGE-DERIVED** (LakebedFootageDetail: a static gain texture on the lakebed, fitted through the CG water)
Lever: John's ruling "Allow footage detail" (lakebed only). Close iteration 13's remaining gap, the footage's own static ~8 px water/bed pattern, with a texture derived from the footage. **This is footage-derived, not modelled.**
How: (a) Truth for all 270 frames; static target = the per-pixel temporal **median** of the 270 truth frames (no playing video on the bed; the motion stays CG). (b) One-off projection pass `cc_bench/work/bedmap_iter14.py`: the bed temporarily emits its world xy, the water is a pure Refraction BSDF (IOR 1.333) with the Ocean off, so each window pixel reports the bed point it sees *through* the surface (50.5k pixels). (c) The texture is world-anchored: polar/log about a fixed world point (Camera.001's ground xy as constants; s = ln r, t = atan2), 708 × 488 texels, looked up from the bed's Object coordinates. No Window/Camera coordinates in the tree. (d) **No double counting:** G multiplies the bed's final base colour, and is fitted by Newton steps against *renders*: dG = 0.8·w·(footage median − CG median over 10 spread frames)/slope, slope = CG(G≡2) − CG(G≡1) per pixel, splat into the texture (`lbfd_iter14.py`). The CG water, reflection, haze and tree shadows are on top of G in every fitting render. w feathers G to 1 over 24 px inside the window edge. (e) Nodes/image `LakebedFootageDetail_*`, packed; `LakebedFootageDetail_amount` = 0/1 honesty switch (`install_lbfd_iter14.py`).
Measured (10 frames, border; r3 0.8902/0.8692): k1 0.9306/0.9066, k2 0.9382/0.9114, k3 0.9401/0.9137. Grid-30 k3 **0.9421/0.9137** (30/30 better than r3; 20 frames not in the fit).
Why it worked / failed: The iteration 13 blur-scale oracle predicted it: the gate needs the footage's own static pattern at about the score's 8 px grain. Fitting through the renders (instead of pasting the median) puts only what the CG lacks into the bed, so reflections and shadows aren't baked twice. Three Newton steps converge; beyond that the residual is the CG median's own ripple noise. It generalizes to frames outside the fit and to the right eye (−0.01).
Evidence: `scores_log.md` ITERATION 14, `cc_bench/work/renders/iter14/s_G1`, `s_G2`, `s_k1..3`, `g_k3`.

### 2026-11-19 · lake-champlain · iteration 14 r2 · KEPT (near-water tint: turbidity 5 % → 1.5 %, then refit)
Lever: The plan's "near-water tint only if the evidence needs it". After k3, 14 % of bed pixels sat at the G floor (0.05) and were still ~7 levels brighter than the footage: the 5 % turbidity diffuse put a floor under the bed that the footage's dark patches go below.
How: `DynamicWaterMaterial_lc3d` Principled Transmission Weight 0.95 → 0.985 (`cc_bench/work/tint_iter14.py`), then two more Newton steps on G. W2 (1.0, no turbidity) tested the same way.
Measured (10 frames): W1 0.9366/0.9083 before refit → 0.9408/0.9129 → **0.9484/0.9269**; grid-30 **0.9494/0.9269** (30/30 better than k3). W2 0.9470/0.9249 → refit 0.9430/0.9160: REJECTED. **Texture off** (amount 0) with W1: grid 0.8893/0.8648, below r3 (0.8911/0.8685).
Why it worked / failed: A floor must come down before an albedo map can reach the footage's darks. On its own the tint is slightly negative (iteration 13's turbidity was right for a procedural bed); it only pays together with G. Some turbidity (1.5 %) still beats none.
Evidence: `scores_log.md` ITERATION 14 (tint table, honesty check), `renders/iter14/s_w1*`, `s_w2*`, `g_w1b`, `g_off`.

### 2026-11-20 · lake-champlain · iteration 15 r1 · KEPT (FOOTAGE-DERIVED: LakebedFootageDetail refit on the 27 s median)
Lever: John's ruling "27 s, footage length". Phase A checked whether iteration 14's lakebed gain (fitted on the first 3 s) holds over the whole shot; it didn't (27 per-second frames 0.8864 / 0.8354, frames 2400–2430 0.8357 / 0.8184). Same method, new target: the 27 s median. **Footage-derived, not modelled**; the same `LakebedFootageDetail_*` nodes and image, no other footage detail added.
How: Truth every 30th frame (81 frames, `renders/iter15/truth`) → per-pixel temporal median (`cc_bench/work/lbfd_iter15.py median`, `MED_STEP=30`). Two Newton steps (damp 0.8, iteration 14's slope map and texture domain) against the CG median of the 27 per-second border renders, starting from iteration 14's gain (`lbfd_iter15.py fit`, `run_fit_iter15.sh`). Saved packed with `save_iter15.py` (scene range set to 1–2430).
Measured (27 per-second frames): q1 0.8982 / 0.8481 → **q2 0.9004 / 0.8513** (24/27 better than iteration 14; 15/27 ≥ 0.9). Frames 2400–2430: **0.8555 / 0.8353** (31/31 better). First 3 s: grid-30 0.9301 / 0.9062 (iteration 14 0.9495 / 0.9270; 30/30 still ≥ 0.9), dense 2–9 min 0.9004 (f4), frame-1 still 0.9062.
Why it worked / failed: The refit trades 3 s margin for 27 s quality, then stops paying (q2 is only +0.002 on q1). The rest is **footage camera drift**: the window's static content moves up to 5.6 px (~1°) over 27 s (≤ 1 px in the first 3 s), and the per-second score follows it (r = −0.74, ≈ −0.013 per px). A static-footage oracle (the 27 s median pasted as the scene) still scores ≥ 0.955, so a fixed scene can't reach the moving footage once the drift is applied. Fixing it needs footage stabilisation or a camera match-move: both touch Camera.001 or VideoMaterial, which are out of scope.
Evidence: `scores_log.md` ITERATION 15; `cc_bench/work/renders/iter15/table_per_second_iter15.md`, `seq_A_spread.json`, `seq_q1.json`, `seq_q2*.json`, `drift.json`.

### 2026-11-21 · lake-champlain · iteration 16 r1 · KEPT (RULE: no rectangles; John's order, not a score lever)
Lever: Remove every rectangular mesh except the VideoPlane: FarWater quad, LakeBed_lc3d quad, the WallMass/conifer cards, the Ocean Generate grid, the square bed grid, and the never-seen WoodenDock. The terrain grid (edge never seen) is proposed to John.
How:
- Shoreline-bounded water and bed from the rendered terrain (`cc_bench/work/lakemesh_iter16.py`, `install_lake_iter16.py`), with Ocean → DISPLACE.
- The conifer card → 27.5k 3D clumps placed along camera rays inside a crown (`conifer3d_iter16.py`, `install_conifer_iter16.py`, albedo ×2.5).
Measured: grid-30 0.9301/0.9062 → 0.9280/0.9031; per-second 0.9004/0.8513 → 0.9005/0.8573; f1 0.9062 → 0.9031.
Why it worked / failed: The rule beats the score; the cost is −0.002. Coarse 3D clumps (7–18 cm) read as black blobs (f1 0.8804); only fine clumps (1.5–4 cm), with the card's expected coverage and a brighter albedo, reproduced the card's dithered "needles + sky" mix. Ocean Displace keeps the wave field (r 0.89) with 30% lower height variance.
Evidence: `scores_log.md` ITERATION 16; `renders/iter16/inventory.json`, `visibility.npz`, `seq_g1_*`, `seq_g2_*`.

### 2026-11-21 · lake-champlain · iteration 16 r2 · KEPT (footage stabilised in VideoMaterial UV + bed refit)
Lever: John's "fix the drift": steady the footage, not the camera.
How:
- Per-frame affine drift from 56 static tiles over all 2430 frames (`drift_video_iter16.py`), smoothed (`drift_smooth_iter16.py`).
- Six keyframed `Stab_*` values apply the inverse to the image UV (`install_stab_iter16.py`), with an outside-only 4 px feather to the CG where the sample leaves the eye image.
- Truth re-rendered; LakebedFootageDetail refitted twice on the stabilised 27 s median (`lbfd_iter16.py`, `run_fit_iter16.sh`).
Measured:
- Drift 5.61 → 0.21 px.
- Per-second 0.9005/0.8573 → 0.9105/0.8745 (stabilised) → **0.9236/0.8903** (refit).
- 2400–2430: 0.8555/0.8353 → **0.9131/0.9089**.
- 3 s, all 270: **0.9339/0.9124**, 270/270 ≥ 0.9.
- Seam PASS at f1 and f2341.
Why it worked / failed: Iteration 15 showed the score tracked the camera drift (r −0.74). Registering every frame to frame 0, which the CG was built against, removes it. The bed texture then needs a refit on the stabilised median (before the refit the 3 s grid dropped 0.008). A hard clamp at the image edge is worse than useless: the score's ~88 px SSIM window spreads a 10 px smear over the whole top band (−0.12).
Evidence: `scores_log.md` ITERATION 16; `renders/iter16/drift_video.npz`, `drift_before_after.png`, `seq_s1.json`, `seq_s2.json`, `seq_final270.json`, `seq_final_end.json`.

### 2026-11-22 · lake-champlain · iteration 17 r1 · NOT SAVED (rule-driven; gate fails; John decides)
Lever: John's "Yes, after render": both kinds of conifer as real trees. The iteration 16 in-frame specks (random per-speck depth) read as red/cyan static in his anaglyph viewer, and the iteration 12 forest cones as toy Christmas trees.
How:
- `cc_bench/work/conifer_iter17.py`: trunk, whorls, branchlets, and needle tufts of 5 spiky sprays, each attached to its branch.
- `inframe_iter17.py`: the white pine at the footage tree; only its branch tips enter the window.
- `assign_forest_iter17.py`: 28 variants on the 165 forest positions, window-safe.
- `install_conifer_iter17.py` and `material_iter17.py`.
Measured:
- Grid-30 0.9334/0.9173 → 0.8953/0.8785; per-second 0.9236/0.8903 → 0.8863/0.8513; f1 0.9174 → 0.8785. Uniform −0.034 to −0.041 per frame.
- Stereo outliers on the in-frame conifer 5.0 % → 1.5 % (delivery).
- Render time +24 to 53 %.
Why it worked / failed:
- The stereo goal is met; the mono score isn't, and the missing piece isn't the conifer.
- The footage conifer is seen through a dense pale twig mesh, so its window strip is an even mid-tone. The CG has no such mesh.
- Iteration 16's pale dithered specks were, in effect, a stand-in for the twigs. That's why the coarse score liked them, and why "coarse clumps read as black blobs" in iteration 16 r1.
- No in-frame tree scores 0.8768; raising the needle albedo to K 4 gains only +0.001.
- Next honest lever: real fine twig geometry on the bare deciduous trees in front (never cards), with John's go-ahead.
Evidence: `scores_log.md` ITERATION 17; `final_report_iter17.md`; `renders/iter17/stereo_*.png|json`, `seq_final_g.json`, `seq_final_s.json`, `ssimdiff.png`, `look_v3k20.png`, `video_strip.png`.

### 2026-11-22 · lake-champlain · iteration 18 r1 · NOT SAVED (gate still fails; John decides)
Lever: John's "Build the twigs": real recursive twig crowns on the traced bare trees in front of the conifer, which iteration 17 identified as the missing object.
How:
- `cc_bench/work/twigs_iter18.py` builds the geometry, all closed tubes, every element attached to its parent:
  - leaders continuing the iteration 10 trunks;
  - limbs, branches, twigs and 1.2 mm-radius shoots;
  - 8 alder clumps rooted in front of the trunk row.
- `install_twigs_iter18.py` installs it in `lc_iter10_trees`, so it gets the trunks' light linking. 0.97 M tris.
- Fitted: density, extent and tone only.
Measured:
- Grid-30 0.8953/0.8785 → 0.9062/0.8899 (24/30 ≥ 0.9); per-second 0.8863/0.8513 → 0.8968/0.8593; f1 0.8785 → 0.8901. That's +0.011 on every frame, so the gate still fails.
- Seed spread for one parameter set ±0.007.
- Stereo fuses; no shimmer between frames.
- Delivery f1 96.7 s; GPU 4.8 GB.
Why it worked / failed:
- The twigs fix the strip's luminance and contrast. The structure term (0.45 vs the specks' 0.64) is the footage's exact layout, which the iteration 16 specks inherited from the traced card. No untraced geometry recovers it.
- Dense twig masses render darker than what's behind them where they fall in the conifer's TreeSun shadow (behind the trunk row). In front of the row they're lit but shade the pale trunk bases.
- Wide crowns over open sky always cost (the footage there is near-flat sky).
- Side finding: iteration 17's conifer fails the right seam guard (+42 dLum vs 6), which iteration 17 never ran.
Evidence: `scores_log.md` ITERATION 18; `final_report_iter18.md`; `renders/iter18/seq_g10_*.json`, `stereo_*`, `denoise_check.png`, `planeon*/`.

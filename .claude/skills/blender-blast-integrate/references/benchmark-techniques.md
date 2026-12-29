# EdgeBench techniques, iterations 7–18

Distilled 2026-12-29 from `cc_bench/work/final_report_iter9.md` through `final_report_iter18.md`, `final_report_iter16_delivery.md`, `scores_log.md`, and the integration ledger. Numbers below are Lake Champlain measurements, not universal constants.

For the operational procedure read [integration-loop.md](integration-loop.md). For exact edits and every rejected lever read [integration-ledger.md](integration-ledger.md).

## 1. Fix the truth before optimising the scene

Iterations 7–8 tuned sky/saturation and seam proxies without a valid footage comparison. The old "truth" frame did not contain the video at all; two smooth gradients produced a reassuring SSIM.

Iteration 9 established the valid method:

1. Render the real VideoPlane alone at 100% footage through the same camera, with transparent film.
2. Hide everything else, restore all settings in `finally:`, and never save in truth mode.
3. Inspect the truth image for the footage's named features before using it.
4. Mask to plane alpha **and** the fisheye circle; alpha alone includes opaque outside-circle pixels.
5. Fill outside the footprint with scene pixels before computing the local SSIM map, then average inside the footprint only.

**Lesson:** a metric built on an invalid reference can improve while the scene gets worse.

## 2. Calibrate SSIM against the footage itself

Full-resolution footage-versus-footage SSIM was only about 0.665 at another moment. Smooth CG could outscore real detail, so strict SSIM rewarded blur.

The working primary score became:

```text
coarse luminance SSIM after 8× box downsampling inside the window bbox
÷ measured footage-versus-footage coarse ceiling
```

Log strict SSIM and PSNR alongside. Recalibrate the ceiling for the gated time span: the 3 s ceiling differed from the 27 s ceiling.

Useful diagnostics:

- 12×8 luminance grid, truth beside scene;
- region oracle: paste truth into one region and re-score;
- blur-scale oracle: determine whether the gap is broad tone or footage-scale structure;
- temporal/static oracle: separate static appearance from uncorrelated motion;
- SSIM luminance/contrast/structure terms per region;
- row-band error and per-frame minimum, not just mean.

## 3. Localise geometry with real camera rays

Iteration 9's largest win was deleting wrongly placed dark trees (+0.135), not adding more geometry. Iteration 10 then gained +0.112 by tracing actual footage objects.

The reliable placement chain:

1. Measure the object's reference pixel/landmarks.
2. Obtain the exact render-camera ray. EdgeBench used a temporary emissive sphere coloured by Object coordinates, rendered to EXR, producing a per-pixel world-ray map.
3. Intersect with terrain, waterline or a justified surface.
4. Derive scale from apparent size and distance.
5. Project the result back to the source pixel before rendering.
6. Pre-test that the new object does not occlude the landmark it is meant to support.

The EXR probe corrected snag/log placements by about 28 px; linear interpolation across the VideoPlane quad was not accurate enough.

## 4. Run a measured keep-or-revert loop

For each round:

1. Write one hypothesis and change one lever group.
2. Prove the edit reaches the rendered scene (`mean |render diff| > 0`).
3. Screen on spread frames; promising water changes on frame 1 sometimes reversed on the grid.
4. Confirm on the 30-frame grid, then all 270 frames before claiming the 3 s gate.
5. Check frame-1 score, seam edges, side water, void/black/blown guards and physics.
6. Keep or revert; log exact values and numbers either way.
7. Save only the accepted state, reopen and verify.

Beware random-state noise:

- procedural seed spread reached about ±0.01 in early rounds and ±0.007 for iteration 18 twigs;
- a 10-frame speed screen showed a gain that vanished on the full grid;
- compare multiple seeds before crediting a parameter.

## 5. Timing and motion are different problems

Iteration 11 found that the footage and CG were not on the same clock. The corrected Lake Champlain mapping was:

- source: 90 fps, 2430 frames, 27 s;
- scene: 90 fps, frames 1–2430;
- scene frame N = video frame N−1;
- Ocean time: `frame / 90.0 * speed`;
- Noise W: `(frame / 90.0) * k * speed`.

The divisor converts frames to seconds and must match scene fps. Use a deliberate speed factor; do not inherit a legacy divisor.

Sequence oracles showed the static near-water look, not wave randomness, was the first blocker. Real but uncorrelated waves could pass once the static look was close; adding unmatched motion generally lowered frame-matched SSIM. Measure temporal standard deviation and lag decorrelation, not only adjacent-frame PSNR.

## 6. Build the surroundings that cast the light

Iteration 12 fitted the sun from footage shadow streaks back-projected onto the water/bed plane. The important technique was not simply adding trees:

- measure each existing lamp's contribution first;
- a shadow must remove light the receiver already gets;
- move the receiver's existing direct-sun contribution to a footage-directed, shadowable sun using light linking;
- include every physical in-frame solid blocker, not only convenient off-frame casters;
- build the continuous surrounding forest because the in-frame world extends behind/beside the camera;
- exclude trees visible through the footage window using its actual triangles;
- remove trees whose shadows land where the footage shows sunlit water;
- use thin bare crowns; thick procedural crowns made shadows roughly 5× too dark.

A fitted sun around azimuth 116°/elevation 40° was consistent with the camera bearing, site and an early-spring morning. Validate fitted light against scene geography rather than treating the fit as arbitrary.

## 7. Trace refracted rays before tuning underwater appearance

Iteration 13's milky water was caused by a stand-in plane 6 cm beneath the waves. Refracted rays hit its sky mirror, and the surface blocked sunlight from the bed.

The diagnostic rule:

- list **every** hit along camera → water → refracted ray, including objects named "water";
- check visibility to transmission, diffuse, glossy and shadow rays independently;
- do not cut a hole in a patch unless coverage is proved;
- DEMs may be hydro-flattened and contain no real bathymetry;
- keep physical bed geometry above the DEM floor and store optical depth separately as an attribute.

The resulting water used a real bed, depth-based absorption, a small turbidity term, calmer sheltered-inshore normals and ripples beyond a shore-distance/fetch boundary.

## 8. Revisit visibility decisions after the optics change

Trees and props had been hidden from glossy rays while the water was a near mirror. Once the water became clearer, enabling real forest/snag/log reflections improved every grid frame and reduced side-water seam error.

**Lesson:** a rejected visibility or material lever belongs to a particular regime. Retest it when the underlying optics change, and say what changed.

## 9. Fit footage-derived detail through the renderer

With John's explicit allowance, iteration 14 added a static lakebed gain texture. It was not the playing video pasted onto geometry.

Method:

1. Build a temporal-median footage target over the intended shot.
2. Use a temporary projection pass to find which bed point each window pixel sees through refraction.
3. Bake into a world-anchored UV/Object-space texture; no Window/Camera coordinates.
4. Fit a multiplicative gain against CG renders with damped Newton steps:
   `dG ∝ (footage median − CG median) / (CG(G=2) − CG(G=1))`.
5. Keep CG reflection, haze, water and shadows present in every fit render so they are not baked twice.
6. Feather to neutral at the window edge.
7. Label it footage-derived and provide an amount=0/1 honesty switch.

If many texels clamp at the lower gain bound, another term (for example turbidity) sets a brightness floor. Lower that floor and refit instead of forcing the texture.

Fit the static texture to the full delivery span, not only the first 3 s. Check both eyes; world-anchored detail should parallax correctly.

**Packed-image trap:** changing pixels then calling `pack()` on an already packed image can preserve the old bytes on save. Remove/recreate the packed image and compare reopened pixels with the source array.

## 10. Stabilise footage in UV space, not by wobbling the world

Iteration 15 measured footage-camera drift; iteration 16 corrected it through the VideoMaterial:

1. Track many static-content tiles over every frame.
2. Fit translation, roll and scale per frame; interpolate bad fits and lightly smooth.
3. Apply the inverse with keyframed UV mapping values.
4. Keep the CG camera and VideoPlane transform unchanged.
5. Re-render truth after stabilisation and refit static footage-derived detail.

Lake Champlain drift fell from 5.61 px to 0.21 px. Handle the exposed source border carefully: clamping smeared dark edge rows over a broad SSIM neighbourhood. Fade to CG only beyond the image edge, over a few pixels, rather than softening the whole window.

## 11. No rectangles; stereo coherence is a separate goal

Iteration 16 removed hidden and visible rectangular stand-ins, cards and square water/bed grids. Use a complete inventory with planarity, footprint shape, generator modifiers and visibility ray surveys. The rule applies even when removal costs score.

Iterations 16–18 exposed a subtler failure: replacing a card with thousands of tiny 3D specks is not necessarily a coherent tree. If every speck gets independent random depth, the left eye may retain the silhouette while red-cyan viewing becomes unfusable static.

Use structural geometry:

```text
trunk → whorled/limb branches → branchlets → attached needle sprays
trunk → leader/limbs → branches → twigs → current-year shoots
```

Each child's transform and depth derive from its parent. Needle sprays are 3D, never needle cards. Use varied tree prototypes, sky gaps and crowns whose outline emerges from branches.

Review with red-cyan anaglyph crops plus disparity maps. A block matcher can misfire on thin twigs and overlapping layers, so inspect the anaglyph rather than treating outlier percentage as the sole verdict.

When a noisy replacement scores suspiciously well, ask what real object it is imitating. The pale random-depth conifer specks were partly standing in for a dense bare-twig mesh in front of the conifer. Real twigs recovered luminance/contrast; the remaining structure gap required actual traced layout, not more random density.

## 12. Trace real geometry when authorised

Iteration 10 traced trunks and outlines by hand. Iteration 19 was authorised to trace real attached 3D branches from footage centre lines. Its footage analysis selected 206 conservative, registered and parent-linked paths from 368 detected segments; 3D conversion, rendering and scoring have not yet been performed. The validated measurement procedure is in [stereo-geometry.md](stereo-geometry.md#measured-centre-line-extraction-validated-by-iteration-19-footage-analysis).

Rules for this technique:

- trace centre lines and attachment topology, not a textured silhouette;
- convert to tapered closed tubes/3D curves;
- attach every traced child to a structural parent;
- preserve coherent crown depth; never flatten the tree onto a card or scatter independent depths;
- use unambiguous measured depths where available and smooth, bounded depth elsewhere;
- retain procedural geometry only for unobserved attached detail;
- verify both eyes and the seam on every candidate.

Do not claim tracing results before the renders and scores exist.

## 13. Delivery is a measured pipeline

Iteration 16's first 3 s delivery run established:

- assert scene md5 and settings at every chunk;
- render a few missing frames per MCP call and append per-frame progress;
- skip valid existing frames so the run resumes from disk;
- monitor frame time, GPU temperature/memory and free disk;
- stop on missing frames, abnormal slowdown or low disk;
- restore output path, frame and persistent-data setting afterwards;
- expect sustained rendering to be slower than a short persistent-data benchmark (about 15% in that run).

Before encoding, inspect a spread at native aspect, check black fisheye corners, no blackouts/blown pixels, nonzero stereo difference and no identical neighbours. Then measure adjacent and longer-lag PSNR. Finally encode and `ffprobe -count_frames` the actual output.

See [delivery-verification.md](delivery-verification.md) for the checklist and colour-tag pitfall.

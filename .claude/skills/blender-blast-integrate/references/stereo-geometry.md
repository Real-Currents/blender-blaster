# Stereo-coherent geometry and footage tracing

Use this when replacing cards, building vegetation, placing reference objects, or judging whether geometry will work in a headset.

## The mono-score blind spot

A flat card or random-depth particle crown can match a left-eye still and score well while failing completely in stereo. The integration score is necessary but not sufficient. Geometry needs its own acceptance test.

## Lake Champlain's permanent no-rectangles rule

No rectangular meshes/surfaces except the VideoPlane, including hidden objects and diagnostic helpers. No cards, billboards, quads, flat stand-ins, rectangular water/bed sheets, Ocean Generate grids, or camera-facing curve ribbons.

- Water and bed outlines follow shoreline/terrain/bathymetry.
- Ocean uses Displace mode on the bounded mesh.
- Replacement foliage is real, attached 3D structure.
- Never reintroduce a forbidden surface to recover score.

## Inventory before deleting or replacing

For every mesh in every scene, including hidden, render-disabled, local, linked and collection-instanced objects, record:

- name, collection/library, visibility flags and purpose;
- vertex/face counts and modifier-generated geometry;
- best-fit planarity relative to extent;
- convex-hull outline versus rectangular fill;
- face-normal distribution, to distinguish cards from volumes;
- camera visibility, using ray surveys where a claim matters.

Do not trust `bpy.data.objects` alone: it can find a local orphan rather than the rendered linked instance. Walk the actual scene/instance path.

Classify: flat rectangle; non-flat surface with rectangular footprint; neither. Replace the first two as required and evidence any unseen-edge proposal rather than silently exempting it.

## Random depth is not structure

The failed pattern was: trace an alpha silhouette, put thousands of small 3D clumps on its camera rays, then assign each clump an independent random depth. This preserves the left-eye silhouette but makes neighbouring points disagree by metres. The eyes cannot fuse it; red-cyan viewing looks like static.

The correct pattern is a structural hierarchy:

- trunk with taper, lean and dead lower stubs;
- whorls or limbs as tapered tube geometry;
- branchlets attached along those branches;
- needle sprays attached to branchlets;
- bare deciduous leaders, branches, twigs and current-year shoots attached likewise.

Neighbouring detail then shares parent depth and moves coherently in parallax. The crown outline emerges from the structure; it is not cut out from the card.

Use enough variants that repetition is not visible. Instance shared mesh variants for memory, but vary height, branch count/length, lean, crown base and dead branches. Keep the species/season consistent with the footage.

## Stereo review protocol

1. Render both eyes at the intended delivery size.
2. Make red-cyan anaglyph crops before and after, using the same eye alignment and crop.
3. Inspect trunks, branch edges, crown interiors, overlapping layers and thin twigs.
4. Compute a block-matched disparity map as supporting evidence.
5. Render adjacent frames and check for temporal shimmer as well as inter-eye disagreement.

Interpret disparity outlier metrics carefully: a small block matcher misfires on sub-pixel twigs and thin trunks, and overlapping branches can represent real parallax. The anaglyph is the primary check; the metric supports it.

A useful target is clean, locally consistent edge pairs and coherent depth regions, not a minimum possible disparity. Real depth is the point.

## Sub-pixel branches and denoising

At typical Lake Champlain tree distances, twigs are smaller than one bench-resolution pixel. Check:

- anaglyph fusion;
- frame-to-frame shimmer;
- raw versus denoised detail;
- delivery resolution, not only a downscaled preview;
- render time and GPU memory.

A denoiser can turn a dense twig mass into smooth haze. More samples may cost little with adaptive sampling yet buy little detail; measure rather than assuming. Never replace real twigs with cards, specks or ribbons to avoid the cost.

## Reference-object placement

Every reference-derived placement must be traceable to measured pixels:

1. Identify base/top/landmark pixels in the actual comparison frame.
2. Unproject through the calibrated render camera. Use an EXR ray probe when available.
3. Intersect with terrain/waterline or a documented geometric model.
4. Derive scale from apparent size and distance.
5. Round-trip project to the source pixel.
6. Pre-test occlusion of the landmark.

First establish what the VideoPlane is: camera-coincident truth surface, frame-filling projection, or world-space portal window. The unprojection math differs completely.

## Tracing branches as real 3D geometry

When the owner authorises tracing, the trace supplies centre lines and topology, not a texture.

For each traced branch record:

- ordered image-space centre-line points;
- parent branch/trunk and attachment point;
- visible width and estimated physical radius;
- measured or bounded depth model;
- confidence and any occluded/ambiguous section.

### Measured centre-line extraction (validated by iteration 19 footage analysis)

Do not trace fine branches from the downsampled scoring image when a higher-resolution source exists. In Lake Champlain, the original left eye is 1032×2208 while the footage window is only about 371×371 at bench resolution; native-source tracing retained much more of the twig mesh.

Use separate stages, with inspectable evidence at each boundary:

1. **Extract the native source eye/frame.** Never modify the source video.
2. **Measure the source-to-render mapping.** Start from the VideoPlane's actual UV/projection model or measured footprint. Validate it quantitatively against the rendered truth, not only by eye. Iteration 19's four-parameter registration improved mean local-contrast agreement from 0.0546 to 0.0583 and shifted traces by 0.834 window px on average.
3. **Detect branch evidence.** A useful starting method is multiscale bright/dark ridge detection plus local-luminance-contrast agreement. Thresholds and sigma ranges are source-specific; compare overlays at several thresholds.
4. **Combine polarities before skeletonising.** Separate bright and dark skeletons can trace both edges of one branch. Combine them into branch regions, close only small gaps, fill enclosed regions, then skeletonise once. Inspect for merged bundles and double lines.
5. **Reject non-branches explicitly.** Exclude the image/crop boundary, water/reflection regions, and paths that duplicate existing trunks. Measure duplicate distance and direction alignment rather than relying on appearance.
6. **Extract graph paths and measurements.** Record ordered centre-line points, length, approximate width, local contrast, connected components and candidate tree/root. Mask-derived widths are unreliable where branches overlap.
7. **Infer topology conservatively.** Attach a child to a real thicker parent path or a known trunk/leader. Measure gap length, image evidence across the gap and direction continuity. Require increasing parent thickness or another acyclic rule. Reject long, unsupported or reversed links; do not turn every isolated ridge into a trunk-attached branch.
8. **Set aside ambiguous structures.** Merged/trunk-width bundles need a separate limb trace or an exclusion rationale. Do not convert them into oversized tubes merely to increase coverage.
9. **Write a machine-readable candidate specification** containing registered points, parent link, root tree, measured root distance, width, confidence and rejection reasons. No Blender geometry yet.

Iteration 19's conservative example retained 206 paths rooted in nine measured trees, rather than converting all 368 detected segments. That is a filtering example, not a universal quota.

Evidence and scripts: `cc_bench/work/footage_analysis_iter19.md`, `trace_detect_fullres_iter19.py`, `trace_centerlines_iter19.py`, `trace_graph_iter19.py`, `register_trace_iter19.py`, `link_trace_iter19.py`, and `select_trace_iter19.py`.

### Convert to 3D only after the trace passes inspection

Build tapered closed tubes with enough radial sides for the distance. Map every image point through its camera ray, but choose depth through a coherent branch/crown model. Start at the parent's actual 3D attachment point and vary depth smoothly along the child. Do not place each traced pixel at an independent random depth.

Keep unobserved attached detail procedural. Do not trace footage colours into a material or project footage pixels onto the result.

Depth reconstruction is a new problem, not a by-product of a plausible overlay. Root distances may be measured while internal branch depth remains unknown. Resolve it with parent-derived geometry, then round-trip project the result to the reference pixels.

Review frame 1, spread frames, both eyes and all seam edges. If the remaining score gain requires forbidden flatness or random-depth noise, stop and report rather than taking the shortcut.

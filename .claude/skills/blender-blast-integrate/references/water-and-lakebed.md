# Water, lakebed, waves and underwater light

This merges the former directional-water, Ocean-visibility and temporal-coherence notes with EdgeBench iterations 11–16.

## Inspect the live system first

Record:

- active scene and the actual rendered water/bed objects, including collection instances;
- Ocean geometry mode, spatial size, resolution, spectrum, wave scale/minimum, choppiness, alignment, direction, wind and time driver;
- every Noise/W driver on the water material and its node-tree owner;
- Principled transmission, roughness, IOR, tint, bump distances/strengths and mute states;
- all meshes a camera/refraction/shadow ray can hit, including hidden stand-ins;
- scene fps and frame ↔ video mapping;
- camera height and water datum.

Do not trust old baseline tables or property names. Read the running API and drivers.

## Timing contract

Use seconds explicitly:

```text
Ocean time = frame / scene_fps * speed
Noise W    = base + (frame / scene_fps) * rate * speed
```

The divisor must match the live scene fps. A legacy `/30` or `/24` in a 90 fps scene runs at the wrong speed. Keyframe sampled external data across the range when its curve shape matters; endpoint-only keys flatten it.

Re-check driver expressions after restarting/reopening Blender. Report the current evaluated value and expression separately.

## Geometry and camera safety

- Water surface is Blender Z=0 for Lake Champlain; terrain datum conversion comes from the DEM sidecar.
- In the no-rectangles scene, build a shoreline-bounded water mesh and use Ocean **Displace**, not Generate on a square grid.
- Ocean Displace can preserve the wave pattern while changing height variance relative to Generate. Measure and report the difference rather than silently retuning.
- Keep object scale applied when the modifier depends on object-space dimensions.
- Measure the evaluated mesh over **all frames**, tracking global crest and trough. A three-frame sample can severely under-report the maximum.
- Require camera Z − highest crest ≥ the chosen clearance. Crests are local; a uniform plane-lift check is invalid.
- Ensure the deepest trough stays above the physical bed surface, or the bed pokes through.

A crest above the camera puts the camera inside the water and can black out frames. Check this before any sequence.

## Fresnel and transmission

At eye level/grazing angles, Fresnel reflectivity approaches one regardless of transmission weight. The surface mirrors the sky; that is physics, not a failed transparency setting.

- Roughness changes reflection sharpness, not the Fresnel reflect/transmit split.
- Low roughness plus a bright sky can produce a white mirror.
- Seeing the bed requires suitable viewing angle, high transmission, appropriate absorption/tint, and actual bed geometry below.
- Judge from the intended perspective/both eyes, not only a flat diagnostic preview.

Strong bump distances can tilt facets into high-Fresnel reflection and scramble the refracted bed. Geometry waves and shader-normal ripples are separate levers.

## Find the refracted-ray target before tuning the bed

The iteration 13 failure was a stand-in plane 6 cm under the waves. Every refracted ray hit its sky mirror, and the water blocked the sun from the bed.

Ray-cast through representative window pixels and list every hit, including objects named "water". Check `visible_transmission`, `visible_shadow`, `visible_diffuse`, `visible_glossy` and `hide_render` on children of collection instances.

Do not assume the DEM provides bathymetry; it may be hydro-flattened. Build a defensible bed profile and store optical depth as an attribute when the visible mesh must remain above a flattened DEM floor. Use depth to drive absorption, not necessarily to displace the visible mesh into another floor.

## Sheltered-cove ripple boundary

A world-anchored shore-distance map can blend calm inshore normals into rippled water beyond the fetch:

```text
shore distance d
  → smoothstep(near, far, d)
  → mix(calm bump strengths, exposed-water bump strengths)
```

Use DEM/terrain-derived distance and Object/UV/Generated coordinates only. Pack the lookup if the bench must be self-contained. This is a physically motivated regional lever; verify whether it actually addresses the target band rather than assuming it does.

## Shadows and caustics

Before adding casters:

1. Measure how much light each existing lamp contributes to the target region.
2. A new shadow must remove existing light; adding another sun to an already bright region goes the wrong way.
3. Move the relevant direct-light contribution to the footage-directed shadowable sun through light linking.
4. Include all physical blockers, not just convenient off-frame trees.
5. Build the real surrounding forest, then remove only trees contradicted by visible footage/window/shadow evidence.

Shadows in the water column and shadows on the bed are not interchangeable. Fresnel reflection and refraction can dilute a bed-only shadow. A wider sun penumbra does not reproduce motion/refraction smear.

Caustics whose random pattern cannot align frame by frame may reduce frame-matched SSIM even when physically plausible. Report motion fidelity and score separately; do not silently choose one for John.

## Reflections belong to the optical regime

If trees/props were hidden from glossy rays when water was a near mirror, retest after transmission/roughness/tint changes. Real shoreline reflections can improve both the footage score and side-water seam.

Include side-water edges in the seam guard, not just sky and shoreline.

## Static fitted lakebed detail

Only when the owner authorises footage-derived detail:

- use a temporal median over the full intended shot;
- map through a temporary refraction/projection pass;
- bake to world-anchored UV/Object texture coordinates;
- fit a gain through the CG renders with water/reflection/haze/shadows active;
- feather to neutral at the window edge;
- label it footage-derived and provide an off switch;
- refit after footage stabilisation or a change to the optical floor;
- verify packed image bytes after reopening.

Never play the source video on the lakebed. Motion must remain CG.

## Sampling and temporal coherence

Fixed Cycles seed and `use_animated_seed=False` avoid frame-independent ray sequences. However, disabling denoising/adaptive sampling is not automatically the right production choice: it may trade shimmer for noise and change the benchmark regime.

Test the actual delivery settings on adjacent and longer-lag frames. Measure:

- adjacent-frame change and identical neighbours;
- lag growth (1, 10, 90, etc.);
- raw versus denoised fine detail;
- stereo shimmer;
- render time and memory.

Use PSNR as the arbiter that motion exists, not as proof that the motion is correct. A static pair yields `inf`; finite values only say the frames differ. Correlate with the footage's temporal statistics before tuning speed or amplitude.

## Verification before a long render

- one current-frame still, plus spread frames for any water lever;
- crest/trough/bed clearance over the whole requested range;
- seam and side-water guards;
- no black/blown frames;
- both eyes and native SBS dimensions;
- measured per-frame time and disk budget;
- restore all diagnostic visibility/material/render overrides.

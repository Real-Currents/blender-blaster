---
name: blender-blast-water
description: Create an Ocean Modifier water plane with 3-layer Noise4D bump, shore-distance foam, and view-independent UV coordinates. Matches the look of real lake/ocean footage.
argument-hint: [world-name] [--size M] [--module-blend PATH] [--spectrum texel|phillips] [--chop FLOAT] [--wave-scale FLOAT]
allowed-tools: Read Write Glob Bash(ls *)
context: fork
agent: blender-blast-water
---

Add a water plane to a Blender module `.blend` for world `$0`.

## Instructions

1. Default size: 200m. Scale via instance Empty in the composition file (×10 = 2km effective).
2. Spectrum: `'TEXEL_MARMOT_ALBER'` (TMA) for lake/calm ocean; `'PHILLIPS'` for open ocean.
3. **Wave amplitude vs camera height:** the Ocean modifier displaces individual vertices — crests rise above Z=0. If a crest exceeds camera Z, frames black out (camera submerged). For eye-level cameras (Z≈1.7m) use the calm-lake preset: `wave_scale=0.10, choppiness=0.15, wind_velocity=2.5` (±9cm displacement, validated). See `.claude/rules/blender.md §16`.
4. Via Blender MCP using wrapper pattern (`.claude/rules/blender.md §1`):

```python
code = """
import bpy

scene = bpy.context.scene

# Ocean modifier plane
bpy.ops.mesh.primitive_plane_add(size=<size>, location=(0,0,0))
water = bpy.context.active_object
water.name = "WaterPlane"

ocean_mod = water.modifiers.new("Ocean", 'OCEAN')
ocean_mod.geometry_mode = 'DISPLACE'
ocean_mod.spectrum = 'TEXEL_MARMOT_ALBER'
ocean_mod.wave_scale = <wave_scale>        # calm lake: 0.10  |  open water: up to 1.0 IF camera is high
ocean_mod.choppiness = <chop>              # calm lake: 0.15
ocean_mod.wind_velocity = <wind>           # calm lake: 2.5

# Time driver: divisor MUST equal scene fps; multiplier is the speed factor.
# (Legacy "frame / 24.0" in a 30fps scene runs the sim at 1.25x the intended speed.)
fps = scene.render.fps
driver = ocean_mod.driver_add("time").driver
driver.type = 'SCRIPTED'
driver.expression = f"frame / {fps}.0 * 0.4"
driver.use_self = True

# Water material (Principled + 3-layer Noise4D bump, view-independent)
mat = bpy.data.materials.new("WaterMaterial")
mat.use_nodes = True
nt = mat.node_tree; nt.nodes.clear()

# Layer A: slow large waves
tc_a  = nt.nodes.new('ShaderNodeTexCoord')
mp_a  = nt.nodes.new('ShaderNodeMapping')
mp_a.inputs['Scale'].default_value = (4,4,1)
ns_a  = nt.nodes.new('ShaderNodeTexNoise')
ns_a.inputs['Scale'].default_value = 8
ns_a.inputs['Detail'].default_value = 6
ns_a.inputs['Roughness'].default_value = 0.6
bmp_a = nt.nodes.new('ShaderNodeBump')
bmp_a.inputs['Strength'].default_value = 0.4

# Layer B: fast small ripples (45° rotated)
tc_b  = nt.nodes.new('ShaderNodeTexCoord')
mp_b  = nt.nodes.new('ShaderNodeMapping')
mp_b.inputs['Scale'].default_value = (12,12,1)
import math; mp_b.inputs['Rotation'].default_value = (0,0,math.radians(45))
ns_b  = nt.nodes.new('ShaderNodeTexNoise')
ns_b.inputs['Scale'].default_value = 15
ns_b.inputs['Detail'].default_value = 4
ns_b.inputs['Roughness'].default_value = 0.5
bmp_b = nt.nodes.new('ShaderNodeBump')
bmp_b.inputs['Strength'].default_value = 0.25

# Foam
attr  = nt.nodes.new('ShaderNodeAttribute'); attr.attribute_name = 'foam'
mr    = nt.nodes.new('ShaderNodeMapRange')
foam_diff = nt.nodes.new('ShaderNodeBsdfDiffuse')
foam_diff.inputs['Color'].default_value = (1,1,1,1)

# Principled BSDF (transparent lake water — see Transparency Physics below)
bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
bsdf.inputs['Base Color'].default_value = (0.04, 0.11, 0.15, 1)
bsdf.inputs['Transmission Weight'].default_value = 0.9
bsdf.inputs['Roughness'].default_value = 0.18   # NOT <=0.05: sharp mirror of a bright sky reads blown-out white
bsdf.inputs['IOR'].default_value = 1.333

mix   = nt.nodes.new('ShaderNodeMixShader')
out_n = nt.nodes.new('ShaderNodeOutputMaterial')

# Wire up
nt.links.new(tc_a.outputs['Generated'], mp_a.inputs['Vector'])
nt.links.new(mp_a.outputs['Vector'], ns_a.inputs['Vector'])
nt.links.new(ns_a.outputs['Fac'], bmp_a.inputs['Height'])
nt.links.new(tc_b.outputs['Generated'], mp_b.inputs['Vector'])
nt.links.new(mp_b.outputs['Vector'], ns_b.inputs['Vector'])
nt.links.new(ns_b.outputs['Fac'], bmp_b.inputs['Height'])
nt.links.new(bmp_a.outputs['Normal'], bmp_b.inputs['Normal'])
nt.links.new(bmp_b.outputs['Normal'], bsdf.inputs['Normal'])
nt.links.new(attr.outputs['Fac'], mr.inputs['Value'])
nt.links.new(mr.outputs['Result'], mix.inputs['Fac'])
nt.links.new(bsdf.outputs['BSDF'], mix.inputs[1])
nt.links.new(foam_diff.outputs['BSDF'], mix.inputs[2])
nt.links.new(mix.outputs['Shader'], out_n.inputs['Surface'])

mat.blend_method = 'HASHED'
water.data.materials.append(mat)
print("WaterPlane added")
"""
```

5. Save the module `.blend`.
6. **Run the camera-clearance check** (below) whenever the comp camera sits near the water surface.
7. Warn user: **re-check the Ocean modifier time driver after every Blender restart** — it may corrupt to a static float. See `.claude/rules/blender.md §10`.

## Camera Clearance Check (REQUIRED for eye-level cameras)

Sample crest height across **ALL frames** — a 3-frame sample once under-reported max crest by >2×:

```python
code = """
import bpy
scene = bpy.context.scene
obj = bpy.data.objects['WaterPlane']
gmax, gmin = -1e9, 1e9
for f in range(scene.frame_start, scene.frame_end + 1):
    scene.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    me = obj.evaluated_get(dg).to_mesh()
    zs = [v.co.z for v in me.vertices]
    gmax = max(gmax, max(zs)); gmin = min(gmin, min(zs))
    obj.evaluated_get(dg).to_mesh_clear()
print(f"crest={gmax:.3f}m trough={gmin:.3f}m  (camera Z must exceed crest by >=1m)")
"""
```

## Transparency Physics (read before "fixing" white water)

- At grazing angles Fresnel reflectivity → ~1.0 **regardless of Transmission Weight** — an eye-level view toward the horizon mirrors the sky. This is correct water behavior.
- **Roughness ≠ transparency.** Roughness spreads the reflection (sharp mirror → soft sheen); the reflect/transmit split is fixed by IOR + angle. Raising roughness will not reveal what's underwater.
- Blown-out white water = low roughness (≤0.05) sharply mirroring a bright HDRI. Use roughness 0.15–0.25 for the "reflective glass window" look: soft reflection superimposed over visible transmission.
- Transmission needs **dark lakebed geometry below the plane** to transmit onto, else it passes through to the sky and reads as glass.
- Judge the look in a perspective/headset render — a flat forward-facing preview is ~100% grazing angle and always mirror-like. See `.claude/rules/blender.md §16`.

## View-Independence Note

All texture coordinates use `Generated` (object-space), never `Window` or `Camera`. This is required for VR — the scene must look correct from any viewing direction.

## Water to the Lens (learned on Lake Champlain)

When the footage is shot from the waterline, the water runs right to the lens with no near bank.

- **Raise the water instance to flood the near bank:** `lc_water_instance.location.z = 0.3` (was −0.5) brought the water band's distance to the footage from 77 to 55. The camera must still clear the highest crest by ≥1 m (Camera Clearance Check above).
- The near-field band shows the lakebed through shallow water: a dark lakebed (e.g. 0.006, 0.014, 0.024) plus high transmission gives the footage's olive/brown shallows.
- A glossy-color change (0.92,0.95,1.0 → 0.70,0.78,0.88) measured **no effect** at frame 0. Don't count on it for tone.
- If the water module was made local in the comp, check that the local copy is the one rendering (`blender-blast-compose`, orphan trap) before tuning it. A tint on the orphan copy rendered pixel-identical.

### Iteration 9 measurements (Lake Champlain, 2026-11-16; metric = coarse footprint SSIM ÷ 0.824, see `blender-blast-integrate`)

- **Check the Ocean patch covers the view.** The 300 m patch's west edge sat at the camera, so every ray toward the left of the window hit bare LakeBed (z −0.5) or sunken terrain (z −3.3), which read as a beige beach. Ray-cast through the window to check coverage. A local flat `FarWater` plane (8 km square, z −0.06, under the patch) fixed it: integration 0.526 → 0.537.
- **Far water at grazing angles mirrors the horizon sky.** Lower `Specular IOR Level`, not albedo. The sweep spec 0.5 → 0.2 → 0.1 gave 0.529 → 0.531 → 0.537. Spec 0 over-darkened (0.736). A lighter base (0.10,0.14,0.17) got brighter, because diffuse is lit by the sun.
- **In `DynamicWaterMaterial` the visible water is the Glossy branch of the Mix.** Principled `Specular IOR Level` 0.5 → 0.3/0.15 had no effect. The glossy tint IS live once the edited material actually renders, which overturns the "no effect" bullet above (that edit was probably on data that never rendered): tint (0.60,0.62,0.62) moved pixels (strict SSIM 0.603 → 0.607, PSNR 18.91 → 19.39) but not the coarse score.
- **Raising Glossy/Principled roughness 0.02 → 0.12 made the water brighter and bluer, not grayer** (0.743 → 0.719): a rougher surface reflects more of the blue upper sky.
- **Raising the water floods features too.** +0.2 m on the local water objects drowned the snag's dark root tangle, and the score fell (0.7552 → 0.7545). Check what a rise submerges before keeping it.
- **`obj.copy()` of the WaterPlane carries its Ocean modifier AND the `time` driver.** The local swap rendered pixel-identical (mean |diff| 0.0).

### Iteration 10 measurements (Lake Champlain, 2026-11-16)

- **Check which way the glossy-share mask runs.** In `DynamicWaterMaterial` the Mix factor is `Map Range(LENGTH(Object coords), 5→80 m ⇒ 1→0) × noise`, with the object centred on the camera. That puts the mirror-like Glossy at its strongest at the lens, the opposite of physical Fresnel. `To Min` 1 → 0.15 together with a lighter transmission tint (all `Depth Color Ramp` stops → (0.45,0.6,0.8)) gave +0.021 overall (0.8463 → 0.8552 at To Min 0.6, and up to 0.8674 at 0.15 once the right-edge seam had headroom).
- **Mask and tint only work together.** Glossy off with the original dark teal ramp: 0.818. Tint only: 0.8464 (no gain). The `Depth Color Ramp` is the Principled base colour, i.e. the transmission tint, and the same `Map Range` drives it, so changing To Min also recolours the water. Set the ramp stops explicitly.
- **LakeBed edits can be invisible.** LakeBed at z −0.5 sat under the near-shore terrain, so rays through the water hit the terrain. LakeBed colour changes moved nothing (diff 0.0001), and the underwater "lakebed" is the terrain ramp's lowest band. A sand band there was live but gave no gain.
- **Keep the surface blocking sunlight.** `WaterPlane.visible_shadow = False` (sunlight reaching the lakebed) scored lower than leaving it True (0.8597 vs 0.8615 at the same tint).
- **The seam guard caps near-water levers.** The window blends 35% sandy footage, so graying the CG water lowers the blended side's saturation faster than the CG side's. Right-edge dS went +0.027 → +0.034 at To Min 0. Gain headroom elsewhere first: the r23 conifer clumps eased it to +0.015.

### Iteration 11 measurements (Lake Champlain, 2026-11-16: water motion vs the footage over 3 s)

- **Read the time driver, don't assume it.** On record it was `frame / 30.0`, but the bench file held a ping-pong ramp, `(1 - cos(frame / 900 * 6.28318)) * 15`: Ocean time goes 0 → 30 → 0 over 900 frames, at 0.07× real speed near frame 1 and 9.4× at f225.
- **When the scene plays a movie frame-for-frame, time the water to the movie, not to `render.fps`.** A 90 fps video mapped one frame per scene frame means one scene frame = 1/90 s. `frame / 90.0` on the Ocean and on the noise W drivers made the CG near water decorrelate in ~27 frames (0.3 s), exactly like the footage. The ramp had saturated by 9 frames. Rule §16's "divisor = scene fps" holds when the scene plays in real time; with a frame-mapped movie at a different rate, the fps/speed mapping is the owner's call.
- **Displacement isn't what moves the picture.** Near-water temporal std was 4.5 / 4.9 / 6.6 at `wave_scale` ×0.5 / ×1 / ×2, while the footage's is 12.3. The real motion is broad glint and caustic bands over a visible lakebed. Phase-correlation flow on the footage's shallows is 0 px at lags 1–9: a static bed with changing light, not travelling waves.
- **Moving bump on distant water does nothing.** FarWater at grazing angles mirrors a smooth sky: an animated ripple bump changed the render by 0.054 and the far-water std by 0.04.
- **Crest check, all frames:** at `frame/90`, max crest 8.5 cm over 270 frames (0.5 s/frame to evaluate the 591k-vertex GENERATE mesh). Write the result to a file; the MCP call times out at ~2 min.
- **Motion vs a frame-matched SSIM score:** uncorrelated wave contrast always costs score (×2 waves −0.009 on the min frame). Match motion only once the static look is near-exact (`blender-blast-integrate` IMPROVEMENTS, iteration 11 method).
- **Real-time 90 fps (John's ruling, r4):** with the scene at 90 fps and the movie mapped frame-for-frame, `frame / 90.0` is real time and satisfies §16. Changing `render.fps` alone was render-neutral (motion blur off). The speed factor S = 1.0 fits the footage's near-water decorrelation about as well as 1.6 (lag 9: 0.41 / 0.55 vs footage 0.56). Score differences between speeds are random-state noise (a +0.011 screen became −0.008 on the min over 30 frames).

### Iteration 12 measurements (Lake Champlain, 2026-11-18: tree shadows on the shallows)

- **How much of the water's look each light supplies:** excluding the scene Sun from `WaterPlane_lc3d` dropped the near water from 152 to 111 luminance levels. The surface's diffuse/specular direct term is a third of its brightness. The lakebed under it shows through at only ~10 % (Transmission 0.85 × tint (0.45, 0.6, 0.8)).
- **Shadows on this water go on the surface's direct term:** light the water with a sun at the footage's direction, light-linked to receive only `WaterPlane_lc3d`, with a blocker set that holds the trees and every solid object but not the water. Exclude the water from the old sun. A sunlit, shadowed bed under the water is nearly invisible here.
- **Cost:** the scene Sun's front-left glints on the near water go away, about −0.001 in the far-water band.
- Real shallows put the shadow on the bed, where refraction through moving waves smears it. Footage streaks are 1.3–2× wider and lighter at the core than surface shadows. A softer sun (1.5°) doesn't imitate that (−0.0006).
- **Update (r8):** the shadow source is now a continuous leaf-bare shore forest around the camera (John's scene fact), not three props. The CasterSun keeps receiver-only linking on the water, the same pattern as TreeSun; its shadow-linking blocker set changed nothing (mean diff 0.0001) and was dropped. The forest's sky occlusion darkens the near water by about 4 levels at no score cost.

### Iteration 13 measurements (Lake Champlain, 2026-11-19: the lakebed and the light in the shallows)

- **Correction to iteration 12's "the bed shows at ~10 %":** a stand-in `FarWater` plane sat 6 cm under the Ocean surface. Every refracted ray hit its sky mirror (the milky near water), and the surface blocked the sun from the bed. Before touching an underwater look, ray-cast the window pixels through the surface and list every hit. Make stand-ins invisible to transmission, shadow and diffuse rays; don't cut holes, because an Ocean patch may not cover every far ray.
- **Bed geometry vs optical depth:** the DEM had no bathymetry (hydro-flattened −0.5…−0.78). The bed mesh stays at ≥ −0.1 m, above the DEM floor and below the troughs (−0.08). The shelf/drop-off depth lives in a `vdepth` point attribute driving absorption T = exp(−σ·vdepth·(1/|I.z| + 1/sin el)), σ (0.6, 0.35, 0.35)/m. A bed deeper than ~0.1 m displaces the shadows from where a Z = 0 streak fit put them; one at −0.06 pokes through the troughs at grazing angles.
- **Fully clear water reads worse than slightly turbid water.** Even with a black bed and zero specular, wave-facet Fresnel gives 60–100 levels of sky reflection that dilutes bed shadows. 5 % turbidity (transmission 0.95) lit by the caster sun puts a crisp in-water shadow back; a darker tint (0.24, 0.32, 0.45) holds the levels.
- **Bump layers with Distance 1 m are too strong once the water is clear.** At strengths 1.2/0.9/0.7 they scramble the refracted bed. 0.30/0.225/0.175 inshore, ramping back to the old ripples 6–14 m from the shore (a calm cove with wind ripples beyond the fetch), scored best.
- **Reflections:** with clear water every object should reflect (`visible_glossy` on). The snag's dark reflection and the forest in the side water were worth +0.0086 / +0.0080.
- **Motion still costs frame-matched SSIM:** shadow-masked caustics (4D Voronoi, `frame/90`) cost −0.001…−0.006, and Ocean ×1.5 −0.004. r1's calm bumps reduced near-water motion; restoring it is a realism choice.
- **Crest clearance** is unchanged: the Ocean geometry was not edited (the bump is shading only).

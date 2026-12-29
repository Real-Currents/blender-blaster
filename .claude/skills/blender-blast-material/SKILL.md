---
name: blender-blast-material
description: Apply or tune PBR/procedural shaders — Bryce elevation/slope bands, wet-line, Voronoi grain, or video texture emission. All materials must be view-independent (no screen-space coordinates).
argument-hint: [world-name] [--object ObjectName] [--preset bryce|water|video|rock|bark] [--video-path PATH] [--module-blend PATH]
allowed-tools: Read Write Glob Bash(ls *)
context: fork
agent: blender-blast-material
---

Apply or modify a material on an object in a Blender module `.blend` for world `$0`.

## Presets

### `bryce` — Elevation terrain with heightmap-driven color

**Do NOT use `ShaderNodeNewGeometry.Position` → Z → ColorRamp Fac** for displaced terrain.
World-space Z is in meters (e.g. 589m) — the [0,1] ramp clamps everywhere. See `.claude/rules/blender.md §13`.

The correct approach samples the displacement heightmap PNG via UV — same image the Displace modifier uses, so pixel [0,1] = elevation [z_min, z_max], scale-independent and perfectly aligned.

With a heightmap (`img` already loaded for the Displace modifier):

```python
code = """
import bpy

# img must already be loaded (same image used by Displace modifier)
img = bpy.data.images.get("<heightmap_name>")  # e.g. "lc_terrain.png"
img.colorspace_settings.name = 'Non-Color'

mat = bpy.data.materials.get("TerrainBryce") or bpy.data.materials.new("TerrainBryce")
mat.use_nodes = True; nt = mat.node_tree; nt.nodes.clear()

tc       = nt.nodes.new('ShaderNodeTexCoord')
img_node = nt.nodes.new('ShaderNodeTexImage')
img_node.image = img
sep      = nt.nodes.new('ShaderNodeSeparateColor')
ramp_e   = nt.nodes.new('ShaderNodeValToRGB')
# pixel=0 (low/lake) → deep green;  pixel=1 (high/peaks) → sandy brown
cr = ramp_e.color_ramp
cr.elements[0].position = 0.0;  cr.elements[0].color = (0.02, 0.10, 0.04, 1)
cr.elements[1].position = 1.0;  cr.elements[1].color = (0.45, 0.38, 0.28, 1)
cr.elements.new(0.18).color = (0.08, 0.22, 0.06, 1)   # forest slope mid

# Slope mask using Normal (works correctly at any scale)
geo    = nt.nodes.new('ShaderNodeNewGeometry')
dot    = nt.nodes.new('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'
up_v   = nt.nodes.new('ShaderNodeCombineXYZ'); up_v.inputs['Z'].default_value = 1.0
slope  = nt.nodes.new('ShaderNodeMapRange')
slope.inputs['From Min'].default_value = 0.5
slope.inputs['From Max'].default_value = 0.9
rock_c = nt.nodes.new('ShaderNodeRGB'); rock_c.outputs[0].default_value = (0.3, 0.28, 0.25, 1)
mix_s  = nt.nodes.new('ShaderNodeMixRGB'); mix_s.blend_type = 'MIX'

bsdf   = nt.nodes.new('ShaderNodeBsdfPrincipled')
bsdf.inputs['Roughness'].default_value = 0.85
out_n  = nt.nodes.new('ShaderNodeOutputMaterial')

nt.links.new(tc.outputs['UV'],           img_node.inputs['Vector'])
nt.links.new(img_node.outputs['Color'],  sep.inputs['Color'])
nt.links.new(sep.outputs['Red'],         ramp_e.inputs['Fac'])
nt.links.new(geo.outputs['Normal'],      dot.inputs[0])
nt.links.new(up_v.outputs['Vector'],     dot.inputs[1])
nt.links.new(dot.outputs['Value'],       slope.inputs['Value'])
nt.links.new(slope.outputs['Result'],    mix_s.inputs['Fac'])
nt.links.new(ramp_e.outputs['Color'],    mix_s.inputs['Color1'])
nt.links.new(rock_c.outputs['Color'],    mix_s.inputs['Color2'])
nt.links.new(mix_s.outputs['Color'],     bsdf.inputs['Base Color'])
nt.links.new(bsdf.outputs['BSDF'],      out_n.inputs['Surface'])
print("TerrainBryce applied")
"""
```

**If no heightmap exists** (non-displaced terrain), use Position Z with explicit normalization:

```python
geo = nt.nodes.new('ShaderNodeNewGeometry')
sep = nt.nodes.new('ShaderNodeSeparateXYZ')
mr  = nt.nodes.new('ShaderNodeMapRange')
mr.inputs['From Min'].default_value = <z_min_world>  # actual world-space Z minimum
mr.inputs['From Max'].default_value = <z_max_world>  # actual world-space Z maximum
nt.links.new(geo.outputs['Position'], sep.inputs['Vector'])
nt.links.new(sep.outputs['Z'],        mr.inputs['Value'])
nt.links.new(mr.outputs['Result'],    ramp_e.inputs['Fac'])
```

### `video` — Stereo video left-eye texture (Emission, shadeless)

```python
code = """
import bpy

mat = bpy.data.materials.new("VideoMaterial")
mat.use_nodes = True; nt = mat.node_tree; nt.nodes.clear()

tc   = nt.nodes.new('ShaderNodeTexCoord')
mp   = nt.nodes.new('ShaderNodeMapping')
mp.inputs['Scale'].default_value = (2.0, 1.0, 1.0)   # Scale X=2 → left half of stereo pair
mp.inputs['Location'].default_value = (0.0, 0.0, 0.0)

img_tex = nt.nodes.new('ShaderNodeTexImage')
# Load video: bpy.data.images.load("<video_path>", check_existing=True)
img_tex.image = bpy.data.images.get("<video_filename>")
img_tex.image.source = 'MOVIE'

emit = nt.nodes.new('ShaderNodeEmission')
out_n = nt.nodes.new('ShaderNodeOutputMaterial')
nt.links.new(tc.outputs['UV'], mp.inputs['Vector'])
nt.links.new(mp.outputs['Vector'], img_tex.inputs['Vector'])
nt.links.new(img_tex.outputs['Color'], emit.inputs['Color'])
nt.links.new(emit.outputs['Emission'], out_n.inputs['Surface'])

obj = bpy.data.objects["<plane_name>"]
obj.data.materials.append(mat)
obj.hide_render = True   # VideoPlane renders via compositing, not scene render
print("VideoMaterial applied (shadeless left-eye stereo crop)")
"""
```

## Key Rule

All materials must use `UV`, `Generated`, `Object`, or `World` texture coordinates. **Never** use `Window` or `Camera` coordinates — they break in VR/XR contexts. See `.claude/rules/blender.md §5`.

## Video Window In-Scene (VR180 portal; learned on Lake Champlain)

When the VideoPlane renders inside the scene as a semi-transparent window (instead of being composited):

- Opacity: `MixShader(Fac=0.65, Transparent BSDF, Emission)` keeps the window at 65% video. A transparent window holds its luminance because the bright CG behind it shows through.
- **2026-11-16 (EdgeBench iteration 10 r25, John's instruction "the video should be about 65% opaque"): check the input order before reading Fac.**
  - In `bench_Lake_Champlain_nicole.blend`, `VP_MixOpacity` has input 1 = Emission (video) and input 2 = Transparent. So the long-standing Fac 0.65 there meant 65% Transparent = **35% video**.
  - It is now **Fac 0.35 = 65% video, 35% CG**.
  - Fac weights shader 2: video share = 1 − Fac when Emission is input 1, and = Fac when Emission is input 2.
  - The truth render (Fac 0, plane alone) and the plane-hidden scene renders don't depend on Fac, so the integration score is unchanged (0.8674 both ways; scene render diff 0.0001).
  - Plane-on seam limits measured at the old opacity no longer apply: re-baseline them (`blender-blast-integrate` IMPROVEMENTS, r25).
  - Measured at 65% video: a tree wall cut at the window border still steps (right edge dLum +8.1, dS +0.044, against +13.6 / +0.047 at 35% video). Stronger video hides the luminance step, not the saturation step.
- Frame mapping lives on the texture node's `image_user` (`frame_start`, `frame_duration`, `frame_offset`). Read these values; never assume the scene-frame to video-frame mapping (e.g. scene frame 1 = video frame 0 with `frame_start=1`, duration 2430).
- **Native multiview image textures don't route per eye in Cycles 5.3.** A red/blue synthetic SBS test came out the same on both eyes. For true per-eye video, do two passes, UV-shifted to the left and right halves, and compose the SBS from those. Verify by column-band diff.
- AgX Punchy at exposure 1.5 brightens and desaturates the emission relative to the raw footage. Compare tone against the footage through the same view transform, never against raw pixel values.
- A camera-coincident plane used to render a "truth" image must show the footage. Vision-check it (see `blender-blast-integrate` Step 1 and pitfall 1).

### Iteration 9 measurements (Lake Champlain, 2026-11-16)

- **Distant surfaces are lit by Fresnel, not albedo.** Terrain at 2–3 km is seen at grazing angles. Darkening its colour ramp ×0.6/×0.4 did nothing (0.7064 → 0.7067/0.7058), while `Specular IOR Level` 0.5 → 0 moved it (0.706 → 0.724). Kill specular on matte distant surfaces before tuning albedo.
- **View-independent aerial perspective (VR-safe).** `Base Color = Mix(ramp, haze (0.30,0.33,0.36))`, with Factor = `MapRange(VectorMath DISTANCE(Geometry.Position, fixed world anchor = camera location), 300 → 3000 m, 0 → H, clamp)`. H 0.6 gave 0.724 → 0.743. H 0.85 gave 0.742, 0.45 gave 0.754 and 0.3 gave 0.752 (both after a lighting change, against 0.755 at H 0.6). Distance from a fixed world point isn't camera space, and it follows §13 (Position only through an explicit MapRange).
- **Zero-user materials are dropped on save.** Delete an object, save, then try to reuse its material, and you get a KeyError. Recreate it when missing.
- **Wet bark under AgX Punchy at 1.5 needs a lighter albedo than it looks.** (0.03,0.025,0.02) rendered 63 lum where the footage's dark log reads 104; (0.12,0.10,0.08) rendered 89 and scored best.

### Iteration 10 measurements (Lake Champlain, 2026-11-16)

- **A flat card has no self-shadowing, so sunlight whitens it under AgX.** A twig-mass card at albedo 0.34–0.8 read as pale fog. A red/blue diagnostic render (mass pure red, conifer pure blue) showed the card was opaque, but sun-lit red came out pink-white while shadowed red stayed red. Dark albedo fixed it: mass (0.38,0.33,0.26), conifer (0.05,0.055,0.03). Moving from conifer 0.12 to 0.05 alone gave +0.015 (0.786 → 0.800).
- **Diffuse+Translucent on a backlit card glows.** Mix 0.5–0.8 made the card a glowing backdrop behind dark trunks (the footage is inverted: pale trunks on dark gaps): 0.68 vs 0.73.
- **Coarse SSIM is luminance-only.** Region mean colours matched the footage within ~10 levels while the score barely moved. Structure (where the dark and bright masses are) was the lever, not hue.
- **Mean-error maps mislead an SSIM lever.** The trunk base read 20–53 levels too dark in mean, but fading the conifer out there lost 0.013: the dark structure correlated with the footage.

## Lakebed Under Clear Water (learned on Lake Champlain, iteration 13)

- **Parametric bed, no footage pixels:** depth = f(distance to the DEM shoreline) (`cc_bench/work/bedfield_iter13.py`: shelf 0.15 m/m to 1.5 m, smoothstep drop-off to 4 m from 8 m out), stored as a point attribute, not as geometry depth (see blender-blast-water).
- **Shader (`build_bed_iter13.py`, `Iter13_bedMat`):** sand albedo with low-frequency noise patches + grain, multiplied by T = exp(−σ·path), path = vdepth·(1/|Incoming.z| + 1/sin(sun el)); base = albedo·T + deep·(1−T) with deep (0.025, 0.045, 0.055). Read depth from the attribute, never raw Position as a ramp Fac (pitfall 13).
- **Albedo calibrates against the light, not against "sand":** with the caster sun at energy 24 the best sand was ~0.036 linear. Match the near-water levels to the footage over spread frames, not frame 1.
- **Uncorrelated bed texture is neutral-to-negative** under a frame-matched SSIM (uniform vs patched sand: −0.0009 / +0.0032). Real structure only helps where it is.
- **World-position lookups are view-independent:** a DEM-derived EDT image (shore distance), mapped from world x/y with a Mapping node, drives masks (the ripple boundary). Pack the image into the .blend.

## Footage-Derived Lakebed Detail (Lake Champlain, iteration 14; only where the owner allows footage detail)

- **Label it.** Image and nodes `LakebedFootageDetail_*`, logged as footage-derived in the IMPROVEMENTS ledger. A Value node `LakebedFootageDetail_amount` (1 on / 0 off) gives the with/without numbers.
- **Static only.** Use the footage's per-pixel temporal median, never the playing video, so the motion stays CG.
- **Where it acts:** a per-channel gain G multiplies the bed's *final* base colour (after the depth absorption): `base * (1 + amount * (G − 1))`. Fitted through the renders, so it holds only what the CG water lacks.
- **View-independent lookup (§5):** world-anchored polar/log coordinates about a fixed world point, from Object coordinates. `s = (ln max(r, 0.05) − LR0)/(LR1 − LR0)`, `t = (atan2(dy, dx) − TH0)/(TH1 − TH0)`. Texel density then roughly follows the camera's pixel density from 2 m to 300 m. Image: float, Non-Color, Linear, EXTEND, packed.
- **Edges:** G is exactly 1 at the texture border and feathered to 1 inside the window edge, so the VR180 view outside the window shows the procedural bed with no seam.
- **Lake Champlain numbers:** 708 × 488 texels. G spans 0.05–15, median ≈ 1.0. Slope about 11.5 display levels per unit G under 0.6–4 m of clear water.

# Volume-Based Water Technique Reference

## Source

**Tutorial:** BlenderHack: Create REALISTIC 3D Water in Minutes!
**URL:** https://youtu.be/XnU2J1eZoCk
**Project files:** https://picxolab.gumroad.com/l/WaterCaustics

## Technique Summary

Replace the flat water plane with a cube that has real volume. The cube uses:
- **Surface:** Principled BSDF (IOR 1.333, transmission, roughness 0.15-0.25) for surface reflection/refraction
- **Volume:** Volume Absorption node connected to Material Output → Volume socket
  - Color: blue-teal (higher blue, medium green, low red = skewed absorption)
  - Density: low for lakes (~0.5-2.0), higher for murky water
- **Optional:** Volume Scatter for underwater god rays and turbidity (density ~0.1)
- **Ocean Modifier** on the top face for wave displacement
- **Lakebed** at the bottom of the cube — caustics from surface refraction project onto it

## Why This Beats Flat Plane + ColorRamp

| Aspect | Flat Plane + ColorRamp | Cube + Volume Absorption |
|--------|------------------------|--------------------------|
| Depth color | Manual ramp, faked | Physical — light absorbed by distance through volume |
| Caustics | Impossible | Real caustic patterns on lakebed |
| God rays | Impossible | Volume scatter produces them |
| At grazing angles | Fresnel dominates → white | Volume darkens naturally at shallow viewing angles |
| GLM comparison | "Blown-out white" (poor) | Expected to match reference (steel-blue to teal) |

## Physical Water Absorption (from Blender Stack Exchange)

> At small scales the volumetric effects are negligible, making the water appear almost clear. The skewed absorption colours (set it with higher Blue, medium Green and low Red) give the different colors at different depths. The scatter can give volumetric rays and the IOR will give 'Snell's window' effects when viewed from within. This just needs: low Roughness, high Transmission, low volume Density, blueish volume absorption.

## Implementation Plan (for Lake Champlain Iteration 2+)

1. Open `lc_water.blend` headlessly
2. Replace WaterPlane (flat 54m plane) with a cube: 200m × 200m × 5m
3. Move the Ocean Modifier to the top face only (or keep on full cube — test both)
4. Add Volume Absorption to the water material:
   - Color: (0.02, 0.08, 0.12) — deep blue-teal
   - Density: 1.0 (tune for lake water clarity)
5. Add Volume Scatter (optional):
   - Color: (0.02, 0.08, 0.12)
   - Density: 0.1
6. Keep Principled BSDF on Surface socket (IOR, transmission, roughness)
7. Remove the fake Depth ColorRamp — volume absorption handles it
8. Keep LakeBed plane at bottom of cube (Z=-5m or adjust)
9. Ensure LakeBed is in the `lc_water` collection (not Scene Collection)
10. Re-add Ocean time driver: `frame / 30.0`
11. Test render at full resolution (4096×2048 SBS, 60 frames)
12. Upload to Discord FIRST, then PSNR + GLM comparison

## Caustics Rendering in Cycles

Cycles supports refractive caustics natively when:
- The light source is direct (Sun light works best)
- The surface has transmission > 0
- The volume below has absorption (so caustic patterns are visible as bright spots on the dark lakebed)
- `scene.cycles.caustics_refractive = True` may need to be set (Blender 4.0+)

Note: Caustics are computationally expensive. For 60-frame test renders at 8 samples, caustics may be noisy. Increase to 16-32 samples for final delivery if caustics are important.

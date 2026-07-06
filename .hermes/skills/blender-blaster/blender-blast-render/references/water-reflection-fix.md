# Water Reflection Fix: Diffuse BSDF Kills Reflections

Session: 2026-07-04. Applied to `Lake_Champlain_detail.blend`.

## Problem

The water surface reflected **nothing** — no sky, no HDRI, no surroundings. Vision analysis confirmed: "flat, matte, non-reflective... behaves like a piece of opaque, dull plastic."

## Root Cause

The `DynamicWaterMaterial` used a Mix Shader to blend between:
- **Principled BSDF** (factor 0): transmission 0.85, roughness 0.02, IOR 1.333 — should reflect via Fresnel
- **Diffuse BSDF** (factor 1): color [0.8, 0.85, 0.88], roughness 0 — **pure matte, NO reflection capability**

A Diffuse BSDF only scatters light; it cannot produce specular reflections of any kind. When the Mix factor (driven by a foam/depth Clamp chain) favored the Diffuse path, the water surface showed flat gray instead of sky/scene reflections.

## Fix

1. **Replaced Diffuse BSDF with Glossy BSDF** (roughness 0.05, same color [0.8, 0.85, 0.88]). The Glossy BSDF can actually reflect the HDRI environment.
2. **Connected Bump normals to the Glossy BSDF**: `Bump.002.Normal → Glossy BSDF.Normal` — without this, the Glossy surface used flat normals and looked unrealistic.
3. **Lowered Principled BSDF roughness** from 0.2 to 0.02 for sharper Fresnel reflections on the transmission path.

## Key Principle

**Never use a Diffuse BSDF in a water material's Mix Shader.** Diffuse BSDF cannot reflect anything — it only scatters light. If you need a second shader in a water Mix (for foam, shallow areas, depth variation), use a Glossy BSDF instead, which will reflect the environment while still providing a tinted surface for non-transmissive areas.

## Node Setup After Fix

```
Bump chain (3x Noise → Bump → Bump.001 → Bump.002)
    ↓ Normal
Principled BSDF (roughness 0.02, IOR 1.333, transmission 0.85)
    ↓ BSDF → Mix Shader (shader 0)
    
Bump.002.Normal → Glossy BSDF (roughness 0.05, color from foam)
    ↓ BSDF → Mix Shader (shader 1)

Clamp.Result → Mix Shader.Factor
Mix Shader → Material Output
```

## Blender 5.1 Note

`ShaderNodeBsdfGlossy` in Blender 5.1 maps to `ShaderNodeBsdfAnisotropic` internally. The node inputs are: Color, Roughness, Anisotropy, Rotation, Normal, Tangent, Weight. Set Anisotropy to 0 for uniform glossy reflection. There is no IOR input on the Glossy BSDF — IOR is handled by the Principled BSDF in the other mix path.

## World/HDRI Also Required

The HDRI environment texture (`kloofendal_puresky_4k.hdr`) in the World node tree was also missing from the detail file — it had a gray ColorRamp gradient instead. Without the HDRI, even a correctly set up Glossy BSDF would have nothing to reflect. See the SKILL.md section on syncing World/HDRI nodes.

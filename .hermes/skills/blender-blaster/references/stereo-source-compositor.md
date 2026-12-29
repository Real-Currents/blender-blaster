# Native per-eye source footage with Compositor Switch View

Status: added for iteration 20 on 2026-12-29. **Implementation is not verified until the direct-left/direct-right controls below pass.** Do not describe it as proven merely because the nodes exist.

Use this when a world-space VideoPlane shows stereo source footage and the VR180 render must preserve the source's actual left and right eyes. The old single-material path maps the left source eye to both rendered eyes; that is animated but monoscopic within the window.

## Required properties

- One GUI Blender through MCP; no headless/background instance.
- Native combined SBS output, not separate eye PNG sequences stitched later.
- The same world-space VideoPlane geometry and Camera.001 in every helper scene; do not duplicate the rectangular mesh or change its transform.
- UV/Object/Generated footage coordinates only. No Window/Camera texture coordinates and no screen-space footage paste.
- Preserve the existing animation, frame mapping and stabilisation.
- Keep the source movie unchanged.

## Architecture

Render the CG once and the existing VideoPlane in two cheap helper scenes:

```text
Main scene / CG view layer
  - excludes the dedicated VideoPlane collection
  - native stereo CG, both eyes

Left-source helper scene
  - links the same Camera.001 and VideoPlane collection
  - transparent film
  - view-layer material_override = pure left-source material

Right-source helper scene
  - links the same Camera.001 and VideoPlane collection
  - transparent film
  - view-layer material_override = pure right-source material

Main compositor:
  CG + left plane → Alpha Over at the video fraction → left result
  CG + right plane → Alpha Over at the video fraction → right result
  left result + right result → CompositorNodeSwitchView → native stereo output
```

The helper scenes share the VideoPlane object; they do not contain copies. The CG is path-traced once. The extra helper renders contain only the emissive plane and are cheap, although scene synchronisation overhead must still be measured.

## Source-eye UV mapping

For a side-by-side movie whose left eye occupies U `[0, 0.5]`, keep the existing left-eye mapping. The right eye occupies `[0.5, 1.0]`.

If the existing stabilisation and border logic operate in left-normalised coordinates, apply the same logic to the right eye and add `0.5` **after** those calculations, immediately before the Image Texture's Vector input:

```python
right = original_material.copy()
right.name = 'SourceRightMaterial'
nt = right.node_tree
add = nt.nodes.new('ShaderNodeMath')
add.operation = 'ADD'
add.name = 'SourceEyeRightOffset'
add.inputs[1].default_value = 0.5
nt.links.new(nt.nodes['Stab_umin'].outputs['Value'], add.inputs[0])
nt.links.new(add.outputs['Value'], nt.nodes['Stab_comb'].inputs['X'])
```

This preserves the original clamp/feather widths in each eye's own coordinates. Do not simply move the initial Mapping offset and leave clamps calibrated for the left eye.

For helper rendering, use pure emission versions of the source materials. Apply the final video opacity in the compositor, once. If the helper material is already 65% opaque and the compositor applies 65% again, the result is wrong.

## Blender 5.3 compositor API

`CompositorNodeSwitchView` has colour inputs named `left` and `right` and one `Image` output. It combines the left view of the left input with the right view of the right input into a stereo result.

Blender 5.3 uses a scene compositing node group and Group Output; `CompositorNodeComposite` is undefined:

```python
ng = bpy.data.node_groups.new('VR180_StereoSource', 'CompositorNodeTree')
ng.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
output = ng.nodes.new('NodeGroupOutput')
scene.compositing_node_group = ng
scene.use_nodes = True
```

Add `CompositorNodeRLayers` nodes for the main CG layer and the two helper scenes, two `CompositorNodeAlphaOver` nodes, and one `CompositorNodeSwitchView`. Link the Switch View output to the Group Output's `Image` input.

On every frame, call `frame_set(frame)` on the main scene **and both helper scenes**. Otherwise the main CG can advance while one footage helper remains on frame 1.

## Verification controls

Before any sequence, render three matched native-SBS frames:

1. **Direct-left control:** the ordinary scene and original VideoMaterial, no compositor substitution.
2. **Direct-right control:** the ordinary scene with the right-source VideoMaterial, no compositor substitution.
3. **Compositor result:** CG plus separate source helpers and Switch View.

Acceptance:

- compositor left matches direct-left within a measured pixel tolerance;
- compositor right matches direct-right within the same tolerance;
- direct-right differs measurably from direct-left inside the footage window;
- both output eyes have the correct fisheye circles and dimensions;
- anaglyph/disparity inspection confirms actual source-footage parallax rather than identical texture in both eyes;
- seam, black/blown-frame and animation checks pass;
- frames 1, 90 and 180 prove both helpers advance.

A nonzero left/right difference alone is insufficient: the CG already has parallax. The right-eye direct-render control is what proves the new source mapping reaches the output.

Only after these controls should a 180-frame verification render or a full sequence begin. Review the encoded verification clip before continuing to the remaining frames.

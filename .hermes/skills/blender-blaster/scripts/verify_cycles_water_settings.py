"""Read-only live scene/render/water verification payload.

Run through the required mcp_script wrapper, not as a bare MCP script and never with
headless Blender. The wrapper should expose this file's `result` value.
Edit WATER_OBJECT / WATER_MATERIAL for the project, or set them before exec.
"""
import bpy

sc = bpy.context.scene
rd = sc.render
water_name = globals().get('WATER_OBJECT', 'WaterPlane')
material_name = globals().get('WATER_MATERIAL', 'DynamicWaterMaterial')
report = {'scene': {}, 'render': {}, 'cycles': {}, 'water': {}, 'material': {}, 'warnings': []}
report['scene'] = {
    'file': bpy.data.filepath,
    'name': sc.name,
    'dirty': bpy.data.is_dirty,
    'camera': sc.camera.name if sc.camera else None,
    'frame_start': sc.frame_start,
    'frame_end': sc.frame_end,
    'frame_current': sc.frame_current,
    'fps': rd.fps,
    'fps_base': rd.fps_base,
}
report['render'] = {
    'engine': rd.engine,
    'resolution_per_eye': [rd.resolution_x, rd.resolution_y],
    'resolution_percentage': rd.resolution_percentage,
    'use_multiview': rd.use_multiview,
    'views_format': rd.views_format,
    'image_views_format': rd.image_settings.views_format,
    'stereo_display': rd.image_settings.stereo_3d_format.display_mode,
    'filepath': rd.filepath,
    'file_format': rd.image_settings.file_format,
    'persistent_data': rd.use_persistent_data,
}
report['cycles'] = {
    'device': sc.cycles.device,
    'samples': sc.cycles.samples,
    'use_adaptive_sampling': sc.cycles.use_adaptive_sampling,
    'adaptive_threshold': sc.cycles.adaptive_threshold,
    'use_denoising': sc.cycles.use_denoising,
    'caustics_reflective': sc.cycles.caustics_reflective,
    'caustics_refractive': sc.cycles.caustics_refractive,
    'seed': sc.cycles.seed,
    'use_animated_seed': getattr(sc.cycles, 'use_animated_seed', None),
    'sampling_pattern': getattr(sc.cycles, 'sampling_pattern', None),
}
report['colour'] = {
    'view_transform': sc.view_settings.view_transform,
    'look': sc.view_settings.look,
    'exposure': sc.view_settings.exposure,
}

# Search the active scene and its collection instances, not only bpy.data.objects.
def scene_objects(objects, prefix=''):
    for ob in objects:
        yield prefix + ob.name, ob
        if ob.instance_type == 'COLLECTION' and ob.instance_collection:
            yield from scene_objects(ob.instance_collection.all_objects, prefix + ob.name + '/')

candidates = [(path, ob) for path, ob in scene_objects(sc.objects)
              if ob.name == water_name or ob.name.endswith('_lc3d') and 'WaterPlane' in ob.name]
if not candidates:
    report['warnings'].append(f'No rendered scene object found for {water_name!r}')
else:
    for path, ob in candidates:
        entry = {
            'path': path,
            'hide_render': ob.hide_render,
            'hide_viewport': ob.hide_viewport,
            'scale': list(ob.scale),
            'visibility': {k: getattr(ob, k) for k in (
                'visible_camera', 'visible_diffuse', 'visible_glossy',
                'visible_transmission', 'visible_shadow', 'visible_volume_scatter')},
            'modifiers': [],
        }
        for mod in ob.modifiers:
            if mod.type != 'OCEAN':
                continue
            ocean = {
                'name': mod.name,
                'show_viewport': mod.show_viewport,
                'show_render': mod.show_render,
                'geometry_mode': mod.geometry_mode,
                'wave_scale': mod.wave_scale,
                'wave_scale_min': mod.wave_scale_min,
                'choppiness': mod.choppiness,
                'wave_alignment': mod.wave_alignment,
                'wave_direction': mod.wave_direction,
                'wind_velocity': mod.wind_velocity,
                'resolution': mod.resolution,
                'spatial_size': mod.spatial_size,
                'time': mod.time,
            }
            if ob.animation_data:
                ocean['drivers'] = [
                    {'path': d.data_path, 'expression': d.driver.expression, 'valid': d.driver.is_valid}
                    for d in ob.animation_data.drivers if f'modifiers["{mod.name}"]' in d.data_path
                ]
            entry['modifiers'].append(ocean)
        report['water'][path] = entry

mat = bpy.data.materials.get(material_name) or bpy.data.materials.get(material_name + '_lc3d')
if not mat or not mat.use_nodes:
    report['warnings'].append(f'Material {material_name!r} (or _lc3d) not found/not using nodes')
else:
    nt = mat.node_tree
    report['material'] = {
        'name': mat.name,
        'nodes': [
            {
                'name': n.name,
                'type': n.type,
                'mute': n.mute,
                'inputs': {
                    i.name: (list(i.default_value) if hasattr(i.default_value, '__len__') else i.default_value)
                    for i in n.inputs
                    if hasattr(i, 'default_value') and n.type in ('TEX_NOISE', 'BSDF_PRINCIPLED', 'BUMP')
                    and i.name in ('W', 'Scale', 'Detail', 'Roughness', 'Transmission Weight', 'IOR', 'Strength', 'Distance')
                },
            }
            for n in nt.nodes if n.type in ('TEX_NOISE', 'BSDF_PRINCIPLED', 'BUMP', 'MIX_SHADER')
        ],
        'drivers': [
            {'path': d.data_path, 'expression': d.driver.expression, 'valid': d.driver.is_valid}
            for d in (nt.animation_data.drivers if nt.animation_data else [])
        ],
    }

result = report

"""
Template: Edit water material in a module .blend via MCP in the running GUI Blender.

This script opens a water module .blend, applies material changes (roughness,
depth-gradient ColorRamp, lakebed plane, ocean time driver), and saves.

Usage (one instance — never `blender -b`):
    Open the module with wm.open_mainfile in its own MCP call, then send this
    file's content as the MCP payload. Afterwards reopen the comp file so
    linked libraries refresh.

Before running, set the variables in the CONFIG section below.
"""
import bpy
import sys

# ============================================================
# CONFIG — edit these for your project
# ============================================================
WATER_BLEND = "/path/to/modules/lc_water.blend"
WATER_COLLECTION_NAME = "lc_water"  # named collection that gets linked to comp

# Material parameters
ROUGHNESS = 0.20           # 0.15-0.25 for "reflective glass window" look
TRANSMISSION = 0.85        # slightly lower than 0.95 so depth color shows
DEPTH_COLORS = [
    (0.0,  (0.02, 0.08, 0.12, 1.0)),   # deep steel blue
    (0.65, (0.05, 0.18, 0.20, 1.0)),   # teal transition
    (1.0,  (0.12, 0.15, 0.10, 1.0)),   # olive-brown shallow
]
LAKEBED_Z = -0.5           # Z position of lakebed plane
LAKEBED_SIZE = 200         # size in meters
OCEAN_TIME_EXPR = "frame / 30.0"  # divisor = scene fps
MAT_NAME = "DynamicWaterMaterial"  # name of water material to edit

# ============================================================
# IMPLEMENTATION
# ============================================================
print(f"[water_edit] Opening {WATER_BLEND}...")
bpy.ops.wm.open_mainfile(filepath=WATER_BLEND)

mat = bpy.data.materials.get(MAT_NAME)
if not mat:
    print(f"[ERROR] Material '{MAT_NAME}' not found!")
    sys.exit(1)

nt = mat.node_tree
nodes = nt.nodes
links = nt.links

# --- 1. Raise roughness ---
bsdf = nodes['Principled BSDF']
bsdf.inputs['Roughness'].default_value = ROUGHNESS
print(f"[water_edit] Roughness -> {ROUGHNESS}")

# --- 2. Lower transmission ---
bsdf.inputs['Transmission Weight'].default_value = TRANSMISSION
print(f"[water_edit] Transmission -> {TRANSMISSION}")

# --- 3. Add depth-gradient ColorRamp ---
ramp_name = "Depth Color Ramp"
if ramp_name in nodes:
    depth_ramp = nodes[ramp_name]
else:
    depth_ramp = nt.nodes.new('ShaderNodeValToRGB')
    depth_ramp.name = ramp_name

cr = depth_ramp.color_ramp
cr.interpolation = 'EASE'
while len(cr.elements) > 1:
    cr.elements.remove(cr.elements[-1])

for pos, color in DEPTH_COLORS:
    if pos == 0.0:
        cr.elements[0].position = pos
        cr.elements[0].color = color
    else:
        e = cr.elements.new(pos)
        e.color = color

# Connect to existing Map Range (distance from shore) -> ColorRamp -> Base Color
map_range = nodes.get('Map Range')
if map_range:
    for l in list(links):
        if l.from_node == map_range and l.to_node == depth_ramp:
            links.remove(l)
    links.new(map_range.outputs['Result'], depth_ramp.inputs['Fac'])

for l in list(links):
    if l.to_node == bsdf and l.to_socket == bsdf.inputs['Base Color']:
        links.remove(l)
links.new(depth_ramp.outputs['Color'], bsdf.inputs['Base Color'])
print(f"[water_edit] Depth ColorRamp added")

# --- 4. Add lakebed plane ---
lakebed_name = "LakeBed"
if lakebed_name not in bpy.data.objects:
    bpy.ops.mesh.primitive_plane_add(size=LAKEBED_SIZE, location=(0, 0, LAKEBED_Z))
    lakebed = bpy.context.active_object
    lakebed.name = lakebed_name

    lakebed_mat = bpy.data.materials.new(name="LakeBedMaterial")
    lakebed_mat.use_nodes = True
    lnt = lakebed_mat.node_tree
    for n in list(lnt.nodes):
        lnt.nodes.remove(n)

    l_bsdf = lnt.nodes.new('ShaderNodeBsdfPrincipled')
    l_bsdf.inputs['Base Color'].default_value = (0.04, 0.03, 0.02, 1.0)
    l_bsdf.inputs['Roughness'].default_value = 0.9
    l_noise = lnt.nodes.new('ShaderNodeTexNoise')
    l_noise.inputs['Scale'].default_value = 8.0
    l_noise.inputs['Detail'].default_value = 6.0
    l_ramp = lnt.nodes.new('ShaderNodeValToRGB')
    while len(l_ramp.color_ramp.elements) > 1:
        l_ramp.color_ramp.elements.remove(l_ramp.color_ramp.elements[-1])
    l_ramp.color_ramp.elements[0].color = (0.03, 0.02, 0.01, 1.0)
    e = l_ramp.color_ramp.elements.new(1.0)
    e.color = (0.08, 0.06, 0.03, 1.0)
    l_output = lnt.nodes.new('ShaderNodeOutputMaterial')

    lnt.links.new(l_noise.outputs['Fac'], l_ramp.inputs['Fac'])
    lnt.links.new(l_ramp.outputs['Color'], l_bsdf.inputs['Base Color'])
    lnt.links.new(l_bsdf.outputs['BSDF'], l_output.inputs['Surface'])
    lakebed.data.materials.append(lakebed_mat)
    print(f"[water_edit] LakeBed created at Z={LAKEBED_Z}m")

# --- 5. Move lakebed to named collection (CRITICAL) ---
lakebed = bpy.data.objects.get(lakebed_name)
if lakebed:
    water_col = bpy.data.collections.get(WATER_COLLECTION_NAME)
    if water_col:
        for col in lakebed.users_collection:
            if col != water_col:
                col.objects.unlink(lakebed)
        if lakebed.name not in water_col.objects:
            water_col.objects.link(lakebed)
        print(f"[water_edit] LakeBed moved to '{WATER_COLLECTION_NAME}' collection")

# --- 6. Re-add Ocean time driver ---
water_plane = bpy.data.objects.get("WaterPlane")
if water_plane:
    ocean_mod = None
    for mod in water_plane.modifiers:
        if mod.type == 'OCEAN':
            ocean_mod = mod
            break
    if ocean_mod:
        if water_plane.animation_data is None:
            water_plane.animation_data_create()
        ad = water_plane.animation_data
        for d in list(ad.drivers):
            if 'time' in d.data_path:
                ad.drivers.remove(d)
        d = ad.drivers.new(f'modifiers["{ocean_mod.name}"].time')
        d.driver.type = 'SCRIPTED'
        d.driver.expression = OCEAN_TIME_EXPR
        print(f"[water_edit] Ocean time driver: {OCEAN_TIME_EXPR}")

# ============================================================
bpy.ops.wm.save_as_mainfile(filepath=WATER_BLEND)
print(f"[water_edit] Saved. DONE.")

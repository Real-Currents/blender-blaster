# World/HDRI Sync Between Blend Files

Procedure for reading World/HDRI settings from a reference .blend and applying them to a module .blend via MCP. Worked example: syncing the sky environment from `Lake_Champlain_detail.blend` (comp file) to `lc_water.blend` (module).

## When to Use

- User asks you to "add the same sky/environment from file A to file B"
- A module .blend has a different World setup than the comp file (e.g. Sky Texture vs HDRI Environment Texture)
- Iterating on lighting: module file needs to match comp file's World settings for standalone previews

## Step 1: Read the Reference File's World Settings (via MCP)

One instance only: open the reference through the running GUI with `wm.open_mainfile` in its own MCP call (after checking `bpy.data.filepath`/`bpy.data.is_dirty`), or link its scene per `references/scene-graph-assembly.md` for a read that never touches the open file.

```python
# inspect_world.py — send as the MCP payload after wm.open_mainfile(reference) in its own call
import bpy, json

scene = bpy.context.scene
world = scene.world
info = {"world_name": world.name if world else None}

if world:
    nt = world.node_tree
    if nt:
        node_info = []
        for n in nt.nodes:
            ni = {"name": n.name, "type": n.bl_idname, "label": n.label}
            if n.bl_idname == "ShaderNodeTexSky":
                for attr in ["sky_type", "sun_direction", "sun_elevation", "sun_rotation",
                             "air_density", "dust_density", "ozone_density", "altitude"]:
                    try: ni[attr] = getattr(n, attr)
                    except: pass
                if "sun_direction" in ni: ni["sun_direction"] = list(ni["sun_direction"])
            elif n.bl_idname == "ShaderNodeBackground":
                ni["color"] = list(n.color)
                # Strength is an INPUT, not an attribute (Blender 5.1)
                for sock in n.inputs:
                    if sock.name == "Strength":
                        ni["strength"] = sock.default_value
            elif n.bl_idname == "ShaderNodeTexEnvironment":
                ni["image"] = n.image.name if n.image else None
                ni["image_filepath"] = n.image.filepath if n.image else None
            elif n.bl_idname == "ShaderNodeMapping":
                # Mapping inputs: [0]=Vector, [1]=Location, [2]=Rotation, [3]=Scale
                for i, sock_name in enumerate(["Vector", "Location", "Rotation", "Scale"]):
                    if i < len(n.inputs):
                        ni[sock_name.lower()] = list(n.inputs[i].default_value)
            node_info.append(ni)
        info["nodes"] = node_info
        
        link_info = []
        for l in nt.links:
            link_info.append({"from": l.from_node.name, "from_socket": l.from_socket.name,
                            "to": l.to_node.name, "to_socket": l.to_socket.name})
        info["links"] = link_info

# Lights
lights = []
for obj in scene.objects:
    if obj.type == 'LIGHT':
        ld = obj.data
        l = {"name": obj.name, "type": ld.type, "energy": ld.energy,
             "color": list(ld.color), "location": list(obj.location),
             "rotation_euler": list(obj.rotation_euler)}
        if ld.type == 'SUN': l["angle"] = ld.angle
        elif ld.type == 'AREA': l["size"] = ld.size
        lights.append(l)
info["lights"] = lights

# View settings
info["view_transform"] = scene.view_settings.view_transform
info["look"] = scene.view_settings.look
info["exposure"] = scene.view_settings.exposure
info["gamma"] = scene.view_settings.gamma
info["cycles_film_exposure"] = scene.cycles.film_exposure if scene.render.engine == 'CYCLES' else None
info["film_transparent"] = scene.render.film_transparent

print(json.dumps(info, indent=2))
```

## Step 2: Apply via MCP execute_blender_code

Once you know the reference World setup, apply it to the target file (which must be open in Blender with MCP connected):

```python
import bpy

scene = bpy.context.scene
world = scene.world
nt = world.node_tree

# Remove nodes that don't exist in the reference (e.g. Sky Texture)
sky_node = nt.nodes.get("Sky Texture")
if sky_node:
    nt.nodes.remove(sky_node)

# Add Texture Coordinate node
tex_coord = nt.nodes.new("ShaderNodeTexCoord")
tex_coord.name = "Texture Coordinate"
tex_coord.location = (-600, 0)

# Add Mapping node
mapping = nt.nodes.new("ShaderNodeMapping")
mapping.name = "Mapping"
mapping.location = (-400, 0)
# Set Scale Z from reference (e.g. 2.0944)
mapping.inputs[3].default_value = (1.0, 1.0, 2.094399929046631)

# Add Environment Texture node
env_tex = nt.nodes.new("ShaderNodeTexEnvironment")
env_tex.name = "Environment Texture"
env_tex.location = (-200, 0)

# Load the HDRI image
hdri_path = "/path/to/reference/hdri_file.hdr"
try:
    img = bpy.data.images.load(hdri_path)
    env_tex.image = img
except Exception as e:
    print(f"Failed to load HDRI: {e}")

# Get existing Background node and set properties
bg_node = nt.nodes.get("Background")
if bg_node:
    bg_node.color = (0.608, 0.608, 0.608)  # from reference
    for sock in bg_node.inputs:
        if sock.name == "Strength":
            sock.default_value = 1.0  # from reference

# Connect the node chain
nt.links.new(tex_coord.outputs["Generated"], mapping.inputs["Vector"])
nt.links.new(mapping.outputs["Vector"], env_tex.inputs["Vector"])
nt.links.new(env_tex.outputs["Color"], bg_node.inputs["Color"])

# Update Sun light to match reference
sun = scene.objects.get("Sun")
if sun:
    sun.data.energy = 2.5  # from reference
    sun.rotation_euler = (0.9599310755729675, 0.0, 3.83972430229187)
    sun.data.angle = 0.13962633907794952

# Set exposure to match reference
scene.view_settings.exposure = 0.20000000298023224
```

## Worked Example: Lake Champlain (2026-07-06)

**Reference (Lake_Champlain_detail.blend):**
- World: "LakeChamplainSky" with HDRI `kloofendal_puresky_4k.hdr`
- Node chain: TexCoord.Generated → Mapping(Vector, Scale Z=2.0944) → Environment Texture → Background(color 0.608 gray, strength 1.0) → World Output
- Sun: energy 2.5, rotation (0.96, 0, 3.84), angle 0.1396
- View: AgX, AgX - Punchy, exposure 0.2

**Target (lc_water.blend) before sync:**
- World: "W" with Nishita Sky Texture (no HDRI)
- Sun: energy 3.0, rotation (0.873, 0, 3.665), angle 0.009
- Exposure: 0.0

**After sync:** Sky Texture node removed, HDRI loaded, node chain connected, Sun and exposure updated to match comp file. All changes applied live via MCP to the open Blender session.

**CRITICAL — Save immediately after applying changes.** The user has explicitly stated "ALWAYS save changes to the scene." Call `bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)` right after the World/HDRI sync — do not wait, do not ask.

**CRITICAL — Do not use `render_viewport_to_path` for camera-perspective renders.** After syncing the HDRI, the user asked for a single-frame render from the camera position. Using `mcp_blender_render_viewport_to_path` produced a viewport screenshot (flat white plane from viewport angle) instead of a camera render with wave displacement. Use `bpy.ops.render.render(write_still=True)` inside `mcp_blender_execute_blender_code` for camera-based renders. Also set `scene.frame_set(15)` (or any non-zero frame) so the Ocean modifier has actual displacement — at frame 1 the time value is only 0.033 and the surface is nearly flat.

## Blender 5.1 API Pitfalls (3 failed attempts in one session)

1. `ShaderNodeBackground.strength` → NOT an attribute. Use `node.inputs['Strength'].default_value`
2. `ShaderNodeMapping.rotation` → NOT an attribute. Use `node.inputs['Rotation'].default_value` or `node.inputs[2].default_value`
3. `ShaderNodeMapping` inputs indexed: `[0]=Vector, [1]=Location, [2]=Rotation, [3]=Scale`
4. `World.use_nodes` → deprecated (Blender 6.0). Check `world.node_tree` instead

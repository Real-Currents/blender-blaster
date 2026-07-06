---
name: blender-blast-compose
description: "Link module .blend collections into a composition file via collection-instance Empties. Manages the preservation invariant — never touches user-tuned comp-side transforms."
version: 1.0.0
---
Link a module collection into the composition `.blend` for world `$0`.

## Preservation Invariant (CRITICAL)

Comp-side instance Empty transforms are user-tuned. Module rebuilds must NEVER change them. Only the mesh data inside the linked module file changes — the comp-side instance Empty stays untouched.

**This also applies to object transforms inside module/detail .blend files.** The user may have objects (e.g. `lc_water`) positioned perfectly in a detail file like `Lake_Champlain_detail.blend`. Do NOT change X/Y/Z location, rotation, or scale of objects the user has tuned — only modify material/shader settings. If you need to adjust a material, connect/disconnect nodes, or change shader parameters, do so without touching `obj.location`, `obj.rotation_euler`, or `obj.scale`.

Before any compose operation, record current comp-side transforms:

```python
code = """
import bpy
for ob in bpy.data.objects:
    if ob.library is None:  # local only
        loc = ob.location; rot = ob.rotation_euler; s = ob.scale
        print(f"{ob.name}: loc={tuple(round(v,3) for v in loc)} "
              f"rot=({round(rot.x*57.3,1)},{round(rot.y*57.3,1)},{round(rot.z*57.3,1)}) "
              f"scale={tuple(round(v,3) for v in s)}")
"""
```

Save these as the baseline before proceeding. If they change, something went wrong.

## Linking a Module Collection

```python
code = """
import bpy

mod_path = "<module_blend_path>"
coll_name = "<collection_name>"   # e.g. "lc_terrain"
inst_name = "<instance_name>"     # e.g. "lc_terrain_instance"

# Link collection from module
with bpy.data.libraries.load(mod_path, link=True) as (data_from, data_to):
    if coll_name in data_from.collections:
        data_to.collections = [coll_name]
    else:
        raise RuntimeError(f"Collection '{coll_name}' not found in {mod_path}")

linked_coll = bpy.data.collections[coll_name]

# Check if instance already exists (re-link = refresh, preserve transform)
existing = bpy.data.objects.get(inst_name)
if existing is None:
    # First time: create instance Empty
    empty = bpy.data.objects.new(inst_name, None)
    empty.instance_type = 'COLLECTION'
    empty.instance_collection = linked_coll
    bpy.context.scene.collection.objects.link(empty)
    print(f"Created instance '{inst_name}' -> '{coll_name}'")
else:
    # Re-link: update collection reference, preserve transform
    existing.instance_collection = linked_coll
    print(f"Updated instance '{inst_name}' -> '{coll_name}' (transform preserved)")
"""
```

## Module Refresh (after module rebuild)

When a module `.blend` is saved with updated mesh data, the composition file auto-refreshes on next open. To force refresh without closing:

```python
code = """
import bpy

# Reload all linked libraries
for lib in bpy.data.libraries:
    lib.reload()
print("Libraries reloaded")
"""
```

## Standard Module Structure for `$0`

| Module blend | Collection | Comp instance |
|---|---|---|
| `lc_terrain.blend` | `lc_terrain` | `lc_terrain_instance` |
| `lc_water.blend` | `lc_water` | `lc_water_instance` |
| `lc_foreground.blend` | `lc_foreground` | `lc_foreground_instance` |

## Adding Duplicate Instances (e.g. multiple tree clusters)

To add more instances of the same linked collection at different positions (e.g. multiple DeadTrees clusters along a shoreline), create new Empties that reference the same already-linked collection. No need to re-link from the library — just point a new Empty at the existing collection:

```python
import bpy

fg_col = bpy.data.collections['lc_foreground']  # already linked

new_instances = [
    {"name": "lc_foreground_midground_L",  "location": (4.0, -22.0, -1.2),  "rotation_z": 1.2, "scale": 0.85},
    {"name": "lc_foreground_midground_R",  "location": (16.0, -23.5, -1.0), "rotation_z": 0.5, "scale": 0.75},
    {"name": "lc_foreground_background_R", "location": (22.0, -20.0, -1.5), "rotation_z": 0.3, "scale": 0.55},
]

for spec in new_instances:
    if spec['name'] in bpy.data.objects:
        obj = bpy.data.objects[spec['name']]
    else:
        obj = bpy.data.objects.new(spec['name'], None)
        bpy.context.scene.collection.objects.link(obj)
    obj.instance_collection = fg_col
    obj.instance_type = 'COLLECTION'
    obj.location = spec['location']
    obj.rotation_euler = (0, 0, spec['rotation_z'])
    obj.scale = (spec['scale'], spec['scale'], spec['scale'])
```

**Note:** Collection instances bring ALL objects in the collection (e.g. DeadTrees + Dock + Logs). If you need only specific objects, either create separate collections per object type in the module, or hide unwanted objects per-instance (not supported for linked collections — would need linked object duplicates instead).

Vary scale and rotation per instance for natural appearance. Smaller scale = further from camera (forced perspective).

## Switching the Open File in a Running Blender Instance

When the user asks you to open a different .blend in the already-running Blender (e.g. switch from `Lake_Champlain.blend` to `Lake_Champlain_detail.blend`), use `bpy.ops.wm.open_mainfile()` via MCP:

```python
bpy.ops.wm.open_mainfile(filepath="/path/to/Lake_Champlain_detail.blend")
```

Linked libraries reload automatically on open. No need to call `lib.reload()` separately after `open_mainfile`.

## Notes

- When linking, Blender imports the library in read-only mode — never call `bpy.ops.wm.save_mainfile` inside a `with bpy.data.libraries.load(..., link=True)` block
- `wm.open_mainfile` auto-refreshes all linked libraries — FarTerrain and NearShore both pull from `lc_terrain.blend` and update on comp file open
- See `.claude/rules/blender.md §6,7` for modular library and preservation rules
- **Collection membership in modules:** Objects in a module's Scene Collection do NOT link through to the comp file. Only objects in the *named collection* (e.g. `lc_water`) appear. When adding new objects to a module, always move them to the named collection (see `blender-blast-water` skill for the pattern).

---
name: blender-blast-compose
description: Link module .blend collections into a composition file via collection-instance Empties. Manages the preservation invariant — never touches user-tuned comp-side transforms.
argument-hint: [world-name] [--comp-blend PATH] [--module-blend PATH] [--collection NAME] [--instance-name NAME]
allowed-tools: Read Write Glob Bash(ls *)
context: fork
agent: blender-blast-compose
---

Link a module collection into the composition `.blend` for world `$0`.

## Preservation Invariant (CRITICAL)

Comp-side instance Empty transforms are user-tuned. Module rebuilds must NEVER change them. Only the mesh data inside the linked module file changes — the comp-side instance Empty stays untouched.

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

## Notes

- When linking, Blender imports the library in read-only mode — never call `bpy.ops.wm.save_mainfile` inside a `with bpy.data.libraries.load(..., link=True)` block
- `wm.open_mainfile` auto-refreshes all linked libraries — FarTerrain and NearShore both pull from `lc_terrain.blend` and update on comp file open
- See `.claude/rules/blender.md §6,7` for modular library and preservation rules

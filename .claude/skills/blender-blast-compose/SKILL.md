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

## Make-Local and the Orphan Trap (learned on Lake Champlain, 2026-11-15)

**A linked scene can't be overridden.** If the comp's scene itself comes from a library (`scene.library` is set), every library-override route fails for the objects in it. `override_create` returns None, `make_override_library` fails its poll, and the outliner reports "one of its parents is not overridable". The only in-file route is make-local of the objects and materials you must edit, which breaks the live link. That's the owner's decision; ask first.

**Make-local of a module collection leaves an orphan.** It creates a LOCAL copy of the collection, but the collection-instance Empty still instances the LINKED collection. Edits to the local copy never render. On Lake Champlain a water tint went to the local `lc_water` while `lc_water_instance` kept rendering `modules/lc_water.blend`, and the render came out pixel-identical.

Check which data actually renders before editing it:

```python
code = """
import bpy
sc = bpy.context.scene
for ob in sc.objects:
    if ob.instance_type == 'COLLECTION' and ob.instance_collection:
        ic = ob.instance_collection
        print(ob.name, 'empty lib=', ob.library and ob.library.filepath,
              '-> collection', ic.name, 'lib=', ic.library and ic.library.filepath)
for c in bpy.data.collections:
    if c.library is None and not c.users_scene and c.users <= 1:
        print('possible orphan collection:', c.name, 'users', c.users)
"""
```

To make a local edit render, the rendered path must reach the local data: a LOCAL instance Empty pointing at the LOCAL collection, with the same transform as the linked one (copy `matrix_world` exactly; preservation invariant §7). Then hide the linked instance from render. Prove the edit is live with a render diff (mean |diff| > 0) before you measure it.

### The working route around the orphan trap (measured, iteration 9, 2026-11-16)

Used three times on Lake Champlain (foreground, terrain, water), changing only the deliverable scene:

1. `loc = linked_collection.copy()` gives a LOCAL collection that holds the same linked objects. Unlinking an object from `loc` removes it from this scene only. Removing the misplaced `DeadTrees` this way raised integration from 0.537 to 0.672, the largest single gain.
2. For objects whose material or modifier you must edit, use `oc = obj.copy()`. That gives a local object sharing the linked mesh (no memory cost, even at 9.2M polys); modifiers AND drivers are copied. Then set `oc.material_slots[i].link = 'OBJECT'` and `oc.material_slots[i].material = mat.copy()`.
3. Create a new local Empty with `instance_type = 'COLLECTION'` and `instance_collection = loc`, and copy `matrix_world` from the linked Empty (verified delta 0).
4. `scene.collection.objects.unlink(linked_empty)`. Unlinking a linked object from a LOCAL scene collection persists across reopen. Note that `hide_render` on a linked object does NOT persist: the repair session saw it revert on reopen. Prefer unlinking over the "hide the linked instance" advice above.
5. Render once before editing anything. The swap must be pixel-identical (mean |diff| 0.0 for both the terrain and water swaps).

Watch for:
- **Name collisions.** `bpy.data.objects['lc_water_instance']` resolved to `seq000_first_descent`'s local empty, not the deliverable scene's linked one. Iterate `scene.collection.objects` and check `.library`.
- **Consequences to report to the owner.** Mesh data still follows the module file; material, modifier and position changes no longer do. When the last linked empties are replaced, the comp stops linking that library at all (`Lake_Champlain.blend` dropped out of `bpy.data.libraries`).

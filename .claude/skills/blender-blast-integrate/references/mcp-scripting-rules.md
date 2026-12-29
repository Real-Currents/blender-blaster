# Blender MCP scripting rules

These rules merge the former umbrella and VR180-render versions and add the EdgeBench checkpoints.

## One connected GUI instance

Use the running GUI Blender's MCP add-on on port 9876. Never launch a headless/background Blender, a second port, or a replacement GUI. Never kill/restart John's instance. If the connection is refused, ask John to start it.

A listener on port 9876 does not prove Blender is responsive: the port can remain open while the GUI is blocked by a render. Wait and retry; do not stand up another process.

## Required visible wrapper on every execution

Every `mcp__blender__execute_blender_code` payload must first be written to the named `mcp_script` text block and shown in the Scripting workspace. Only then execute it.

```python
import bpy

code = """
# The actual payload — this is what John sees.
import bpy
result = {
    'file': bpy.data.filepath,
    'scene': bpy.context.scene.name,
}
"""

name = 'mcp_script'
if name in bpy.data.texts:
    bpy.data.texts[name].clear()
else:
    bpy.data.texts.new(name)
bpy.data.texts[name].write(code)

for workspace in bpy.data.workspaces:
    if workspace.name == 'Scripting':
        for screen in workspace.screens:
            for area in screen.areas:
                if area.type == 'TEXT_EDITOR':
                    area.spaces.active.text = bpy.data.texts[name]

namespace = {}
exec(compile(code, name, 'exec'), namespace)
result = namespace.get('result')
```

Do not execute a bare script. Do not rely on the add-on to update the editor automatically.

## Disk-backed reproducibility

Save non-trivial payloads as descriptive `.py` files in the project's work/iteration directory before execution. The visible text block shows the latest payload; the files preserve the sequence of attempts. Prefer idempotent scripts that replace only their own named objects/materials and can be rerun after a partial failure.

For a multi-step iteration, record:

- source/start md5 and backup path;
- script names and parameters;
- output render directories;
- scores and guards;
- final saved md5, or explicitly **not saved**.

## Before opening or resetting a file

1. Read `bpy.data.filepath`, `bpy.context.scene.name` and `bpy.data.is_dirty`.
2. Preserve unsaved work; never discard John's edits.
3. Give `bpy.ops.wm.open_mainfile(...)` its own MCP call. It blocks until complete.
4. Make subsequent operations a separate call.
5. Do not use factory reset to escape a bad state. The sandbox may block it, and it can destroy the working session.

## Saving discipline

- Back up before the first edit.
- Do **not** autosave every experiment. Save only accepted, measured, guarded states.
- Order: edit → prove live by render diff → score spread frames → guards → save → reopen in a separate call → verify → record md5.
- A rejected round must be reversible by its own idempotent installer or by reloading a checkpoint when only your own edits are present.
- `is_dirty` is not a complete edit ledger; some scripted changes leave it false.

## Rendering through MCP

- Render to file with `bpy.ops.render.render(write_still=True)`, never by switching the viewport to RENDERED.
- Do not issue another Blender call while the instance is rendering; wait for completion.
- Chunk sequences and resume from valid files on disk. Keep each call within a measured time budget.
- Snapshot and restore every temporary render setting in `finally:`: output path, resolution/percentage, border, multiview/views, film transparency, colour mode, hidden objects, material overrides, frame and persistent-data setting.
- Probe renders should not leave temporary meshes/materials/images behind. After temporary-datablock probe passes, reopening the checkpoint before further rendering has avoided a native render crash.
- Verify the saved file and the reopened scene, not just the live session.

## Linked-module and orphan rules

- `bpy.data.objects['Name']` can resolve to a local orphan that is not rendered. Walk the scene and collection instances to find the live object.
- Making a linked collection local does not reroute an existing linked instance Empty. Point a local instance at the local collection, or edit the module only when that boundary allows it.
- `bpy.data.libraries.load(path)` without `link=True` is the read-only inspection route.
- Link newly created objects explicitly into the intended asset collection; creation operators otherwise put them in the active collection.
- Prove every edit to linked/instanced content with a nonzero render diff.

## Version-sensitive API discovery

Inspect the running Blender's RNA instead of guessing names across versions.

```python
result = {
    'version': bpy.app.version_string,
    'camera_polynomial_props': [
        p.identifier for p in cam.data.bl_rna.properties
        if 'polynomial' in p.identifier or 'panorama' in p.identifier
    ],
    'sky_types': [
        e.identifier for e in sky.bl_rna.properties['sky_type'].enum_items
    ],
}
```

Verified changes:

- Blender 5.2+: fisheye coefficients are `cam.data.fisheye_polynomial_k0` … `k4`; older `cam.data.cycles.panorama_k` examples are stale.
- Sky `NISHITA` was replaced by names including `MULTIPLE_SCATTERING`; `dust_density` became `aerosol_density`.
- Slotted Actions removed the old `action.fcurves` route. Set new-key interpolation through preferences before keyframing, then restore it, or inspect the current Action API.
- Use `os.path.exists`, not nonexistent `bpy.path.exists`.
- Use `node_tree.links.new(from_socket, to_socket)`, not `some_socket.links.new(...)`.
- Ocean uses `wave_scale_min`; spectrum enum names must be read from the current API.
- Drivers live on the owning datablock/node tree's `animation_data.drivers`; find them by `path_from_id('default_value')`.

## Error handling

Unexpected output is a stop-and-inspect event. Read the actual payload and live state, identify the cause, and discuss the workaround when it changes the plan. Do not repeatedly rerun variants or switch to a headless process to make the error go away.

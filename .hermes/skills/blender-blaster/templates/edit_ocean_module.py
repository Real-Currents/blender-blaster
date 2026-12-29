#!/usr/bin/env python3
"""Template: edit a linked module .blend via MCP in the running GUI Blender.

Used when a comp-file linked module (e.g. lc_water.blend) needs parameter
changes that can't be applied from the comp-side MCP session due to the
Linked-Module Orphan Trap (blender-rules.md §15).

Usage (one instance — never `blender -b`):
    Send this whole file as the MCP payload AFTER `wm.open_mainfile(module)`
    has run in its own MCP call, or wrap this file's content in a payload that
    performs the open first. Afterwards reopen the comp file so linked
    libraries refresh.

Replace MODULE_PATH, object name, and the edit logic as needed.
"""
import bpy

MODULE_PATH = "/path/to/module.blend"

bpy.ops.wm.open_mainfile(filepath=MODULE_PATH)

# --- Find the target object ---
target = None
for obj in bpy.data.objects:
    if "TARGET_NAME" in obj.name:
        target = obj
        break

if not target:
    raise RuntimeError("Target object not found")

# --- Edit the target ---
# Example: Ocean modifier parameter changes
ocean = None
for mod in target.modifiers:
    if mod.type == 'OCEAN':
        ocean = mod
        break

if ocean:
    # spatial_size: increase for larger domain, more wave components
    ocean.spatial_size = 150
    # repeat_x/y: set to 1 to eliminate tiling
    ocean.repeat_x = 1
    ocean.repeat_y = 1

# --- Fix time driver to match scene fps ---
# The Ocean time driver divisor MUST match the comp file's scene fps.
# A driver "frame / 24.0" in a 30fps scene runs the sim 1.25x too fast.
# Read the fps from the module's own scene; if the module doesn't have
# the comp's fps, hardcode it instead.
scene_fps = bpy.context.scene.render.fps
if target.animation_data and target.animation_data.drivers:
    for fc in target.animation_data.drivers:
        if "Ocean" in fc.data_path and "time" in fc.data_path:
            old_expr = fc.driver.expression
            fc.driver.expression = f"frame / {scene_fps}.0"
            print(f"Driver: '{old_expr}' -> '{fc.driver.expression}'")

bpy.ops.wm.save_mainfile()
print(f"Module saved: {MODULE_PATH}")

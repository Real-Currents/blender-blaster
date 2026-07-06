---
name: blender-blast-monitor
description: "Real-time monitoring of user actions in a running Blender instance via the Action Monitor addon. Logs transforms, selections, mode changes, renders, saves, undo/redo to a JSONL file that the agent can read at any time."
version: 1.0.0
---

Monitor user actions in a running Blender instance in real time.

## Overview

The Action Monitor is a Blender addon installed at `~/.config/blender/5.1/scripts/addons/action_monitor.py`. It registers persistent handlers for depsgraph updates, undo/redo, save, render, frame change, animation playback, and bake events. All actions are logged to `/tmp/blender_action_log.jsonl` as JSON Lines.

A companion script at `~/.hermes/scripts/read_blender_log.py` reads and formats the log.

## What It Captures

- **Transform changes** (location, rotation, scale) — with before/after values per object
- **Selection changes** — which objects were added/removed from selection
- **Active object changes** — which object is currently active
- **Mode changes** — OBJECT/EDIT/SCULPT/etc
- **Render events** — start, complete, write, cancel (with engine, resolution, filepath)
- **Frame changes** — during playback or scrubbing
- **Animation playback** — start/stop
- **File save/load** — filepath
- **Undo/redo**
- **Blend import** (linking/appending)
- **Bake events** — start/complete
- **Viewport state** (polled every 2s) — shading type, color type, xray mode

## Registering the Monitor

If the addon is not yet running in the connected Blender instance:

```python
import bpy, sys, importlib
sys.path.insert(0, "/home/revlin/.config/blender/5.1/scripts/addons")
import action_monitor
importlib.reload(action_monitor)
try: action_monitor.unregister()
except: pass
action_monitor.register()
# Initialize state tracking (needed when registering from MCP, not via addon_enable)
action_monitor._prev_state = action_monitor._snapshot_all_objects()
action_monitor._prev_selection = {obj.name for obj in bpy.data.objects if obj.select_get()}
action_monitor._prev_mode = bpy.context.object.mode if bpy.context.object else None
action_monitor._prev_active = bpy.context.active_object.name if bpy.context.active_object else None
action_monitor._prev_frame = bpy.context.scene.frame_current if bpy.context.scene else None
```

To enable the addon permanently (persists across Blender restarts):
```python
bpy.ops.preferences.addon_enable(module="action_monitor")
```
Note: `addon_enable` may fail with `_RestrictData` error if called from MCP during file load. The direct `register()` call above works regardless.

## Reading the Log

```bash
# Last 20 entries (default)
python3 ~/.hermes/scripts/read_blender_log.py

# Last 50 entries
python3 ~/.hermes/scripts/read_blender_log.py --tail 50

# Entries from last 60 seconds
python3 ~/.hermes/scripts/read_blender_log.py --since 60

# Follow mode (tail -f)
python3 ~/.hermes/scripts/read_blender_log.py --follow

# Clear the log
python3 ~/.hermes/scripts/read_blender_log.py --clear
```

From within the agent, use `terminal` to run the read script, or read the JSONL file directly with `read_file`.

## Monitoring Workflow

1. **Before user starts working:** Clear the log so you have a clean baseline
   ```bash
   python3 ~/.hermes/scripts/read_blender_log.py --clear
   ```

2. **While user works in Blender:** Periodically check the log
   ```bash
   python3 ~/.hermes/scripts/read_blender_log.py --since 30
   ```
   This shows everything the user did in the last 30 seconds.

3. **After user says "done" or asks for help:** Read the full session
   ```bash
   python3 ~/.hermes/scripts/read_blender_log.py --tail 100
   ```

4. **Reconstruct what happened:** Each entry has timestamp, event type, object name, and before/after values. You can replay the user's actions to understand their intent.

## Log Entry Format

```json
{
  "ts": 1783216475.247,
  "ts_iso": "2026-07-04T21:54:35",
  "event": "transform_change",
  "file": "/path/to/file.blend",
  "scene": "LakeChamplain3D",
  "frame": 0,
  "data": {
    "objects": [{
      "object": "Sun",
      "type": "LIGHT",
      "changes": {
        "location": {"from": [10.0, -10.0, 100.0], "to": [10.0, -10.0, 100.5]}
      }
    }]
  }
}
```

## Render Preview Timer

When rendering animation sequences via MCP, register a timer that polls the render output directory and displays the latest frame in the Rendering workspace's Image Editor. This lets the user watch each frame appear as it renders, even when the MCP call is blocking the connection.

```python
import bpy, os, glob

RENDER_DIR = "/path/to/render/output"
_latest_frame = -1

def _show_latest_render():
    global _latest_frame
    files = glob.glob(os.path.join(RENDER_DIR, "frame_*.png"))
    if not files:
        return 2.0
    
    def extract_num(path):
        fname = os.path.basename(path)
        try:
            return int(fname.replace("frame_", "").split("_")[0])
        except:
            return -1
    
    latest_num = max(extract_num(f) for f in files)
    if latest_num <= _latest_frame:
        return 2.0
    
    latest_l = os.path.join(RENDER_DIR, f"frame_{latest_num:04d}_L.png")
    if not os.path.exists(latest_l):
        latest_l = os.path.join(RENDER_DIR, f"frame_{latest_num:04d}.png")
    if not os.path.exists(latest_l):
        return 2.0
    
    img_name = f"render_preview_{latest_num:04d}"
    if img_name in bpy.data.images:
        img = bpy.data.images[img_name]
        img.reload()
    else:
        for name in list(bpy.data.images.keys()):
            if name.startswith("render_preview_"):
                bpy.data.images.remove(bpy.data.images[name])
        img = bpy.data.images.load(latest_l, check_existing=False)
        img.name = img_name
    
    _latest_frame = latest_num
    
    try:
        rendering_ws = bpy.data.workspaces.get("Rendering")
        if rendering_ws and bpy.context.window.workspace != rendering_ws:
            bpy.context.window.workspace = rendering_ws
    except:
        pass
    
    for area in bpy.context.screen.areas:
        if area.type == 'IMAGE_EDITOR':
            area.spaces.active.image = img
            try:
                bpy.ops.image.view_all({'area': area})
            except:
                pass
            break
    
    return 2.0

if not bpy.app.timers.is_registered(_show_latest_render):
    bpy.app.timers.register(_show_latest_render, persistent=True)
```

Key design points:
- Polls every 2 seconds (lightweight)
- Cleans up old preview images to save VRAM
- Works for both MCP-triggered renders and any external renders writing to the watched directory
- `persistent=True` survives file loads
- Updates `RENDER_DIR` to match your scene's output filepath

## Use Cases

- **Record manual positioning:** User manually positions an object (e.g., lc_water) — read the log to capture the exact transform values they set, then record them in the skill or memory.
- **Reproduce user actions:** User does something in the GUI that produces a result — read the log to understand the sequence of operations.
- **Audit changes:** After a work session, review the full log to see every object that was moved, selected, or modified.
- **Skill authoring:** Watch a user perform a workflow, then codify it as a repeatable skill.

## Pitfalls

- The `depsgraph_update_post` handler fires very frequently. Transform changes are diffed against the previous state to avoid spam — only actual value changes are logged.
- The addon must be re-registered after a Blender restart if it wasn't enabled via `addon_enable`. The `@persistent` decorator on handlers ensures they survive file loads, but not Blender restarts (unless the addon is enabled in preferences).
- The `_periodic_check` timer polls every 2 seconds for viewport/tool changes that handlers don't catch. This is lightweight but does run continuously.
- If the log file grows large, clear it with `--clear` between sessions.

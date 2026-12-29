"""
Render the next 5-frame chunk via MCP. Called by the cron job; writes state after each chunk.
Must be run as a Python script inside Blender via mcp_blender_execute_blender_code, not cron directly.
This file exists as a reference for the cron prompt; actual execution is through the LLM agent.
"""
import bpy
import os
import json

STATE = "/home/revlin/Projects/Currents/webxr-champlain-portal/public/assets/renders/render_batch_state.json"
DONE = "/tmp/ocean_modifier_render_done"

code_str = '''import bpy
import os
import json
import glob
import subprocess

STATE = "/home/revlin/Projects/Currents/webxr-champlain-portal/public/assets/renders/render_batch_state.json"
DONE = "/tmp/ocean_modifier_render_done"

with open(STATE) as f:
    state = json.load(f)

if os.path.exists(DONE) or state.get("status") == "done":
    print(json.dumps({"status": "done", "next_chunk": None}, indent=2))
    raise SystemExit

render_dir = state["render_dir"]
prefix = state["render_prefix"]
total = state["total_frames"]
chunk = state["chunk_size"]

existing = sorted([
    int(f.replace(prefix, "").replace(".png", ""))
    for f in glob.glob(os.path.join(render_dir, f"{prefix}*.png"))
])
last = existing[-1] if existing else -1
start = last + 1

if start >= total:
    state["status"] = "done"
    with open(STATE, "w") as f:
        json.dump(state, f, indent=2)
    open(DONE, "w").close()
    print(json.dumps({"status": "done", "message": "All frames rendered"}, indent=2))
    raise SystemExit

end = min(start + chunk - 1, total - 1)

sc = bpy.context.scene
rd = sc.render
sc.frame_start = start
sc.frame_end = end
rd.filepath = os.path.join(render_dir, f"{prefix}####")
rd.use_file_extension = True
rd.image_settings.file_format = 'PNG'
rd.use_multiview = True
rd.views_format = 'STEREO_3D'
rd.image_settings.views_format = 'STEREO_3D'
rd.image_settings.stereo_3d_format.display_mode = 'SIDEBYSIDE'

bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
print(f"Rendering chunk {start}-{end}", flush=True)
bpy.ops.render.render(animation=True)

# Verify files
rendered = sorted([
    int(f.replace(prefix, "").replace(".png", ""))
    for f in glob.glob(os.path.join(render_dir, f"{prefix}*.png"))
])
expected = list(range(start, end + 1))
missing = [f for f in expected if f not in rendered]

old_pct = (start / total) * 100
new_pct = ((end + 1) / total) * 100
milestones = [50, 75, 90]
for m in milestones:
    if old_pct < m <= new_pct:
        try:
            subprocess.run([
                "hermes", "send", "--to", state.get("discord_target", "discord:#general"),
                f"Ocean modifier render progress: {end + 1}/{total} frames ({round(new_pct, 1)}%)."
            ], check=True)
        except Exception as e:
            print(f"Discord notify failed: {e}")

print(json.dumps({
    "status": "rendering" if missing else "ok",
    "chunk": [start, end],
    "rendered_count": len(rendered),
    "missing": missing,
    "pct": round(new_pct, 1)
}, indent=2))
'''

if "mcp_script" not in bpy.data.texts:
    bpy.data.texts.new("mcp_script")
bpy.data.texts["mcp_script"].from_string(code_str)

exec(code_str)

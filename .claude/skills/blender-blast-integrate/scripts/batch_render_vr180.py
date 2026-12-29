"""
Render an animation in small chunks from a background Blender process.
Resumes from render_batch_state.json in the renders parent directory.
"""
import bpy
import json
import os
import sys

CHUNK_SIZE = 5
STATE_PATH = "/home/revlin/Projects/Currents/webxr-champlain-portal/public/assets/renders/render_batch_state.json"

scene = bpy.context.scene
rd = scene.render
start = scene.frame_start
end = scene.frame_end
output_dir = os.path.dirname(bpy.path.abspath(rd.filepath))
os.makedirs(output_dir, exist_ok=True)

# Load or create state
state = {"last_rendered": start - 1, "target_end": end, "chunk_size": CHUNK_SIZE}
if os.path.exists(STATE_PATH):
    try:
        with open(STATE_PATH, "r") as f:
            loaded = json.load(f)
            state.update(loaded)
            print(f"Resumed from state: {state}")
    except Exception as e:
        print(f"Could not load state file, starting fresh: {e}")

state["target_end"] = end
state["chunk_size"] = CHUNK_SIZE

last_rendered = state.get("last_rendered", start - 1)
if last_rendered < start - 1:
    last_rendered = start - 1

total_frames = end - start + 1
frame = last_rendered + 1

while frame <= end:
    chunk_end = min(frame + CHUNK_SIZE - 1, end)
    print(f"Rendering frames {frame}..{chunk_end}", flush=True)
    for f in range(frame, chunk_end + 1):
        scene.frame_set(f)
        # Temporarily set filepath to a unique per-frame path.
        # Multiview stereo will append view names as configured.
        original_filepath = rd.filepath
        frame_path = os.path.join(output_dir, f"ocean_modifier_{f:04d}")
        rd.filepath = frame_path
        bpy.ops.render.render(write_still=True)
        rd.filepath = original_filepath
        print(f"Rendered frame {f}", flush=True)
        last_rendered = f
        state["last_rendered"] = last_rendered
        with open(STATE_PATH, "w") as fh:
            json.dump(state, fh, indent=2)

    completed = last_rendered - start + 1
    percent = completed / total_frames * 100
    print(f"PROGRESS: {percent:.1f}% ({completed}/{total_frames} frames)", flush=True)

    frame = chunk_end + 1

print("Batch render complete", flush=True)

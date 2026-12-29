import json
import os
import glob

STATE = "/home/revlin/Projects/Currents/webxr-champlain-portal/public/assets/renders/render_batch_state.json"
DONE = "/tmp/ocean_modifier_render_done"

with open(STATE) as f:
    state = json.load(f)

render_dir = state["render_dir"]
prefix = state["render_prefix"]
total = state["total_frames"]
chunk = state["chunk_size"]

# Done?
if os.path.exists(DONE) or state.get("status") == "done":
    print(json.dumps({"status": "done", "next_chunk": None}))
    raise SystemExit

# Find max frame on disk
existing = sorted([
    int(f.replace(prefix, "").replace(".png", ""))
    for f in glob.glob(os.path.join(render_dir, f"{prefix}*.png"))
])
last = existing[-1] if existing else -1
next_start = last + 1

# Cap
end = min(next_start + chunk - 1, total - 1)

print(json.dumps({
    "status": "rendering",
    "last_on_disk": last,
    "next_chunk": [next_start, end],
    "pct": round(next_start / total * 100, 1)
}, indent=2))

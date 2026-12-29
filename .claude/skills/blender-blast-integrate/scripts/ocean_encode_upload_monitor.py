#!/usr/bin/env python3
"""Poll for render completion, then encode and upload the ocean modifier video."""
import json
import os
import subprocess
import sys
import time

STATE = "/home/revlin/Projects/Currents/webxr-champlain-portal/public/assets/renders/render_batch_state.json"
DONE = "/tmp/ocean_modifier_render_done"
OUT = "/home/revlin/Projects/Currents/webxr-champlain-portal/public/assets/renders/ocean_modifier_sequence.mp4"
RENDER_DIR = "/home/revlin/Projects/Currents/webxr-champlain-portal/public/assets/renders/Ocean_modifier_VR_180_fisheye"
PREFIX = "ocean_modifier_"
TOTAL = 451


def send(msg):
    subprocess.run(["hermes", "send", "--to", "discord:#general", msg], check=True)


def main():
    send("Ocean modifier encode/upload monitor started. Waiting for render completion.")

    while True:
        if os.path.exists(DONE):
            break
        if os.path.exists(STATE):
            try:
                with open(STATE) as f:
                    status = json.load(f).get("status", "")
                if status in {"rendered", "done"}:
                    break
            except Exception:
                pass
        time.sleep(60)

    send("Render complete signal received. Encoding 451 frames to HEVC.")

    os.chdir(RENDER_DIR)
    frames = sorted(
        int(m.group(1))
        for f in os.listdir(".")
        if (m := __import__("re").match(rf"{PREFIX}(\d+)\.png$", f))
    )
    if len(frames) != TOTAL or frames[0] != 0 or frames[-1] != TOTAL - 1:
        send(f"ERROR: Expected 451 frames (0-450) but found {len(frames)} range {frames[:5]}..{frames[-5:]}. Aborting encode.")
        sys.exit(1)

    cmd = [
        "ffmpeg", "-y", "-framerate", "30", "-start_number", "0",
        "-i", f"{PREFIX}%04d.png",
        "-c:v", "libx265", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p10le",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-tag:v", "hvc1", "-movflags", "+faststart",
        OUT,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0 or not os.path.exists(OUT):
        send(f"ERROR: ffmpeg encode failed. Exit {result.returncode}. Last lines:\n{result.stderr[-1000:]}")
        sys.exit(1)

    w = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,duration", "-of", "csv=s=x:p=0", OUT],
        capture_output=True, text=True, check=True,
    ).stdout.strip()

    send(f"Encode complete: {os.path.basename(OUT)} {w}. Uploading to Discord.")

    subprocess.run(["hermes", "send", "--to", "discord:#general", f"Ocean modifier VR180 SBS render complete. MEDIA:{OUT}"], check=True)

    send(f"Upload finished. Final video: {OUT}")


if __name__ == "__main__":
    main()

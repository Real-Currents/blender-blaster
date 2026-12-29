#!/usr/bin/env bash
STATE=/home/revlin/Projects/Currents/webxr-champlain-portal/public/assets/renders/render_batch_state.json
DONE=/tmp/ocean_modifier_render_done
OUT=/home/revlin/Projects/Currents/webxr-champlain-portal/public/assets/renders/ocean_modifier_sequence.mp4
DIR=/home/revlin/Projects/Currents/webxr-champlain-portal/public/assets/renders/Ocean_modifier_VR_180_fisheye
PREFIX=ocean_modifier_

notify() {
  hermes send --to discord:#general "$1"
}

notify "Ocean modifier encode/upload monitor started. Waiting for render completion."

while true; do
  if [[ -f "$DONE" ]]; then
    break
  fi
  if [[ -f "$STATE" ]]; then
    status=$(python3 -c "import json,sys; print(json.load(open('$STATE')).get('status',''))")
    [[ "$status" == "rendered" ]] && break
  fi
  sleep 60
done

notify "Render complete. Encoding 451 frames to HEVC."

cd "$DIR" || exit 1

# Verify all frames present
count=$(ls -1 ${PREFIX}*.png 2>/dev/null | wc -l)
if [[ "$count" -ne 451 ]]; then
  notify "ERROR: Expected 451 frames but found $count. Aborting encode."
  exit 1
fi

# Encode
ffmpeg -y -framerate 30 -start_number 0 -i "${PREFIX}%04d.png" \
  -c:v libx265 -preset medium -crf 18 -pix_fmt yuv420p10le \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -tag:v hvc1 -movflags +faststart "$OUT"

if [[ ! -f "$OUT" ]]; then
  notify "ERROR: Encode failed. No output file."
  exit 1
fi

# Verify output
w=$(ffprobe -v error -select_streams v:0 -show_entries stream=width -of csv=s=x:p=0 "$OUT")
h=$(ffprobe -v error -select_streams v:0 -show_entries stream=height -of csv=s=x:p=0 "$OUT")
dur=$(ffprobe -v error -select_streams v:0 -show_entries stream=duration -of csv=s=x:p=0 "$OUT")

notify "Encode complete: ${w}x${h}, ${dur}s. Uploading to Discord."

# Upload video
hermes send --to discord:#general "Ocean modifier VR180 SBS render complete." "MEDIA:$OUT"

notify "Upload finished. Final video: $OUT"

#!/bin/bash
# Long render post-processing + Discord delivery template.
# Place in ~/.hermes/scripts/ and create a no_agent cron job with schedule='*/15 * * * *'.
#
# Cron job creation:
#   cronjob(action='create', no_agent=True, schedule='*/15 * * * *',
#           script='<filename>.sh', deliver='discord:#general')
#
# Behavior:
#   - Silent (empty stdout) while render is running -> no Discord message
#   - Sends milestone updates at 50/75/90% completion
#   - When render completes: PSNR check, encode, send report + video to Discord
#   - DONE_MARKER prevents re-processing on subsequent ticks

RENDER_DIR="<path_to_frame_output_dir>"
OUTPUT_MP4="<path_to_final_mp4>"
BLEND_NAME="<blend_file_name>"   # for pgrep matching, e.g. "Lake_Champlain.blend"
DONE_MARKER="/tmp/<name>_done"
DISCORD_TARGET="discord:#general"
EXPECTED_FRAMES=900
SCENE_FPS=30

# Already processed? Stay silent.
if [ -f "$DONE_MARKER" ]; then exit 0; fi

FRAME_COUNT=$(ls "$RENDER_DIR"/frame_*.png 2>/dev/null | wc -l)

# Check if render is still running
if pgrep -f "blender -b.*$BLEND_NAME.*-a" > /dev/null 2>&1; then
    # Still rendering — check for milestone progress updates
    MILESTONE_50="/tmp/render_milestone_50"
    MILESTONE_75="/tmp/render_milestone_75"
    MILESTONE_90="/tmp/render_milestone_90"
    M50=$((EXPECTED_FRAMES * 50 / 100))
    M75=$((EXPECTED_FRAMES * 75 / 100))
    M90=$((EXPECTED_FRAMES * 90 / 100))

    if [ "$FRAME_COUNT" -ge "$M90" ] && [ ! -f "$MILESTONE_90" ]; then
        PCT=$((FRAME_COUNT * 100 / EXPECTED_FRAMES))
        hermes send --to "$DISCORD_TARGET" "Render progress: ${PCT}% (${FRAME_COUNT}/${EXPECTED_FRAMES}). Almost there!"
        touch "$MILESTONE_90"
    elif [ "$FRAME_COUNT" -ge "$M75" ] && [ ! -f "$MILESTONE_75" ]; then
        PCT=$((FRAME_COUNT * 100 / EXPECTED_FRAMES))
        hermes send --to "$DISCORD_TARGET" "Render progress: ${PCT}% (${FRAME_COUNT}/${EXPECTED_FRAMES}). Three-quarters done."
        touch "$MILESTONE_75"
    elif [ "$FRAME_COUNT" -ge "$M50" ] && [ ! -f "$MILESTONE_50" ]; then
        PCT=$((FRAME_COUNT * 100 / EXPECTED_FRAMES))
        hermes send --to "$DISCORD_TARGET" "Render progress: ${PCT}% (${FRAME_COUNT}/${EXPECTED_FRAMES}). Halfway there!"
        touch "$MILESTONE_50"
    fi
    exit 0
fi

# Render process gone. Check if we have all frames.
if [ "$FRAME_COUNT" -lt "$EXPECTED_FRAMES" ]; then
    echo "RENDER_INCOMPLETE: $FRAME_COUNT/$EXPECTED_FRAMES frames. Blender exited early."
    hermes send --to "$DISCORD_TARGET" "Render incomplete: $FRAME_COUNT/$EXPECTED_FRAMES frames. Blender exited early."
    touch "$DONE_MARKER"
    exit 0
fi

# All frames present — post-processing
echo "RENDER_COMPLETE: all $EXPECTED_FRAMES frames. Starting post-processing..."

# PSNR motion check
ADJ_PSNR=$(ffmpeg -i "$RENDER_DIR/frame_0001.png" -i "$RENDER_DIR/frame_0002.png" \
  -filter_complex psnr -f null - 2>&1 | grep -oP 'average:\K[0-9.inf]+' || echo "N/A")
FAR_PSNR=$(ffmpeg -i "$RENDER_DIR/frame_0001.png" -i "$RENDER_DIR/frame_$(printf '%04d' $EXPECTED_FRAMES).png" \
  -filter_complex psnr -f null - 2>&1 | grep -oP 'average:\K[0-9.inf]+' || echo "N/A")
MID=$((EXPECTED_FRAMES / 2))
MID_NEXT=$((MID + 1))
MID_PSNR=$(ffmpeg -i "$RENDER_DIR/frame_$(printf '%04d' $MID).png" -i "$RENDER_DIR/frame_$(printf '%04d' $MID_NEXT).png" \
  -filter_complex psnr -f null - 2>&1 | grep -oP 'average:\K[0-9.inf]+' || echo "N/A")

echo "PSNR: adjacent=$ADJ_PSNR dB, mid=$MID_PSNR dB, far=$FAR_PSNR dB"

# Encode with HEVC VR180 recipe
echo "Encoding..."
ffmpeg -y -framerate $SCENE_FPS -start_number 1 \
  -i "$RENDER_DIR/frame_%04d.png" \
  -c:v libx265 -preset slow -crf 18 -pix_fmt yuv420p10le \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -tag:v hvc1 -movflags +faststart \
  "$OUTPUT_MP4" 2>&1 | tail -5

# ffprobe sanity check
VIDEO_INFO=$(ffprobe -v quiet -print_format json -show_streams -show_format "$OUTPUT_MP4" 2>&1)
CODEC=$(echo "$VIDEO_INFO" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['streams'][0]['codec_name'])" 2>/dev/null || echo "?")
WIDTH=$(echo "$VIDEO_INFO" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['streams'][0]['width'])" 2>/dev/null || echo "?")
HEIGHT=$(echo "$VIDEO_INFO" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['streams'][0]['height'])" 2>/dev/null || echo "?")
FPS=$(echo "$VIDEO_INFO" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['streams'][0]['r_frame_rate'])" 2>/dev/null || echo "?")
DURATION=$(echo "$VIDEO_INFO" | python3 -c "import json,sys; d=json.load(sys.stdin); print(f\"{float(d['format']['duration']):.1f}\")" 2>/dev/null || echo "?")
FILESIZE=$(du -h "$OUTPUT_MP4" | cut -f1)

echo "Encoded: $CODEC ${WIDTH}x${HEIGHT} ${FPS}fps ${DURATION}s ${FILESIZE}"

# Build report
REPORT="Render Complete

QUALITY CHECKS:
- Frames: $FRAME_COUNT/$EXPECTED_FRAMES
- PSNR: adjacent=$ADJ_PSNR dB, mid=$MID_PSNR dB, far=$FAR_PSNR dB

ENCODE:
- Codec: $CODEC, ${WIDTH}x${HEIGHT}, ${FPS}fps, ${DURATION}s, ${FILESIZE}"

# Send report
hermes send --to "$DISCORD_TARGET" "$REPORT"

# Send video (with Discord 25MB limit fallback)
FILESIZE_BYTES=$(stat -c%s "$OUTPUT_MP4" 2>/dev/null || echo 0)
DISCORD_LIMIT=$((25 * 1024 * 1024))

if [ "$FILESIZE_BYTES" -gt "$DISCORD_LIMIT" ]; then
    COMPRESSED="/tmp/$(basename "$OUTPUT_MP4" .mp4)_discord.mp4"
    ffmpeg -y -i "$OUTPUT_MP4" -c:v libx265 -crf 28 -pix_fmt yuv420p10le \
      -tag:v hvc1 -movflags +faststart "$COMPRESSED" 2>&1 | tail -3
    CSIZE=$(stat -c%s "$COMPRESSED" 2>/dev/null || echo 0)
    if [ "$CSIZE" -gt 0 ] && [ "$CSIZE" -le "$DISCORD_LIMIT" ]; then
        hermes send --to "$DISCORD_TARGET" "Compressed video for Discord ($(du -h "$COMPRESSED" | cut -f1)): MEDIA:$COMPRESSED"
        hermes send --to "$DISCORD_TARGET" "Full quality version preserved at: $OUTPUT_MP4"
    else
        hermes send --to "$DISCORD_TARGET" "Video too large for Discord ($FILESIZE). File at: $OUTPUT_MP4"
    fi
else
    hermes send --to "$DISCORD_TARGET" "Final video ($(du -h "$OUTPUT_MP4" | cut -f1)): MEDIA:$OUTPUT_MP4"
fi

touch "$DONE_MARKER"

# Optional: Hand off CLI session to Discord so user can continue chatting there.
# Requires: SESSION_ID (from `hermes sessions list`), gateway running.
# See references/session-handoff-via-state-db.md for details.
# SESSION_ID="<session_id>"
# STATE_DB="$HOME/.hermes/state.db"
# python3 -c "
# import sqlite3
# db = sqlite3.connect('$STATE_DB')
# db.execute(
#     \"UPDATE sessions SET handoff_state='pending', handoff_platform='discord', handoff_error=NULL \"
#     \"WHERE id=? AND (handoff_state IS NULL OR handoff_state IN ('completed','failed'))\",
#     ('$SESSION_ID',)
# )
# db.commit(); db.close()
# "

echo "DONE — report and video sent to Discord."

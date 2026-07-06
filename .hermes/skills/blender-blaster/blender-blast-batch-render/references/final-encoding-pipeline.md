# Final Encoding Pipeline (VR180 Stereo SBS)

Runs **exactly once** after all 900 frames are on disk. A failure here wastes
the entire multi-hour render, so this reference is a verified, copy-pasteable
checklist — not something to improvise.

## File naming on disk

Blender multiview with `views_format='INDIVIDUAL'` writes:

```
frame_0000_L.png   frame_0000_R.png
frame_0001_L.png   frame_0001_R.png
...
frame_0899_L.png   frame_0899_R.png
```

The underscore before `L`/`R` is **mandatory** in the ffmpeg input pattern.

| Pattern                | Matches | Result              |
|------------------------|---------|---------------------|
| `frame_%04d_L.png`     | ✅ all   | Correct             |
| `frame_%04dL.png`      | ❌ zero  | Silent failure      |
| `frame_%04d_R.png`     | ✅ all   | Correct             |
| `frame_%04dR.png`      | ❌ zero  | Silent failure      |

## Pre-encoding verification

Before running ffmpeg, verify the frame inventory:

```bash
RENDER_DIR="<render_dir>"
L_COUNT=$(ls "$RENDER_DIR"/frame_*_L.png 2>/dev/null | wc -l)
R_COUNT=$(ls "$RENDER_DIR"/frame_*_R.png 2>/dev/null | wc -l)

echo "L frames: $L_COUNT"
echo "R frames: $R_COUNT"

# Both must equal total_frames (e.g. 900)
if [ "$L_COUNT" -ne 900 ] || [ "$R_COUNT" -ne 900 ]; then
    echo "ERROR: Frame count mismatch. Expected 900 each, got L=$L_COUNT R=$R_COUNT"
    exit 1
fi

# Spot-check first and last frames exist
for f in frame_0000_L frame_0000_R frame_0899_L frame_0899_R; do
    [ -f "$RENDER_DIR/$f.png" ] || { echo "ERROR: Missing $f.png"; exit 1; }
done
```

## Encoding (two-step, HEVC SBS)

**Step 1 — hstack + encode to temp file (no faststart):**

```bash
RENDER_DIR="<render_dir>"
OUTPUT_MP4="<output_mp4>"
FPS=30

ffmpeg -y \
  -framerate $FPS -i "$RENDER_DIR/frame_%04d_L.png" \
  -framerate $FPS -i "$RENDER_DIR/frame_%04d_R.png" \
  -filter_complex "[0:v][1:v]hstack=inputs=2" \
  -fps_mode cfr \
  -c:v libx265 -preset medium -crf 18 \
  -pix_fmt yuv420p10le \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -tag:v hvc1 \
  "${OUTPUT_MP4}_tmp.mp4"
```

**CRITICAL — `-fps_mode cfr` is REQUIRED to prevent silent frame drops.** Without it,
the `hstack` filter combined with ffmpeg's default `-vsync auto` drops frames: a
900-frame encode produces only 884–888 frames (16–36 frames silently lost). The
`hstack` filter outputs at a variable framerate due to per-input timing jitter
from the image2 demuxer, and the default vsync mode drops frames it considers
"duplicate" or "out of sync." With `-fps_mode cfr` (constant frame rate), ffmpeg
DUPLICATES frames instead of dropping them (e.g. `dup=12 drop=0`), preserving
the full frame count.

Confirmed 2026-07-06 (Lake Champlain 900-frame VR180 encode):
- Without `-fps_mode cfr`: 900 input frames → 884 output frames (16 dropped)
- With `-fps_mode cfr`: 900 input frames → 900 output frames (`dup=12 drop=0`)

**`-fps_mode` is an OUTPUT option.** It must go AFTER `-filter_complex` and
BEFORE the codec flags (`-c:v`). Placing it before the input files
(`-fps_mode cfr -framerate 30 -i ...`) fails with:
`Option fps_mode ... cannot be applied to input url ... you are trying to apply
an input option to an output file or vice versa.`

**`-vsync 0` / `-fps_mode vfr` do NOT fix this** — VFR mode still drops frames
because hstack's output timing is irregular. Only `-fps_mode cfr` works. Do NOT
combine `-fps_mode` with `-r` — ffmpeg rejects this with
`One of -r/-fpsmax was specified together a non-CFR -vsync/-fps_mode.
This is contradictory.`

**Step 2 — remux with faststart to final filename:**

```bash
ffmpeg -y -i "${OUTPUT_MP4}_tmp.mp4" \
  -c copy -movflags +faststart \
  "$OUTPUT_MP4"

rm "${OUTPUT_MP4}_tmp.mp4"
```

## Post-encode verification

```bash
# File exists and is non-empty
[ -s "$OUTPUT_MP4" ] || { echo "ERROR: Output file missing or empty"; exit 1; }

# Frame count check — CRITICAL: hstack can silently drop frames without -fps_mode cfr
OUTPUT_FRAMES=$(ffprobe -v error -count_frames -select_streams v:0 \
  -show_entries stream=nb_read_frames -of csv=p=0 "$OUTPUT_MP4")
echo "Output frames: $OUTPUT_FRAMES"
if [ "$OUTPUT_FRAMES" -ne 900 ]; then
    echo "ERROR: Frame count mismatch! Expected 900, got $OUTPUT_FRAMES"
    echo "If significantly less (e.g. 884), the encode is missing -fps_mode cfr."
    echo "Re-encode with: -fps_mode cfr after -filter_complex in the ffmpeg command."
    exit 1
fi

# ffprobe sanity check
ffprobe -v error -show_format -show_streams "$OUTPUT_MP4" | grep -E '^(width|height|nb_frames|codec_name|duration|bit_rate)='

# File size
FILESIZE=$(stat -c%s "$OUTPUT_MP4")
echo "File size: $(( FILESIZE / 1024 / 1024 )) MB"

# Discord 25MB limit check
DISCORD_LIMIT=$((25 * 1024 * 1024))
if [ "$FILESIZE" -gt "$DISCORD_LIMIT" ]; then
    echo "WARNING: File exceeds Discord 25MB limit ($(( FILESIZE / 1024 / 1024 )) MB)"
    echo "Consider re-encoding with CRF 28 for Discord delivery"
fi
```

## Expected output specs (Lake Champlain VR180)

- **Resolution:** 4096×2048 (2048×2048 per eye, hstacked)
- **Duration:** 30s (900 frames ÷ 30 fps)
- **Codec:** HEVC (H.265), Main 10, BT.709
- **Pixel format:** yuv420p10le (10-bit)
- **File size:** ~10–20 MB at CRF 18 (large black-corner areas compress well)

## Common failure modes

1. **`frame_%04dL.png` (no underscore)** — matches zero files, ffmpeg exits with
   an obscure error or produces an empty video. Always use `frame_%04d_L.png`.

2. **Missing `-y` flag** — ffmpeg prompts "Overwrite? [y/N]" and hangs in
   non-interactive (cron) context. Always use `ffmpeg -y`.

3. **moov atom corruption** — if another process reads the output while the
   second step (faststart remux) is writing, the moov atom can be corrupted.
   Don't launch review scripts or Discord uploads until `ffprobe` confirms a
   valid moov atom.

4. **Discord 25MB limit** — if the file exceeds 25MB, re-encode with CRF 28:
   ```bash
   ffmpeg -y -i "$OUTPUT_MP4" -c:v libx265 -crf 28 -pix_fmt yuv420p10le \
     -tag:v hvc1 -movflags +faststart "${OUTPUT_MP4%.*}_discord.mp4"
   ```

5. **Cron job 3-minute timeout** — the full encode can take 2–4 minutes for 900
   frames at 4096×2048. If running from a `no_agent` cron job, the encode may
   be killed. Prefer running from an agent session (600s terminal timeout) or
   background terminal with `notify_on_complete=true`.

6. **hstack silent frame drop (MOST INSIDIOUS)** — without `-fps_mode cfr` on
   the output, the `hstack` filter + default `-vsync auto` drops 12–36 frames
   from a 900-frame sequence. The resulting video has `duration=30.0` (based on
   fps × frame count, rounded) but only 884–888 actual frames. The duration
   field in ffprobe is NOT reliable for detecting this — it shows 30.0 even with
   884 frames because it's calculated as `nb_frames / r_frame_rate`. You MUST
   use `ffprobe -count_frames` to get the real frame count. The dropped frames
   are spread throughout the sequence (not just at the start/end), causing
   subtle motion jitters that are hard to spot visually but break VR comfort.

   **Fix:** Add `-fps_mode cfr` after `-filter_complex` and before `-c:v` in
   the Step 1 encode command. This duplicates frames (`dup=12 drop=0`) instead
   of dropping them, preserving the full 900-frame count. See the Step 1
   command above which includes the fix.

   **Diagnostic:** If the output video has fewer frames than expected:
   ```bash
   ffprobe -v error -count_frames -select_streams v:0 \
     -show_entries stream=nb_read_frames -of csv=p=0 "$OUTPUT_MP4"
   ```
   If this returns less than `total_frames`, re-encode with `-fps_mode cfr`.

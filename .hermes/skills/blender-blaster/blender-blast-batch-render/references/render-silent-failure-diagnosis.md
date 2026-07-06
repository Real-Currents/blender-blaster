# Diagnosing "Render Ran But No Files On Disk"

Observed 2026-07-05 during chunk 580-584 of the Lake Champlain VR render.

## Symptom

After `bpy.ops.render.render(animation=True)` via MCP:
- The MCP call times out at 300s (normal for 5-frame chunks at ~38s/frame)
- After a 60s post-timeout wait, `ls <render_dir>/frame_*.png | wc -l` shows NO new files
- `scene.frame_current == scene.frame_start` (Blender's internal frame cursor didn't advance)

## Root Causes (check in this order)

### 1. `use_file_extension = False` (files written without `.png`)

**MOST LIKELY CAUSE.** Files ARE written but without the `.png` extension. They appear as `frame_0580_L` instead of `frame_0580_L.png`. The `ls frame_*.png` glob misses them entirely. Earlier documentation attributed this to a missing `####` in the filepath, but testing (2026-07-05, chunk 835-839) confirmed that Blender 5.x auto-appends frame numbers for animation renders even with `filepath = "frame_"` (no `####`). The real culprit for "no files visible" is almost always `use_file_extension = False`.

**Fix:**
```python
scene.render.filepath = f"{render_dir}/frame_####"
```

**Diagnostic:** Check the filepath in a quick MCP call:
```python
import bpy
print("filepath:", bpy.context.scene.render.filepath)
```
If it doesn't contain `#`, that's the problem.

### 2. Filepath pattern missing `####` (LOW PRIORITY — check only if #1 fails)

**NOTE (updated 2026-07-05):** This was previously listed as the #1 root cause, but testing confirmed that Blender 5.x auto-appends zero-padded frame numbers for animation renders even when `filepath` lacks `####`. The `####` token controls explicit padding format but is not required for file output. If `use_file_extension = True` and files still don't appear, THEN check the filepath pattern as a secondary diagnostic.

If `scene.render.filepath` is `frame_` (no `####`), Blender has no
frame-number substitution token. The render executes but either:
- Writes all frames to the same file (overwriting), or
- Doesn't write any files at all

**Diagnostic:** Check for extensionless files:
```bash
ls <render_dir>/frame_058* 2>/dev/null
file <render_dir>/frame_0580_L  # confirms it's a valid PNG
```

**Fix:**
```python
scene.render.use_file_extension = True
scene.render.image_settings.file_format = 'PNG'
```

Then rename existing extensionless files:
```bash
cd <render_dir>
for n in 0580 0581 0582 0583 0584; do
  mv "frame_${n}_L" "frame_${n}_L.png"
  mv "frame_${n}_R" "frame_${n}_R.png"
done
```

### 3. Render never actually started (MCP blocked before render call)

The MCP call's Python code may have errored on a line BEFORE
`bpy.ops.render.render()` — e.g. a `TypeError` from setting an invalid enum value.
The MCP timeout fires but no rendering happened at all.

**Diagnostic:** Check `scene.frame_current`:
```python
import bpy
print("frame_current:", bpy.context.scene.frame_current)
```
- If `frame_current == frame_start` AND no files on disk, the render likely never ran.
- If `frame_current > frame_start`, the render started but may have been interrupted.

**Fix:** Run a minimal single-frame render to isolate the issue:
```python
import bpy, time
bpy.context.scene.frame_start = 580
bpy.context.scene.frame_end = 580
bpy.context.scene.frame_current = 580
bpy.context.scene.render.filepath = "<render_dir>/frame_####"
t0 = time.time()
bpy.ops.render.render(animation=True)
t1 = time.time()
print(f"Single frame took {t1-t0:.1f}s")
```
If this completes within MCP timeout and the file appears, the issue was in the
settings code. If it also fails, there's a deeper scene/render-engine issue.

### 4. Fastest diagnostic: `write_still=True` (bypasses frame-number logic)

Before running the single-frame `animation=True` diagnostic above, try an even
faster test — `write_still=True` renders one frame at the current frame number
but bypasses the animation frame-number substitution logic entirely. This
completes in ~37s (well within MCP timeout) and immediately reveals filepath
pattern issues:

```python
import bpy, os
scene = bpy.context.scene
scene.frame_set(585)
scene.render.filepath = "<render_dir>/frame_"  # intentionally WRONG (no ####)
bpy.ops.render.render(write_still=True)
# If filepath was "frame_" → produces "frame__L.png" (double underscore!)
# If filepath was "frame_####" → produces "frame_0585_L.png" (correct)
print("Files written:", [f for f in os.listdir("<render_dir>") if "frame__" in f])
```

The double-underscore output (`frame__L.png`) instantly confirms the missing
`####` for `write_still` mode — but note that `animation=True` renders behave
differently in Blender 5.x (auto-appending frame numbers even without `####`).
The `write_still` diagnostic is most useful for confirming the filepath PREFIX
is correct, not for drawing conclusions about animation render behavior.
Clean up the test file afterwards (`rm frame__L.png frame__R.png`).

## Key Lesson

Always use the **two-call pattern** (settings+save as call 1, render as call 2).
If call 1 errors, you see it immediately without wasting a 300s render timeout.
The single-call pattern hides settings errors behind the render timeout.

**Updated (2026-07-05):** The most common cause of "no files visible" is
`use_file_extension = False`, NOT a missing `####` token. Blender 5.x
auto-appends frame numbers for animation renders. Always check for
extensionless files FIRST (`ls <dir>/frame_NNN*` without the `.png` glob)
before blaming the filepath pattern.

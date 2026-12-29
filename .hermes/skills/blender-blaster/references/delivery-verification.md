# Frame review, motion measurement and delivery verification

Use this before any encode or claim that a sequence is complete. VR180 camera/encode details are in [vr180-render.md](vr180-render.md).

## Roles of the checks

- **Frame spread:** catches wrong projection, blackouts, missing objects, blown surfaces and window/seam failures.
- **Numeric per-frame checks:** catch black/identical/truncated frames and stereo anomalies consistently across the sequence.
- **ffmpeg PSNR at several lags:** establishes whether frames change and how change grows with separation.
- **SSIM against valid footage truth:** measures integration, not visual realism by itself.
- **Anaglyph/disparity:** checks stereo fusion and structural coherence.
- **AI video review:** qualitative visual judgement when the configured review provider is available.

Do not substitute one role for another. A finite PSNR does not mean correct motion, and a good mono SSIM does not mean good stereo.

## 1. Validate source frames on disk

Check exact expected range and gaps, then verify every image by opening/loading it:

```python
from pathlib import Path
from PIL import Image

bad = []
for path in sorted(Path('frames').glob('frames_*.png')):
    try:
        with Image.open(path) as im:
            im.load()
            if im.size != (4096, 2048):
                bad.append((path.name, f'unexpected size {im.size}'))
    except Exception as exc:
        bad.append((path.name, str(exc)))
```

A truncated PNG can have a valid header and plausible file size. Pixel loading/`verify()` catches cases a size census misses. Count encoded frames afterwards; one corrupt input can silently produce one fewer output frame.

## 2. Inspect a spread before encoding

Use first/last and evenly spaced frames, plus known worst-scoring or most-drifted frames. Keep both eyes at native aspect. Inspect native-size crops for thin branches and window edges rather than judging everything from thumbnails.

Check:

- expected projection and black corners;
- all expected scene regions present;
- both eyes show the same scene with parallax;
- no black/blown frames or surfaces;
- no frozen/repeated frames;
- water/bed/terrain continuity;
- seam and side water;
- footage stabilisation border;
- stereo coherence of new geometry.

## 3. Numeric sequence checks

For every frame, record as appropriate:

- file size and dimensions;
- per-eye mean/percentile luminance;
- dark and blown fractions;
- black-corner/ring levels;
- mean absolute left/right difference;
- mean absolute change from previous frame;
- identical-neighbour list;
- GPU/memory/time logs from the render driver.

Use thresholds derived from the current scene and a known good baseline, not copied from another exposure/projection regime.

## 4. Motion at more than one lag

Adjacent pairs establish that the sequence is not frozen. Longer lags distinguish meaningful motion from render-only flicker. In the iteration 16 delivery, adjacent PSNR was finite and PSNR decreased for pairs farther apart, consistent with real animation.

When ffmpeg repeats the final frame of one input, its last reported pair can be a self-comparison with `inf`. Count expected actual pairs and annotate that artefact.

For footage comparison, also measure temporal standard deviation and lag decorrelation in named regions. The real water's motion may be light changing in place rather than texture travelling; phase-correlation flow can distinguish those.

## 5. Stereo coherence

Render/deliver both eyes and inspect red-cyan crops for changed geometry. Use disparity maps as supporting evidence. Thin branches and overlapping layers cause matcher outliers even when the geometry is correct; judge coherent edge pairing and local depth, not outlier percentage alone.

Check adjacent frames for shimmer. At low samples, compare raw and denoised images to see whether fine geometry has become haze.

## 6. Optional AI review

Use the project's explicit two-video comparison script for comparisons, with an explicit prompt. Do not run separate single-video reviews and invent a comparison. Do not send a video to a still-image analyser.

If the provider refuses or has insufficient credit, mark AI review **not run**. Do not delay or replace the local frame/motion checks because of it.

## 7. Encode and verify

Follow [vr180-render.md](vr180-render.md). Use live scene fps and actual filename start. Preserve source footage and prior deliverables; write to a new iteration path.

After encoding:

- `ffprobe -count_frames` the output;
- confirm dimensions, fps, frame count and duration;
- verify codec/profile/pixel format/colour tags;
- inspect bitrate as a content symptom;
- decode at least one frame and compare it with its source PNG;
- note the required headset player mode/metadata.

## 8. Report what is actually true

A close-out should include:

- frame range and count;
- settings and scene md5 before/after;
- total/per-frame render time and variability;
- disk used and remaining;
- review checks run and their results;
- checks not run and why;
- encode path and ffprobe facts;
- remaining frames and their measured time/space estimate;
- temporary settings restored;
- whether anything was saved or committed.

# Video Review Scripts

All video analysis for the Lake Champlain project must use the GLM-5V-Turbo scripts in the `blender-blaster` repo. Do **not** use `vision_analyze` for video files.

## Scripts

| Script | Command | Purpose |
|--------|---------|---------|
| `glm-video-review.mjs` | `node .claude/scripts/video-review/glm-video-review.mjs <clip.mp4> --prompt "..."` | Single-video review |
| `compare-videos-glm.mjs` | `node .claude/scripts/video-review/compare-videos-glm.mjs <a.mp4> <b.mp4> --prompt "..."` | Side-by-side comparison |

Both scripts require `OPENROUTER_API_KEY` and use `z-ai/glm-5v-turbo` via OpenRouter.

## Important script behavior fixes (2026-07-11)

The `compare-videos-glm.mjs` script originally injected hardcoded labels and a Lake-Champlain-specific `DEFAULT_PROMPT`: "Video A (reference footage)" / "Video B (Blender VR180 render)" and Water/Trees/Terrain sections. This primed GLM to ignore custom narrow prompts.

We removed:
- Hardcoded label text injection before each video
- The entire `DEFAULT_PROMPT` constant

Now the script **requires `--prompt "..."`** and sends only the explicit user prompt plus the two videos. Custom prompts fully control GLM's response.

## Rules

- **Always pass `--prompt`** to both scripts. Never rely on a default prompt.
- **Use the exact script paths** (hyphens, `.mjs`, under `.claude/scripts/video-review/`). The old `scripts/compare_videos_glm.ts` path from earlier memory does not exist.
- **For comparisons, always use the two-video script.** Never run separate single-video reviews and synthesize the comparison yourself.
- When GLM returns output that does not match the prompt, **STOP**, read the script source, understand the payload, and discuss workarounds. Do not rerun with tweaked prompts until the root cause is understood.

# image-blaster Upstream Overview

## Source

- **Repo**: `/data/revlin/src/image-blaster/`
- **GitHub**: `github.com/neilsonnn/image-blaster`
- **Author**: neilsonnn (@neilsonks on X)
- **First commit**: April 20, 2026
- **Primer**: https://tosea.ai/blog/image-blaster-claude-skill-guide (published May 16, 2026)

## Promise

Drop in a single image, get back a complete 3D asset pack in under 5 minutes:
- 3D models (`.glb`, `.obj`) of all dynamic objects via Hunyuan 3D v3 through FAL
- Gaussian splat (`.spz`) of the static environment via World Labs Marble 1.1
- Clean plates and reference images via nano-banana / gpt-image-2
- Ambient looping sound + object-specific SFX via ElevenLabs

## Providers

| Provider | Model | Purpose |
|----------|-------|---------|
| World Labs | marble-1.1 | 3D explorable environment from image |
| FAL | Hunyuan 3D v3 | Standalone 3D object meshes |
| FAL | nano-banana-2 | Image editing / clean plates |
| FAL | gpt-image-2 | Alternate image edit provider |
| ElevenLabs | SFX | Ambient + object-specific sounds |

## Hunyuan 3D Parameters

- `--face-count <40000-1500000>`: target face count. Default 50000 (image-blaster) vs 500000 (Hunyuan API default).
- `--enable-pbr true|false`: PBR material generation. Default true.
- `--generate-type Normal|LowPoly|Geometry`: Normal = textured, LowPoly = polygon reduction, Geometry = white geometry-only.
- `--polygon-type triangle|quadrilateral`: For LowPoly. Default triangle.

## Pipeline Order

1. Nano Banana Pro runs first — cleans source, produces plates and reference images
2. World Labs reads cleaned image — constructs 3D scene (depth, layout, spatial relationships)
3. Hunyuan 3D via FAL — generates standalone object model (parallel with scene)
4. Standard viewpoints rendered — top-down and front-facing
5. ElevenLabs SFX — ambient environmental + object-specific

## Directory Layout

```
worlds/<world-slug>/
  project.json        # project metadata
  scene.json          # editor placement state
  source/             # stable source files + per-image analysis
    0-<slug>.<ext>
    .N-slug-request.json  # hidden provenance
  output/
    world/            # World Labs outputs
    sfx/              # ElevenLabs outputs
    <object>/
      object.json
      sfx/

input/                # drop new images here
```

Indexed file convention: `N-slug.ext` with hidden `.N-slug-request.json` sidecar. `N=0` is source/original; higher N is derived. Provider URLs in JSON are provenance only; frontend loads local files.

## Key Rules from project.md

- Generation scripts are synchronous — never run with `run_in_background: true` or `tail -f`.
- Don't Read generated PNG/JPG/WEBP into context just to inspect — trust script output and JSON sidecars. Only load images when multimodal source-image analysis is the task.
- Skill invocation uses `Agent` with `run_in_background: true` for non-blocking generation.
- Fixing generations: identify the appropriate skill and use it, don't override by doing the work yourself.

## Where It Fell Short

- Static assets only — no scene assembly, lighting, animation, or rendering
- Hunyuan meshes often chunky/misproportioned (dead trees needed regeneration from clean matte)
- World Labs terrain was a blob that ended up hidden in the Blender scene
- No stereo/VR output capability
- Assets don't compose themselves into a lit, animated, spatially coherent environment

## Relationship to blender-blaster

blender-blaster copied the 8 image-blast-* skills and added 9 blender-blast-* skills on top. The copies are NOT synced with upstream — if neilsonnn updates the originals, the blender-blaster copies go stale. Diff against upstream to check.

## Lake Champlain World

The `worlds/lake-champlain/` directory was staged June 3-4, 2026 — long after the webxr-champlain-portal repo (July 2021). image-blaster was brought in as a tool to enrich an already long-standing project, not the origin of the project.

# Poly Haven API Reference

Tested August 2026. All endpoints are GET, no auth required. CC0 assets.

## Base URL

`https://api.polyhaven.com`

## Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /types` | List asset types: `["hdris","textures","models"]` |
| `GET /assets` | Full asset list with metadata (id → {name, categories, tags, type, dimensions, polycount, ...}) |
| `GET /info/{id}` | Individual asset info (categories, tags, dimensions, polycount, download_count, thumbnail_url) |
| `GET /files/{id}` | File list with download URLs by format (jpg/png/exr/blend) and resolution (1k/2k/4k/8k) |
| `GET /author/{id}` | Author info |
| `GET /taxonomy` | Full category taxonomy + attribute schema |
| `GET /taxonomy/{type}` | Category taxonomy for a single asset type |
| `GET /categories/{type}` | Legacy category list (returns counts: `{"all": N, "outdoor": N, ...}`) |

## Asset Type Codes

In the `/assets` response, `type` field:
- `0` = HDRI
- `1` = Model (3D)
- `2` = Texture

## File Structure (from `/files/{id}`)

```
{
  "Format": {              // e.g. "Diffuse", "nor_dx", "nor_gl", "rough", "blend"
    "8k": {
      "jpg": {"size": N, "md5": "...", "url": "https://dl.polyhaven.org/..."},
      "png": {"size": N, "md5": "...", "url": "..."},
      "exr": {"size": N, "md5": "...", "url": "..."}
    },
    "4k": { ... },
    "2k": { ... },
    "1k": { ... }
  }
}
```

Models also have a `"blend"` format with an `include` dict listing packed texture files.

Download URL pattern: `https://dl.polyhaven.org/file/ph-assets/{Textures|Models|Hdris}/{format}/{res}/{asset_id}/{filename}`

## Assets Matched to Lake Champlain Scene

### Models (type=1) — 3D meshes

| Asset ID | Name | Relevance |
|---|---|---|
| `modular_wooden_pier` | Modular Wooden Pier | **Exact dock match.** Has .blend format with full PBR textures (poles_diff, planks_nor_dx, planks_rough). 84780 polys. Tags: old, wooden, wood, pier, dock, jetty, wharf, mossy, modular. |
| `coast_rocks_01`–`05` | Coast Rocks 01-05 | Shoreline rock formations |
| `coast_land_rocks_02`–`04` | Coast Land Rocks 02-04 | Coastal rock formations |
| `coast_line_01`–`02` | Coast Line 01-02 | Coastline terrain |
| `boulder_01` | Boulder 01 | Foreground boulder |
| `aerial_rocks_01`–`04` | Aerial Rocks 01-04 | Terrain rock formations (cliff tags) |
| `aerial_mud_1` | Aerial Mud 1 | Terrain mud model |
| `aerial_beach_01`–`03` | Aerial Beach 01-03 | Beach terrain models |

### Textures (type=2) — PBR material maps

| Asset ID | Name | Relevance |
|---|---|---|
| `bark_brown_01`/`02` | Bark Brown 01/02 | Dead tree bark material (wood, outdoor, natural) |
| `bark_willow` | Bark Willow | Willow bark texture (tree, forest) |
| `bark_debris_01` | Bark Debris 01 | Bark debris ground cover |
| `brown_mud`/`_02`/`_03`/`_dry` | Brown Mud variants | Shoreline mud material |
| `coast_rocks_01`/`05` | Coast Rocks 01/05 | Coastal rock textures (nature, rocks) |
| `grass_bermuda_01` | Grass Bermuda 01 | Grass ground cover |

### HDRIs (type=0) — Environment lighting

| Asset ID | Name | Relevance |
|---|---|---|
| `cliffside` | Cliffside | Outdoor, nature, midday, clear, high contrast |
| `countrytrax_midday` | Countrytrax Midday | Outdoor, nature, clear, midday |
| `circus_maximus_2` | Circus Maximus 2 | Outdoor, clear, midday |
| `birchwood` | Birchwood | Outdoor, nature, sunrise-sunset, clear |

## Usage Pattern for Blender Integration

```bash
# 1. Query assets by keyword
curl -s "https://api.polyhaven.com/assets" | python3 -c "
import sys, json
data = json.load(sys.stdin)
for aid, info in data.items():
    if info.get('type') == 1 and 'wood' in aid.lower():
        print(f'{aid}: {info[\"name\"]}')
"

# 2. Get file URLs for specific asset
curl -s "https://api.polyhaven.com/files/modular_wooden_pier" | python3 -c "
import sys, json
data = json.load(sys.stdin)
# Access: data['blend']['2k']['blend']['url']
"

# 3. Download asset file (2k resolution recommended for initial testing)
curl -o /path/to/asset.blend "https://dl.polyhaven.org/file/ph-assets/Models/blend/2k/modular_wooden_pier/modular_wooden_pier_2k.blend"
```

## Integration Paths (both to be integrated — neither excludes the other)

- **Path A (add-on)**: Paid Blender add-on (Patreon/Superhive). Integrates into Blender's native Asset Browser. "Fetch Assets" button downloads all assets, categorized. Scriptable via `bpy` asset browser API. Handles caching and updates. Identical features on both Patreon and Superhive.
- **Path B (API)**: Free public API (documented above). Query metadata, download on-demand via curl/wget. Load into Blender via standard `bpy.ops` or `.blend` file linking. No add-on dependency. We build the integration glue.

## Terms of Service

Free to use for any purpose, personal or commercial, forever. Assets are CC0 (no attribution required). Building on the live API requires a small "Powered by Poly Haven" credit. See: https://github.com/Poly-Haven/Public-API/blob/master/ToS.md

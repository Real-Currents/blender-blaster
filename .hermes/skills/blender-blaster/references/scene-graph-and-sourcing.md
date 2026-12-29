# Scene Graph and Asset Sourcing

**Current rule:** this is a general sourcing reference. For Lake Champlain, ignore every billboard/card suggestion below: the scene permanently forbids rectangular surfaces except the VideoPlane. Use coherent 3D vegetation at every distance and shoreline-bounded water/bed geometry. All Blender execution follows the one-GUI MCP rules in [mcp-scripting-rules.md](mcp-scripting-rules.md).

Created August 2026. Defines the intermediate representation between video/image analysis and Blender scene assembly, and the decision tree for where each scene element's assets come from.

## 1. Video Format Analysis — VR180 vs Narrow-FOV Stereographic

**PITFALL: never assume the source video format. Always inspect first.**

```bash
ffprobe -v quiet -print_format json -show_streams <video.mp4>
```

Key discriminators:

| Property | VR180 Fisheye | Narrow-FOV Stereographic |
|---|---|---|
| Horizontal FOV | ~180° | ~70-85° (24-28mm equivalent) |
| Projection | Equirectangular fisheye | Rectilinear (no barrel distortion) |
| Per-eye aspect | Landscape (e.g. 2048×2048) | Portrait (e.g. 1032×2208) |
| Stereo baseline | Wide (VR rig, 10-30cm+) | Narrow (~63mm, human IPD) |
| Blender camera | STEREO_3D fisheye (sensor_width=201.7mm) | Two perspective cameras, 63mm offset |
| SBS output | Native STEREO_3D (4096×2048) | Two perspective renders, composited SBS |

Example: Lake_Champlain_av1.mp4 is **narrow-FOV stereographic**: 2064×2208 SBS (1032×2208 per eye), 90fps, AV1, 27s duration. Rectilinear, no fisheye distortion, portrait per eye, natural depth parallax.

## 2. Scene Graph Schema

The scene graph is a typed, hierarchical, geospatially-anchored data structure. It is the **persistent state** between convergence iterations — not the `.blend` file.

```yaml
scene_graph:
  crs: "EPSG:32618"              # UTM Zone 18N
  camera_anchor: { e: 631195, n: 4895252, z_asl: 29.5 }
  
  camera:
    type: "stereo_perspective"    # or "vr180_fisheye"
    fov_h: 75                    # degrees (narrow-FOV) or 180 (VR180)
    baseline: 0.063               # meters (narrow) or wider (VR rig)
    orientation: { bearing, pitch, roll }  # derived from frame analysis
    output: "portrait_sbs"       # or "landscape_sbs" for VR180
    
  terrain:
    source: "dem_composite"       # NOT AI-generated
    demhf: { path, px_size: 5m, extent }
    srtm: { path, px_size: 30m, extent }
    blend: { type: "circular", radius, feather: 300m }
    material: "TerrainBryce"
    z_offset: 292.97             # computed from datum
    
  water:
    datum_z: 0                    # Blender Z=0 = lake surface ASL
    type: "ocean_modifier"
    params: { wave_scale: 0.10, choppiness: 0.15, wind: 2.5 }
    zones:
      - { name: "shoreline", depth: "0-2m", color: "olive-green", turbid: true }
      - { name: "mid", depth: "2-10m", color: "blue-grey", transitional: true }
      - { name: "deep", depth: "10m+", color: "cerulean-to-navy", opaque: true }
    
  objects:
    - name: "hero_stump"
      type: "foreground_prop"
      source: "ai_generated"      # Hunyuan 3D from image crop
      spatial: { distance_from_camera: "0-5m", position: "lower-left" }
      material: { type: "pbr_wood", weathered: true, wet: true }
      temporal: "static"
      
    - name: "dead_trees_cluster"
      type: "vegetation"
      source: "ai_generated"     # or library if Poly Haven has dead trees
      count: ~5
      spatial: { in_water: true, distance: "10-30m" }
      material: { bark: "grey-white", bare: true, no_foliage: true }
      
    - name: "wooden_dock"
      type: "man_made"
      source: "library"          # Poly Haven candidate
      spatial: { attached_to: "right_shore", extends_into: "water" }
      material: { wood: "weathered_grey", planks: true }
      
    - name: "distant_forest"
      type: "background"
      source: "structural_3d"     # instanced low-poly volumes; never cards in Lake Champlain
      spatial: { distance: "500m+", on: "far_hills" }
      material: { mix: "evergreen + dormant_deciduous" }
      
  environment:
    sky: { type: "clear", hdri_source: "poly_haven" }
    sun: { angle: "45-60°", color_temp: "5500-6500K", direction: "high-right" }
    atmosphere: { haze: "minimal" }
```

### Node Properties

Each node carries:
- **type**: procedural / scanned / ai_generated / library_sourced / dem_sourced
- **spatial**: world-space transform (UTM-anchored where possible, camera-relative otherwise)
- **material**: PBR shader + texture map references
- **temporal**: static / animated / parametric
- **lod**: detail level vs. distance from camera
- **source_status**: which backend provides this asset (and whether it's been fetched/loaded)

## 3. Asset Sourcing Decision Tree

For each scene graph node, after identifying what the object is:

```
Is this terrain/topography?
  → YES: DEM data (existing pipeline, see blender-blast-terrain skill)
  
Is this a common natural material or standard object?
  (wood, rock, water surface texture, sky HDRI, common vegetation)
  → YES: Poly Haven library (Path B API or Path A add-on)
  
Is this a unique, site-specific object?
  (specific stump, specific dock, distinctive tree shape)
  → YES: Hunyuan 3D via FAL AI (image-blast-3d skill)
  
Is this a dynamic surface?
  (water animation, wind effects)
  → YES: Procedural (Blender Ocean modifier, shader nodes)
  
Is this distant background?
  (far hills forest, horizon line)
  → YES: DEM-backed terrain and/or instanced structural 3D low-poly volumes
  → NEVER a billboard/card in Lake Champlain
```

## 4. Poly Haven Integration

### Path B — Public API (free, no dependency)

- API at `api.polyhaven.com`
- Query metadata, categories, download URLs programmatically
- Download on-demand via curl/wget
- Load into Blender via standard `bpy.ops` (import textures, link models)
- Full control, no add-on dependency
- We build the integration glue (a `blender-blast-library` sub-skill candidate)

### Path A — Blender Add-on (paid, Patreon/Superhive)

- GitHub: `Poly-Haven/polyhavenassets`
- Integrates into Blender's native Asset Browser
- "Fetch Assets" button downloads all assets, categorized
- Scriptable via `bpy` asset browser API
- Handles caching, updates automatically
- Add-on must be named exactly "Poly Haven" in Blender preferences
- Same features whether obtained via Superhive or Patreon

### Asset Types Available

- **HDRIs**: skies, environment lighting (clear sky, overcast, sunset, etc.)
- **Textures**: PBR materials with displacement/normal/roughness maps (wood, rock, mud, sand, foliage, etc.)
- **3D Models**: CC0 assets (rocks, trees, furniture, structures)
- All 1000+ assets are CC0 — no licensing restrictions

### Sourcing Priority for Lake Champlain Scene

1. **Terrain displacement**: already DEM-sourced (not Poly Haven)
2. **Water surface texture**: procedural Ocean modifier (not Poly Haven) — but Poly Haven water normal maps could supplement
3. **Wood materials** (dock, stump bark): Poly Haven scanned wood PBR textures
4. **Rock/stone** (lakebed, shoreline): Poly Haven rock textures and 3D models
5. **Sky HDRI**: Poly Haven clear sky HDRI matching the video's lighting
6. **Vegetation**: Poly Haven tree models (dead/dormant deciduous if available)
7. **Mud/shore terrain texture**: Poly Haven ground/mud/leaf-litter materials

## 5. DEM Cross-Referencing

### What the DEM Provides

Existing pipeline (see `blender-blast-terrain` skill):
- **DEMHF**: 5m resolution LiDAR-derived heightmap for near-shore (~30km × 30km)
- **SRTM**: 30m resolution for far terrain, cubicspline-upsampled
- **Composite**: unified heightmap with circular blend boundary, feathered 200-500m
- **Georeferenced**: UTM Zone 18N (EPSG:32618), camera anchor at (631195, 4895252)
- **JSON sidecar**: `{ z_min_m, z_max_m, z_range_m, px_size_m, nrow, ncol, xmin, xmax, ymin, ymax, crs }`
- **Water datum**: Lake surface ~29.5m ASL → Blender Z=0

### What DEM Cross-Referencing Enables

1. **Horizon verification**: Render terrain from camera UTM position → compare horizon line to video horizon. Match = camera orientation confirmed. Mismatch = adjust bearing/pitch.

2. **Water depth constraints**: DEM bathymetry at object positions tells us:
   - How tall the stump can be (roots must reach lakebed)
   - How deep dock pilings must go
   - Where the shoreline zone transitions (depth 0-2m)

3. **Geospatial anchoring**: Every object in the scene graph gets a real-world position estimate, not just a camera-relative offset. This makes the scene reproducible and verifiable.

4. **Objective convergence target**: Unlike AI-generated terrain (which has no ground truth), DEM-anchored terrain can be objectively compared to the video. Does the rendered horizon match? Does the shoreline slope match? These are binary checks, not subjective GLM judgments.

### What DEM Does NOT Provide

- Water surface dynamics (Ocean modifier handles this)
- Vegetation (trees, stump, forest — need AI or library)
- Man-made structures (dock — library or AI)
- Lighting (derived from video frame shadow analysis)
- Materials/textures (PBR from Poly Haven or procedural)
- Underwater topography in turbid zones (LiDAR may not penetrate — the video shows turbid shallow water)

## 6. Convergence Loop with Scene Graph

Traditional blaster convergence: render → GLM says X looks wrong → tweak parameters → re-render.

Scene graph convergence: render → GLM says X looks wrong → **update the scene graph node** → re-source if needed → re-assemble → re-render.

The graph is the persistent state. The `.blend` file is a derived artifact of the graph + the sourcing decisions at that iteration.

```
[1] Analyze reference video frames → populate/update scene graph
[2] For each node: check source is still appropriate, fetch if needed
[3] Assemble Blender scene from graph (MCP scripting)
[4] Render stereo output
[5] PSNR (motion check) + GLM (visual quality check)
[6] GLM feedback → identify which graph nodes need updating
[7] Update those nodes → go to [2]
```

This allows surgical changes: "the dock looks wrong" updates only the dock node's material/sourcing, not the entire scene rebuild.

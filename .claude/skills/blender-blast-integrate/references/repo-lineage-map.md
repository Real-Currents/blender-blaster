# Skill packaging and lineage (updated 2026-12-29)

## Current authoritative locations

The definitive Hermes skill is reached through:

```text
~/.hermes/skills/blender-blaster
→ /home/revlin/Projects/Currents/blender-blaster/.hermes/skills/blender-blaster/
```

This complete Claude Code package is reached through:

```text
~/.claude/skills/blender-blast-integrate
→ /home/revlin/Projects/Currents/blender-blaster/.claude/skills/blender-blast-integrate/
```

Both actual directories live inside the repo at
`/home/revlin/Projects/Currents/blender-blaster/`. The Claude package mirrors the
complete definitive set, including its domain subskills, references, scripts and
templates. Its top-level `SKILL.md` retains the Claude skill name
`blender-blast-integrate` and its `argument-hint`.

For compatibility with earlier integration sessions, the Claude package also keeps:

- `IMPROVEMENTS.md` at the root, identical in content to
  `references/integration-ledger.md`;
- `measure_footprint.py` at the root, identical to
  `scripts/measure_footprint.py`.

When updating the ledger or scorer, update the canonical copy in `references/` or
`scripts/` and refresh the root compatibility copy in the same operation.

## Historical lineage

The repo is also the **v1.0.0 ancestor**: a Node-packaged lineage (`package.json`,
`install.sh`, `worlds/lake-champlain/`) with its own domain-skill family. Version 2
consolidated the rulebook, added EdgeBench iterations 7–18 and the iteration 19
footage-tracing method, and absorbed `blender-vr180-render`.

The complete bundled subskill directories preserve domain detail and historical
references. They are included for completeness; where their instructions conflict
with the current top-level `SKILL.md`, the top-level rules win.

## Legacy conflicts to reject

- Any headless `blender -b`, background instance, port clone or replacement-GUI
  instruction is superseded by the one-GUI-through-MCP rule.
- Legacy Hermes one-shot/YOLO subprocess patterns are not current practice.
- Normal VR180 delivery uses native combined SBS, not separate eye sequences stitched
  afterwards.
- Lake Champlain forbids rectangular surfaces except the VideoPlane, regardless of
  older billboard/card examples.
- Rejected benchmark shortcuts such as random-depth foliage do not become valid when
  they appear in a historical script.

## Included domain material

The complete package includes Blender scene, terrain, water, material, import,
compose, render, batch-render, monitor and review skills; Image-Blaster provider
skills; render-fidelity analysis; and the former v1 scripts/templates. These provide
additional API quirks, render-state formats, resume machinery and failure diagnosis.

The current benchmark doctrine remains the consolidated references:
`integration-loop.md`, `integration-ledger.md`, `benchmark-techniques.md`,
`stereo-geometry.md`, `water-and-lakebed.md`, `vr180-render.md`,
`delivery-verification.md`, and `mcp-scripting-rules.md`.

## Audit-method rule

Compare doctrine and measured evidence, not just filenames or directory listings.
A shared name can hide divergent versions, while differently named packages can be
intentional mirrors. Verify symlinks with `readlink -f` and file equality with
checksums before claiming two paths are the same.

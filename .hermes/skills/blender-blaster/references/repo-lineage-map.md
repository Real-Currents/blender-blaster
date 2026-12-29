# Repo Lineage Map (audited 2026-12-29)

Relationship between the installed v2.0.0 skill and the repo at
`/home/revlin/Projects/Currents/blender-blaster/`. Established by reading
contents side by side, not filenames.

## Verdict

The repo is NOT a mirror of the installed skill and NOT an unrelated name-
alike. It is the **v1.0.0 ancestor**: a Node-packaged lineage (`package.json`,
`install.sh`, `worlds/lake-champlain/`) that ships its own complete skill
family at `.hermes/skills/blender-blaster/` — a v1.0.0 SKILL.md plus ~16
sub-skills (`blender-blast-scene/terrain/water/compose/render/review/...`,
seven `image-blast-*` provider skills) with ~1,800 lines of references.
v2.0.0 is a consolidation rewrite that absorbed v1's rulebook into a monolith,
added EdgeBench 7–18 material, and dropped the sub-skill scaffolding. Literal
file overlap is near zero (only `scripts/batch_render_vr180.py`, which lives
outside the repo's skill dir). But the doctrine carried forward nearly
verbatim: MCP wrapper/port 9876, `exec(compile())` payload pattern, GPU-safe
viewport rule, linked-module orphan trap, comp-Empty preservation invariant,
`sensor_width = 2 × r_edge` (201.7 mm), PSNR-moves / GLM-judges split,
fps-must-match-scene, delivery-vs-preview resolution, small-file-as-symptom.

## Repo assets never absorbed into v2 (candidate additions)

- **Cron self-termination rule** (v1 rule 19): recurring jobs must end after
  their work; LLM-driven ticks burn credits indefinitely; prefer
  `no_agent=true` shell scripts with done-markers.
- **Batch-render resume machinery**: `scripts/render_next_chunk.py`,
  `scripts/render_chunk_state.py`, `scripts/ocean_encode_upload_monitor.{py,sh}`
  and the `blender-blast-render/references/{batch-render-state-format.md (86 ln),
  session-handoff-via-state-db.md (92 ln)}` docs. v2 says "resumable MCP
  chunks" but carries no state format.
- **Per-domain references**: `blender-blast-batch-render/references/
  {blender-5x-api-quirks.md (282 ln), render-silent-failure-diagnosis.md (125 ln),
  final-encoding-pipeline.md (191 ln)}`, `blender-blast-render/references/
  {lake-champlain-scene-gaps.md, iter1-water-material-edits.md,
  water-reflection-fix.md, world-hdri-sync.md}`, `blender-blast-water/references/
  volume-water-technique.md`.

## Known doctrinal conflict

Repo v1 rule 15 instructs headless module-.blend edits via
`templates/edit_ocean_module.py`. v2 rule 1 forbids any headless Blender
(one-instance rule, 2025-11-14). If anything resurrects that template it now
violates current doctrine: route module edits through MCP in the GUI instance
instead. Treat the v1 template as superseded.

## Audit-method pitfall (from this session)

Comparing a skill against its claimed source repo by directory listing gives
wrong verdicts — the first pass concluded "two different things sharing a
name"; reading contents showed direct lineage. Always diff DOCTRINE (rules,
gotchas, thresholds carried forward?) not FILES (same paths?). A shared name
with divergent trees usually means a consolidation rewrite, not a fork.
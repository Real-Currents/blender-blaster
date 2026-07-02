#!/usr/bin/env bash
# Remove blender-blaster symlinks from ~/.claude

set -e

GLOBAL="$HOME/.claude"

echo "Removing blender-blaster symlinks from $GLOBAL"

for dir in "$GLOBAL/skills"/blender-blast-*/; do
  [ -L "$dir" ] && rm "$dir" && echo "  removed skills/$(basename "$dir")"
done

for f in "$GLOBAL/agents"/blender-blast-*.md; do
  [ -L "$f" ] && rm "$f" && echo "  removed agents/$(basename "$f")"
done

[ -L "$GLOBAL/rules/blender.md" ] && rm "$GLOBAL/rules/blender.md" && echo "  removed rules/blender.md"

echo "Done."

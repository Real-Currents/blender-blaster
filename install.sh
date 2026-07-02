#!/usr/bin/env bash
# Install blender-blaster skills, agents, and rules globally into ~/.claude
# Run from anywhere: bash /path/to/blender-blaster/install.sh

set -e

BB="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/.claude"
GLOBAL="$HOME/.claude"

mkdir -p "$GLOBAL/skills" "$GLOBAL/agents" "$GLOBAL/rules"

echo "Installing blender-blaster → $GLOBAL"

# Skills
for dir in "$BB/skills"/blender-blast-*/; do
  name="$(basename "$dir")"
  target="$GLOBAL/skills/$name"
  if [ -e "$target" ] || [ -L "$target" ]; then
    echo "  skip  skills/$name (already exists)"
  else
    ln -s "$dir" "$target"
    echo "  link  skills/$name"
  fi
done

# Agents
for f in "$BB/agents"/blender-blast-*.md; do
  name="$(basename "$f")"
  target="$GLOBAL/agents/$name"
  if [ -e "$target" ] || [ -L "$target" ]; then
    echo "  skip  agents/$name (already exists)"
  else
    ln -s "$f" "$target"
    echo "  link  agents/$name"
  fi
done

# Rules
target="$GLOBAL/rules/blender.md"
if [ -e "$target" ] || [ -L "$target" ]; then
  echo "  skip  rules/blender.md (already exists)"
else
  ln -s "$BB/rules/blender.md" "$target"
  echo "  link  rules/blender.md"
fi

echo ""
echo "Done. Skills, agents, and rules are now available in every Claude Code session."
echo "To uninstall, run: uninstall.sh"

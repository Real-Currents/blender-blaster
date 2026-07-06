#!/usr/bin/env bash
# Install blender-blaster skills, agents, and rules globally into ~/.claude and ~/.hermes
# Run from anywhere: bash /path/to/blender-blaster/install.sh

set -e

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BB_CLAUDE="$REPO/.claude"
BB_HERMES="$REPO/.hermes"
GLOBAL_CLAUDE="$HOME/.claude"
GLOBAL_HERMES="$HOME/.hermes"

mkdir -p "$GLOBAL_CLAUDE/skills" "$GLOBAL_CLAUDE/agents" "$GLOBAL_CLAUDE/rules"
mkdir -p "$GLOBAL_HERMES/skills"

echo "Installing blender-blaster → $HOME/.claude and $HOME/.hermes"
echo ""

# --- Claude: Skills -----------------------------------------------------------
for dir in "$BB_CLAUDE/skills"/blender-blast-*/; do
  name="$(basename "$dir")"
  target="$GLOBAL_CLAUDE/skills/$name"
  if [ -e "$target" ] || [ -L "$target" ]; then
    echo "  skip  .claude/skills/$name (already exists)"
  else
    ln -s "$dir" "$target"
    echo "  link  .claude/skills/$name"
  fi
done

# --- Claude: Agents -----------------------------------------------------------
for f in "$BB_CLAUDE/agents"/blender-blast-*.md; do
  name="$(basename "$f")"
  target="$GLOBAL_CLAUDE/agents/$name"
  if [ -e "$target" ] || [ -L "$target" ]; then
    echo "  skip  .claude/agents/$name (already exists)"
  else
    ln -s "$f" "$target"
    echo "  link  .claude/agents/$name"
  fi
done

# --- Claude: Rules ------------------------------------------------------------
target="$GLOBAL_CLAUDE/rules/blender.md"
if [ -e "$target" ] || [ -L "$target" ]; then
  echo "  skip  .claude/rules/blender.md (already exists)"
else
  ln -s "$BB_CLAUDE/rules/blender.md" "$target"
  echo "  link  .claude/rules/blender.md"
fi

# --- Hermes: Skill set --------------------------------------------------------
HERMES_TARGET="$GLOBAL_HERMES/skills/blender-blaster"
if [ -L "$HERMES_TARGET" ]; then
  existing="$(readlink "$HERMES_TARGET")"
  if [ "$existing" = "$BB_HERMES/skills/blender-blaster" ]; then
    echo "  skip  .hermes/skills/blender-blaster (already linked from this repo)"
  else
    echo "  warn  .hermes/skills/blender-blaster points elsewhere: $existing"
  fi
elif [ -e "$HERMES_TARGET" ]; then
  echo "  warn  .hermes/skills/blender-blaster already exists (not a symlink); leaving untouched"
else
  ln -s "$BB_HERMES/skills/blender-blaster" "$HERMES_TARGET"
  echo "  link  .hermes/skills/blender-blaster"
fi

echo ""
echo "Done. Skills, agents, and rules are now available in every session."
echo "To uninstall, run: ./uninstall.sh"

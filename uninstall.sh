#!/usr/bin/env bash
# Uninstall blender-blaster symlinks from ~/.claude and ~/.hermes
# Only removes links that point back to this repo; leaves other files untouched.

set -e

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BB_CLAUDE="$REPO/.claude"
BB_HERMES="$REPO/.hermes"
GLOBAL_CLAUDE="$HOME/.claude"
GLOBAL_HERMES="$HOME/.hermes"

echo "Uninstalling blender-blaster links from $HOME/.claude and $HOME/.hermes"
echo ""

remove_if_linked() {
  local target="$1"
  if [ -L "$target" ]; then
    local src
    src="$(readlink "$target")"
    if [[ "$src" == "$REPO"* ]]; then
      rm "$target"
      echo "  remove  $target"
    else
      echo "  keep    $target (points elsewhere)"
    fi
  elif [ -e "$target" ]; then
    echo "  keep    $target (not a symlink)"
  fi
}

# --- Claude: Skills -----------------------------------------------------------
if [ -d "$BB_CLAUDE/skills" ]; then
  for dir in "$BB_CLAUDE/skills"/blender-blast-*/; do
    name="$(basename "$dir")"
    remove_if_linked "$GLOBAL_CLAUDE/skills/$name"
  done
fi

# --- Claude: Agents -----------------------------------------------------------
if [ -d "$BB_CLAUDE/agents" ]; then
  for f in "$BB_CLAUDE/agents"/blender-blast-*.md; do
    name="$(basename "$f")"
    remove_if_linked "$GLOBAL_CLAUDE/agents/$name"
  done
fi

# --- Claude: Rules ------------------------------------------------------------
remove_if_linked "$GLOBAL_CLAUDE/rules/blender.md"

# --- Hermes: Skill set --------------------------------------------------------
remove_if_linked "$GLOBAL_HERMES/skills/blender-blaster"

echo ""
echo "Done. blender-blaster links removed."

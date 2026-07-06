#!/bin/bash
# batch-render-chain-monitor.sh — Credit-safe render chain monitor (no_agent=true).
# Zero LLM token cost per invocation. Polls render_batch_state.json and frame disk.
# If render is done, exits silently (empty stdout = no message).
# If still rendering, sends milestone updates to Discord via hermes send (no LLM).
# When render completes, marks state "done", reports to Discord, touches done-marker.
#
# Cron job setup:
#   cronjob(action='create', no_agent=True, schedule='*/3 * * * *',
#           script='batch-render-chain-monitor.sh', deliver='local')
#
# CRITICAL: This script NEVER spawns an LLM session. It cannot burn credits.
# If the state file says "done" or the done-marker exists, it exits silently
# (empty stdout = no message delivered).
#
# The done-marker (/tmp/batch_render_chain_done) ensures that after the render
# is complete, every subsequent cron tick is an instant silent exit — no tokens,
# no API calls, no credit burn. This is the fix for the credit-exhaustion bug
# observed 2026-07-06 where an LLM-driven cron kept firing every 3 minutes
# after the render was done, burning all OpenRouter credits.

set -euo pipefail

STATE_FILE="<path_to_render_batch_state.json>"
DONE_MARKER="/tmp/batch_render_chain_done"
DISCORD_TARGET="discord:#general"

# ── Already processed? Stay silent (empty stdout = no message) ──────────
if [ -f "$DONE_MARKER" ]; then
    exit 0
fi

# ── Read state file ─────────────────────────────────────────────────────
if [ ! -f "$STATE_FILE" ]; then
    exit 0
fi

STATUS=$(python3 -c "import json; print(json.load(open('$STATE_FILE')).get('status',''))" 2>/dev/null || echo "")
CURRENT_FRAME=$(python3 -c "import json; print(json.load(open('$STATE_FILE')).get('current_frame',0))" 2>/dev/null || echo "0")
TOTAL_FRAMES=$(python3 -c "import json; print(json.load(open('$STATE_FILE')).get('total_frames',0))" 2>/dev/null || echo "0")
RENDER_DIR=$(python3 -c "import json; print(json.load(open('$STATE_FILE')).get('render_dir',''))" 2>/dev/null || echo "")

# ── If render is done, stay silent ──────────────────────────────────────
if [ "$STATUS" = "done" ]; then
    touch "$DONE_MARKER"
    exit 0
fi

# ── Check progress on disk ─────────────────────────────────────────────
FRAME_COUNT=$(ls "$RENDER_DIR"/frame_*.png 2>/dev/null | wc -l || echo "0")

# Milestone markers (one-shot each)
MILESTONE_50="/tmp/render_milestone_50"
MILESTONE_75="/tmp/render_milestone_75"
MILESTONE_90="/tmp/render_milestone_90"
M50=$((TOTAL_FRAMES * 50 / 100))
M75=$((TOTAL_FRAMES * 75 / 100))
M90=$((TOTAL_FRAMES * 90 / 100))

if [ "$FRAME_COUNT" -ge "$M90" ] && [ ! -f "$MILESTONE_90" ]; then
    PCT=$((FRAME_COUNT * 100 / TOTAL_FRAMES))
    hermes send --to "$DISCORD_TARGET" "Render progress: ${PCT}% (${FRAME_COUNT}/${TOTAL_FRAMES}). Almost there!" 2>/dev/null || true
    touch "$MILESTONE_90"
    exit 0
elif [ "$FRAME_COUNT" -ge "$M75" ] && [ ! -f "$MILESTONE_75" ]; then
    PCT=$((FRAME_COUNT * 100 / TOTAL_FRAMES))
    hermes send --to "$DISCORD_TARGET" "Render progress: ${PCT}% (${FRAME_COUNT}/${TOTAL_FRAMES}). Three-quarters done." 2>/dev/null || true
    touch "$MILESTONE_75"
    exit 0
elif [ "$FRAME_COUNT" -ge "$M50" ] && [ ! -f "$MILESTONE_50" ]; then
    PCT=$((FRAME_COUNT * 100 / TOTAL_FRAMES))
    hermes send --to "$DISCORD_TARGET" "Render progress: ${PCT}% (${FRAME_COUNT}/${TOTAL_FRAMES}). Halfway there!" 2>/dev/null || true
    touch "$MILESTONE_50"
    exit 0
fi

# ── Check if render just completed ─────────────────────────────────────
if [ "$FRAME_COUNT" -ge "$TOTAL_FRAMES" ]; then
    python3 -c "
import json
with open('$STATE_FILE', 'r') as f:
    s = json.load(f)
s['status'] = 'done'
with open('$STATE_FILE', 'w') as f:
    json.dump(s, f, indent=2)
" 2>/dev/null || true

    # Encoding is NOT done here — too slow for 3-min no_agent timeout.
    # Trigger encoding + Discord delivery from the agent session.
    hermes send --to "$DISCORD_TARGET" "Render complete: all $TOTAL_FRAMES frames on disk. Encoding + delivery should be triggered from the agent session." 2>/dev/null || true
    touch "$DONE_MARKER"
    echo "RENDER_COMPLETE: all $TOTAL_FRAMES frames. Encoding should be run from agent session."
    exit 0
fi

# ── Still rendering, no milestone crossed — stay silent ────────────────
exit 0

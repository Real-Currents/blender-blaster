# Programmatic Session Handoff via state.db

## When to Use

When an autonomous pipeline (cron job, background script) needs to transfer a CLI session to a messaging platform (Discord, Telegram, etc.) after completing work — for example, after a long render finishes and the report+video are delivered, the user asked to "transfer this conversation to Discord" so they can continue chatting there.

## Problem

The `/handoff <platform>` slash command only works in an interactive CLI session — it needs the REPL to set the handoff state and block-poll for completion. A `no_agent` cron script or background terminal can't invoke it.

## Solution

Write the handoff state directly to `state.db`. The gateway's handoff watcher (a background loop in the gateway service) polls for `handoff_state='pending'` rows and processes them independently of the CLI.

### How It Works

1. `/handoff discord` in the CLI calls `SessionDB.request_handoff(session_id, platform)`, which executes:
   ```sql
   UPDATE sessions
   SET handoff_state = 'pending', handoff_platform = ?, handoff_error = NULL
   WHERE id = ? AND (handoff_state IS NULL OR handoff_state IN ('completed', 'failed'))
   ```
2. The gateway watcher loop calls `SessionDB.list_pending_handoffs()` periodically, picks up the row, and runs `switch_session` to transfer the session to the platform's home channel.
3. The CLI polls `get_handoff_state()` until it sees `completed` or `failed`, then exits.

### Programmatic Equivalent (from a shell script)

```bash
SESSION_ID="<session_id>"  # from `hermes sessions list`
STATE_DB="$HOME/.hermes/state.db"

python3 -c "
import sqlite3
db = sqlite3.connect('$STATE_DB')
cur = db.execute(
    \"UPDATE sessions SET handoff_state='pending', handoff_platform='discord', handoff_error=NULL \"
    \"WHERE id=? AND (handoff_state IS NULL OR handoff_state IN ('completed','failed'))\",
    ('$SESSION_ID',)
)
db.commit()
db.close()
if cur.rowcount > 0:
    print('Handoff requested — gateway will transfer session to Discord.')
else:
    print('Handoff already in flight or session not found.')
"
```

### Prerequisites

- The gateway must be running (`hermes gateway status` → active)
- The target platform must be configured with a home channel
- The session ID must exist in `state.db` (i.e., the session has had at least one message flushed)
- The session must NOT be currently in an active agent turn (the gateway will reject handoff if the agent is running — but since this is triggered from a cron script, the original CLI session is idle)

### Finding the Session ID

```bash
hermes sessions list
```

Look for the session title or the most recent CLI session. The ID looks like `20260702_101743_609386`.

### Integration in Autonomous Delivery Scripts

Add this as the final step after all delivery (report + video) is sent:

```bash
# After all Discord messages are sent...
# Hand off the CLI session so the user can continue chatting on Discord
SESSION_ID="<session_id>"
STATE_DB="$HOME/.hermes/state.db"
python3 -c "
import sqlite3
db = sqlite3.connect('$STATE_DB')
db.execute(
    \"UPDATE sessions SET handoff_state='pending', handoff_platform='discord', handoff_error=NULL \"
    \"WHERE id=? AND (handoff_state IS NULL OR handoff_state IN ('completed','failed'))\",
    ('$SESSION_ID',)
)
db.commit()
db.close()
"
```

### Caveats

- The gateway watcher has its own polling interval (typically seconds). The handoff isn't instant — allow 5-30 seconds.
- If the CLI session is still running (agent in a turn), the gateway may reject the handoff. The script should run after the agent's work is complete.
- The session's full conversation history transfers to the platform — the user gets context continuity.
- After handoff, the CLI session ends. The user can resume it from the platform or with `hermes --resume <session_id>`.
- This is an internal API — the `state.db` schema could change across Hermes versions. Verify with `hermes_state.py` source if the SQL stops working.

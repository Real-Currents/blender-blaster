#!/usr/bin/env python3
"""
Cost-monitor wrapper for Hermes one-shot subprocess.
Tracks OpenRouter spend and kills the process when approaching budget.

Usage: python3 cost_monitor_wrapper.py <budget_usd> <hermes command...>
"""

import subprocess
import sys
import time
import os
import json
import urllib.request
import urllib.error
import signal
import datetime

BUDGET_USD = float(sys.argv[1])
KILL_THRESHOLD = BUDGET_USD * 0.95  # Kill at 95% of budget
WARN_THRESHOLD = BUDGET_USD * 0.75  # Warn at 75%
HERMES_CMD = sys.argv[2:]

# OpenRouter pricing for z-ai/glm-5.3
PRICE_INPUT_PER_M = 1.40    # $/1M input tokens
PRICE_OUTPUT_PER_M = 4.40   # $/1M output tokens
PRICE_CACHE_PER_M = 0.26    # $/1M cached input tokens

# Get API key — try env first (inherited from parent Hermes process), then .env
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
if not OPENROUTER_API_KEY or OPENROUTER_API_KEY == "***":
    # Try loading from .env (uncommented lines only)
    env_path = os.path.expanduser("~/.hermes/.env")
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line.startswith("OPENROUTER_API_KEY=") and not line.startswith("#"):
                    OPENROUTER_API_KEY = line.split("=", 1)[1].strip().strip('"').strip("'")
                    break

LOG_FILE = "/tmp/hermes_cost_monitor.log"

def log(msg):
    ts = datetime.datetime.now().isoformat()
    with open(LOG_FILE, "a") as f:
        f.write(f"[{ts}] {msg}\n")
    print(f"[cost-monitor] {msg}", flush=True)

def get_openrouter_usage():
    """Query OpenRouter credits endpoint for remaining balance."""
    if not OPENROUTER_API_KEY or OPENROUTER_API_KEY == "***":
        log("No OPENROUTER_API_KEY available — cannot query spend")
        return None
    try:
        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/credits",
            headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}"}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
            return data.get("data", {})
    except Exception as e:
        log(f"Failed to query OpenRouter: {e}")
        return None

# Record starting balance
start_balance = get_openrouter_usage()
start_credits = float(start_balance.get("total_credits", 0)) if start_balance else 0
start_usage = float(start_balance.get("total_usage", 0)) if start_balance else 0
start_available = start_credits - start_usage

log(f"Budget: ${BUDGET_USD:.2f} | Kill at: ${KILL_THRESHOLD:.2f} | Warn at: ${WARN_THRESHOLD:.2f}")
log(f"OpenRouter starting balance: ${start_available:.2f} (credits={start_credits}, usage={start_usage})")
log(f"API key found: {bool(OPENROUTER_API_KEY) and OPENROUTER_API_KEY != '***'}")
log(f"Launching: {' '.join(HERMES_CMD)}")

# Start the process
proc = subprocess.Popen(
    HERMES_CMD,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    preexec_fn=os.setsid  # New process group so we can kill children too
)

start_time = time.time()
warned = False
check_interval = 30  # Check every 30 seconds (less aggressive)

while True:
    retcode = proc.poll()
    if retcode is not None:
        elapsed = time.time() - start_time
        log(f"Process exited with code {retcode} after {elapsed:.1f}s")
        # Read any remaining output
        stdout = proc.stdout.read().decode(errors='replace')
        stderr = proc.stderr.read().decode(errors='replace')
        if stdout:
            print(stdout)
        if stderr:
            print(f"[stderr] {stderr}", file=sys.stderr)
        # Final cost report
        end_balance = get_openrouter_usage()
        if end_balance:
            end_available = float(end_balance.get("total_credits", 0)) - float(end_balance.get("total_usage", 0))
            spent = start_available - end_available
            log(f"Final spend: ${spent:.4f} (started=${start_available:.2f}, ended=${end_available:.2f})")
        else:
            log("Could not retrieve final balance from OpenRouter API")
        sys.exit(retcode)

    # Check cost
    time.sleep(check_interval)

    current = get_openrouter_usage()
    if current:
        current_available = float(current.get("total_credits", 0)) - float(current.get("total_usage", 0))
        spent = start_available - current_available
        pct = (spent / BUDGET_USD) * 100 if BUDGET_USD > 0 else 0
        log(f"Spent so far: ${spent:.4f} / ${BUDGET_USD:.2f} budget ({pct:.1f}%)")

        if spent >= KILL_THRESHOLD:
            log(f"*** BUDGET EXCEEDED — killing process (spent ${spent:.4f} >= ${KILL_THRESHOLD:.2f}) ***")
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            time.sleep(3)
            if proc.poll() is None:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            log("Process killed.")
            sys.exit(137)  # 128 + SIGKILL

        if spent >= WARN_THRESHOLD and not warned:
            log(f"*** WARNING: Approaching budget limit (${spent:.4f} / ${BUDGET_USD:.2f}) ***")
            warned = True
    else:
        # API failed — log elapsed time as fallback
        elapsed = time.time() - start_time
        log(f"OpenRouter API unavailable, elapsed: {elapsed:.0f}s")

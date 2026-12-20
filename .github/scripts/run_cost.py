"""Writes what an agent run cost to the job summary, so usage can be judged from real runs.

Claude Code's result message carries the cost it estimates for the run, on a subscription too. With
no execution file - the agent step was skipped or never started - this writes nothing and succeeds.
"""

import json
import os
import sys

path = os.environ.get("EXECUTION_FILE", "")
summary = os.environ.get("GITHUB_STEP_SUMMARY", "")
if not path or not os.path.exists(path):
    sys.exit(0)

with open(path) as f:
    messages = json.load(f)
results = [m for m in messages if isinstance(m, dict) and m.get("type") == "result"]
if not results:
    sys.exit(0)

r = results[-1]
line = (
    f"| {os.environ.get('GITHUB_JOB', '')} | ${r.get('total_cost_usd', 0):.2f} | "
    f"{r.get('num_turns', '?')} | {r.get('duration_ms', 0) / 60000:.1f} |"
)
print(line)
if summary:
    with open(summary, "a") as f:
        f.write("| Job | Cost (USD, estimated) | Turns | Minutes |\n|---|---|---|---|\n" + line + "\n")

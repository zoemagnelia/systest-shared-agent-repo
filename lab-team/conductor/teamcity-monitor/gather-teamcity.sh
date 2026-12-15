#!/usr/bin/env bash
# Read-only TeamCity gather for Maldini's cycle. Refreshes the per-lab queue json,
# then writes a human-readable snapshot to latest-teamcity.txt. Sources the token
# read-only; never echoes it.
D="$HOME/.local/share/agent-deck/conductor/teamcity-monitor"
set -a
# shellcheck disable=SC1091
source "$HOME/lab-team/teamcity.env" 2>/dev/null
set +a
cd "$HOME/lab-team" || exit 1
python3 teamcity-queue.py >/dev/null 2>&1   # refresh per-lab counts (5-min poller's script)
python3 "$D/gather_tc.py" > "$D/latest-teamcity.txt" 2>&1

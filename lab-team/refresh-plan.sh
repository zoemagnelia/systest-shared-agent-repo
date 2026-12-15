#!/bin/bash
# Hourly data-only refresh of nightly-plan.json (Tonight's plan) from the live
# TeamCity queue. No narrative dispatch -- gather_nightly_plan.py carries the
# last narrative forward. The full pre-window cycle (run-nightly-plan.sh, 21:30)
# still refreshes the narrative.
set -a; . "$HOME/lab-team/teamcity.env"; set +a
export TEAMCITY_URL TEAMCITY_TOKEN
D="$HOME/.local/share/agent-deck/conductor/teamcity-monitor"
python3 "$D/gather_nightly_plan.py"
# Attach fm_ids to the finished builds now in nightly-plan.json, mirroring the
# 21:30 run-nightly-plan.sh step, so finished runs picked up on the HOURLY
# refresh also carry FM tags -- not just once per daily cycle. Read-only against
# the current results.db (no fresh ingest here; that stays in run-nightly-report.sh).
python3 "$D/attach_fm_ids.py" "$HOME/lab-team/webroot/nightly-plan.json"

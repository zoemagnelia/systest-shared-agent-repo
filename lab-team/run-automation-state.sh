#!/usr/bin/env bash
# run-automation-state.sh — refresh webroot/automation-state.json for the dashboard badge (Option D)
set -a; source "$HOME/lab-team/teamcity.env" 2>/dev/null; set +a
python3 "$HOME/lab-team/automation_state.py" >> "$HOME/lab-team/automation-state.log" 2>&1

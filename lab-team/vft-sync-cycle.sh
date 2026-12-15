#!/usr/bin/env bash
# vft-sync-cycle.sh — daily VFT reporting-drift check, DURABLE publish.
# Built 2026-10-15 by lab-project-manager (task: surface VFT reporting drift on the dashboard).
#
# Pattern (same as run-activity-cycle.sh): the generator WRITES the state file, we publish the
# FILE to the webroot on freshness + validity — NOT the flaky `session send --wait` capture.
#
# vft_sync_check.py (lab-automation, READ-ONLY) runs vft_report_check() per lab and writes
#   ~/lab-team/state/vft_sync.{json,md}. SSH is resolved internally (id_ed25519), like
#   all_labs_functions.py — the script has no --key flag (only --out-dir / --strict).
set -u
PY="$HOME/venvs/itl_venv/bin/python"
CHECK="$HOME/repos/git.na.joby.aero/lab-automation/vft_sync_check.py"
STATE="$HOME/lab-team/state"
WEB="$HOME/lab-team/webroot"
LOG="$HOME/lab-team/vft-sync-cron.log"
JSON="$STATE/vft_sync.json"
MD="$STATE/vft_sync.md"

ts(){ date '+%Y-%m-%d %H:%M:%S %Z'; }

BEFORE=0; [ -f "$JSON" ] && BEFORE=$(stat -c %Y "$JSON")

# Read-only fleet check; drift is reported in the data (exit 0 on write). Never --strict here
# (a WARN/ERROR must not stop the publish — surfacing it is the whole point).
"$PY" "$CHECK" --out-dir "$STATE" >/dev/null 2>>"$LOG"
RC=$?

NOW=0; [ -f "$JSON" ] && NOW=$(stat -c %Y "$JSON")
# Valid = JSON refreshed this run, non-trivial, and the md table has a status token.
if [ "$NOW" -gt "$BEFORE" ] \
   && [ -s "$JSON" ] \
   && grep -q '"labs"' "$JSON" \
   && grep -qE '\| (OK|WARN|ERROR) \|' "$MD" 2>/dev/null; then
  cp "$JSON" "$WEB/vft_sync.json" 2>/dev/null || true
  cp "$MD"   "$WEB/vft_sync.md"   2>/dev/null || true
  echo "$(ts) PUBLISHED vft_sync.{json,md} (check rc=$RC)" >> "$LOG"
else
  echo "$(ts) PUBLISH SKIPPED — vft_sync not freshly/validly written (rc=$RC before=$BEFORE now=$NOW); left webroot untouched" >> "$LOG"
fi

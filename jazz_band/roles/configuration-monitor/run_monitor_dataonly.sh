#!/usr/bin/env bash
# Lab configuration monitor — DATA LAYER only.
# Runs monitor.py (Jira fetch + snapshot diff + writes reports/db/ and state/)
# independently of any Claude session or Remote Control. No Claude, no tokens,
# no permission scope. The live dashboard is pushed separately by a running
# Claude session's sync-only cron (ArtifactData is session-only).
set -uo pipefail

ROLE_DIR="/home/zoe.magnelia/jazz_band/roles/configuration-monitor"
LOG="$ROLE_DIR/state/cron.log"
LOCK="$ROLE_DIR/state/cron.lock"

cd "$ROLE_DIR" || exit 1

# Serialize runs: a slow run must never overlap the next tick or a reboot run.
exec 9>"$LOCK"
if ! flock -n 9; then
  echo "$(date -u +%FT%TZ) SKIP: previous run still holding lock" >>"$LOG"
  exit 0
fi

echo "$(date -u +%FT%TZ) START monitor.py (data only)" >>"$LOG"
/usr/bin/python3 -I monitor.py >>"$LOG" 2>&1
rc=$?
echo "$(date -u +%FT%TZ) END monitor.py rc=$rc" >>"$LOG"
exit "$rc"

#!/usr/bin/env bash
# Starts the dashboard web server, guarded so only one instance runs.
# Used both at @reboot (via crontab) and for a manual start.
set -uo pipefail

ROLE_DIR="/home/zoe.magnelia/jazz_band/roles/configuration-monitor"
LOG="$ROLE_DIR/state/web.log"
LOCK="$ROLE_DIR/state/web.lock"

cd "$ROLE_DIR" || exit 1

# Hold an exclusive lock for the life of the server; a second start exits quietly.
exec 9>"$LOCK"
if ! flock -n 9; then
  echo "$(date -u +%FT%TZ) web server already running; not starting another" >>"$LOG"
  exit 0
fi

echo "$(date -u +%FT%TZ) starting dashboard web server" >>"$LOG"
exec /usr/bin/python3 -I "$ROLE_DIR/server.py" >>"$LOG" 2>&1

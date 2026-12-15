#!/usr/bin/env bash
# datasette-launch.sh — start the S4SYSV Datasette explorer on :2901 if not already running.
# Read-only exploration of ~/lab-team/s4sysv-store.db. Idempotent (safe from cron @reboot
# and a periodic keep-alive). Logs to ~/lab-team/datasette.log.
set -u
HOME_DIR="$HOME"
DB="$HOME_DIR/lab-team/s4sysv-store.db"
META="$HOME_DIR/lab-team/datasette-metadata.json"
BIN="$HOME_DIR/lab-team/datasette-venv/bin/datasette"
LOG="$HOME_DIR/lab-team/datasette.log"
PORT=2901

if curl -s -o /dev/null -m 4 "http://127.0.0.1:$PORT/-/versions"; then
  exit 0   # already up
fi
# not running (or wedged) — kill any stale instance then (re)start
pkill -f "datasette serve $DB" 2>/dev/null || true
sleep 1
# setsid + </dev/null fully detaches so it survives the launching ssh session closing
setsid "$BIN" serve "$DB" \
  -h 0.0.0.0 -p "$PORT" \
  --metadata "$META" \
  --setting sql_time_limit_ms 9000 \
  --setting facet_time_limit_ms 4000 \
  --setting max_returned_rows 2000 \
  --setting default_page_size 50 \
  --cors \
  </dev/null >> "$LOG" 2>&1 &
echo "$(date) datasette (re)started on :$PORT" >> "$LOG"

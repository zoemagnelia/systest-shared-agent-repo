#!/usr/bin/env bash
# send-to-conductor.sh <session> "<message>"
# Durable Supervisor->conductor send via agent-deck's --queue: a background worker
# delivers the message when the target is idle, at-most-once, status-tracked. Avoids
# the live-composer collision / cron contention that bare or --defer-if-busy sends hit.
# Waits for the queued send to land (or fail) and reports the outcome.
set -uo pipefail
SESSION="${1:?usage: send-to-conductor.sh <session> <message>}"
MSG="${2:?usage: send-to-conductor.sh <session> <message>}"
export PATH="$HOME/.local/bin:$PATH"
out="$(agent-deck session send "$SESSION" "$MSG" --queue 2>&1)"; echo "$out"
sid="$(printf '%s' "$out" | grep -oE '[0-9A-Z]{26}' | head -1)"
[ -z "$sid" ] && { echo "send-to-conductor: no send_id returned (queue send failed)"; exit 1; }
for i in $(seq 1 30); do
  st="$(agent-deck session send-status "$sid" 2>&1 | head -1)"
  case "$st" in
    *landed*)  echo "DELIVERED (landed) sid=$sid"; exit 0;;
    *failed*)  echo "FAILED (nothing typed - safe to resend) sid=$sid"; exit 2;;
    *settled*) echo "SETTLED (typed/submitted, not re-typed) sid=$sid"; exit 0;;
  esac
  sleep 8
done
echo "TIMEOUT waiting to land; last: $st  (check: agent-deck session send-status $sid)"; exit 3

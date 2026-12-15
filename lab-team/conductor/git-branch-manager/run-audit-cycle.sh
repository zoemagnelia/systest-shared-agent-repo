#!/usr/bin/env bash
# run-audit-cycle.sh — scheduled (cron) Git Branch Manager cycle (team-aware).
# DURABLE PUBLISH (2026-09-26): the agent WRITES its report to $OUT as its deliverable;
# we publish that FILE on freshness+validity, instead of gating on the flaky
# `agent-deck session send --wait` chat capture (which failed every cycle with
# "turn identity not established" / hung on long report turns, freezing the page 8 days).
export PATH="$HOME/.local/bin:$PATH"
D="$HOME/.local/share/agent-deck/conductor/git-branch-manager"
BB="$HOME/lab-team/state"
OUT="$BB/git-fleet.md"
mkdir -p "$D/reports" "$BB"
STAMP="$(date +%Y%m%d_%H%M)"
"$D/audit.sh" >/dev/null 2>&1
PEER="(no lab-activity.md yet)"
[ -f "$BB/lab-activity.md" ] && PEER="$(cat "$BB/lab-activity.md")"
agent-deck session start git-branch-manager >/dev/null 2>&1 || true
sleep 5
BEFORE=0; [ -f "$OUT" ] && BEFORE=$(stat -c %Y "$OUT")
MSG="SCHEDULED AUDIT ($(date '+%Y-%m-%d %H:%M %Z')). First read ./MEMORY.md for context, then Read ./latest-audit.txt and produce your Git Branch Manager report in your standardized fixed-schema format. WRITE the report directly to the file $OUT (overwrite it; begin with a one-line '# git-fleet.md — updated ...' header, and include a '## NEED' section). Cross-check per-host state against ~/lab-team/webroot/git-fleet-live.json instead of re-probing. Consult the peer blackboard below and do NOT recommend git ops on any lab marked BUSY. Read-only: recommend, do not execute.

--- Peer blackboard: lab-project-manager latest (lab-activity.md) ---
$PEER
--- end peer state ---"
# Fire the turn; detect completion by a fresh file write (the --wait capture is unreliable).
agent-deck session send git-branch-manager "$MSG" --queue >/dev/null 2>&1
FRESH=0
for i in $(seq 1 24); do
  sleep 15
  NOW=0; [ -f "$OUT" ] && NOW=$(stat -c %Y "$OUT")
  if [ "$NOW" -gt "$BEFORE" ]; then FRESH=1; sleep 2; break; fi
done
SIZE=0; [ -f "$OUT" ] && SIZE=$(stat -c %s "$OUT")
if [ "$FRESH" -eq 1 ] && [ "$SIZE" -gt 300 ] && grep -qiE "NEED" "$OUT"; then
  cp "$OUT" "$HOME/lab-team/webroot/git-fleet.md" 2>/dev/null || true
  cp "$OUT" "$D/reports/report_$STAMP.md" 2>/dev/null || true
  echo "$(date) PUBLISHED git-fleet.md from fresh file write (size=$SIZE)" >> "$D/cron.log"
else
  echo "$(date) PUBLISH SKIPPED — git-fleet.md not freshly written this cycle (fresh=$FRESH size=$SIZE); left existing page untouched" >> "$D/cron.log"
fi

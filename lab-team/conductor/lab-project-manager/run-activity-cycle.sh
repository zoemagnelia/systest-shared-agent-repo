#!/usr/bin/env bash
# run-activity-cycle.sh — scheduled (cron) Lab Project Manager cycle.
# DURABLE PUBLISH (2026-09-26): the agent WRITES its report to $OUT as its deliverable;
# we publish that FILE on freshness + validity (contains [STATUS] and >=3 lab names),
# instead of gating on the flaky `agent-deck session send --wait` chat capture.
export PATH="$HOME/.local/bin:$PATH"
D="$HOME/.local/share/agent-deck/conductor/lab-project-manager"
BB="$HOME/lab-team/state"
OUT="$BB/lab-activity.md"
mkdir -p "$D/reports" "$BB"
STAMP="$(date +%Y%m%d_%H%M)"
"$D/activity.sh" >/dev/null 2>&1
# Publish the per-lab schedule + AMS-token section to the dashboard Schedules page (unchanged).
{ echo "# Lab schedules — updated $(date '+%Y-%m-%d %H:%M %Z') by lab-project-manager (auto, every 30 min 09:00-21:30)"; echo; sed -n '/2. SCHEDULE/,/4. MAINTENANCE/p' "$D/latest-activity.txt" | sed '$d'; } > "$HOME/lab-team/webroot/schedules.txt" 2>/dev/null || true
PEER="(no git-fleet.md yet)"
[ -f "$BB/git-fleet.md" ] && PEER="$(cat "$BB/git-fleet.md")"
agent-deck session start lab-project-manager >/dev/null 2>&1 || true
sleep 5
BEFORE=0; [ -f "$OUT" ] && BEFORE=$(stat -c %Y "$OUT")
MSG="SCHEDULED ACTIVITY RUN ($(date '+%Y-%m-%d %H:%M %Z')). First read ./MEMORY.md for context, then Read ./latest-activity.txt and produce your Lab Project Manager report in your standardized fixed-schema format. WRITE the report directly to the file $OUT (overwrite it; begin with a one-line '# lab-activity.md — updated ...' header, then a line starting with [STATUS]; include all 5 labs and a '## NEED' section). Do NOT restate the full schedule (link to the dashboard Schedules tab); note only schedule drift. Read-only: recommend, do not execute.

--- Peer blackboard: git-branch-manager latest (git-fleet.md) ---
$PEER
--- end peer state ---"
agent-deck session send lab-project-manager "$MSG" --queue >/dev/null 2>&1
FRESH=0
for i in $(seq 1 24); do
  sleep 15
  NOW=0; [ -f "$OUT" ] && NOW=$(stat -c %Y "$OUT")
  if [ "$NOW" -gt "$BEFORE" ]; then FRESH=1; sleep 2; break; fi
done
SIZE=0; [ -f "$OUT" ] && SIZE=$(stat -c %s "$OUT")
LABS=$(grep -oE "scitl1|scitl2|critl|itl1|mcl" "$OUT" 2>/dev/null | sort -u | wc -l)
if [ "$FRESH" -eq 1 ] && [ "$SIZE" -gt 300 ] && grep -q "\[STATUS\]" "$OUT" && [ "$LABS" -ge 3 ]; then
  cp "$OUT" "$HOME/lab-team/webroot/lab-activity.md" 2>/dev/null || true
  cp "$OUT" "$D/reports/report_$STAMP.md" 2>/dev/null || true
  echo "$(date) PUBLISHED lab-activity.md from fresh file write (size=$SIZE labs=$LABS)" >> "$D/cron.log"
else
  echo "$(date) PUBLISH SKIPPED — lab-activity.md not freshly written/valid this cycle (fresh=$FRESH size=$SIZE labs=$LABS); left existing page untouched" >> "$D/cron.log"
fi

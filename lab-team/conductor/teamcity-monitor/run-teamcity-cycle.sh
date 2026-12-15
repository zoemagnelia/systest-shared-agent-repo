#!/usr/bin/env bash
# run-teamcity-cycle.sh — scheduled TeamCity Monitor cycle. Gather a read-only snapshot,
# dispatch Maldini via --queue (no live composer), and confirm the cycle ran by polling
# Maldini's own deliverable (state/teamcity.md), which it writes during its turn.
export PATH="$HOME/.local/bin:$PATH"
D="$HOME/.local/share/agent-deck/conductor/teamcity-monitor"
BB="$HOME/lab-team/state/teamcity.md"
mkdir -p "$D/reports"
STAMP="$(date +%Y%m%d_%H%M)"

"$D/gather-teamcity.sh" >/dev/null 2>&1

agent-deck session start teamcity-monitor >/dev/null 2>&1 || true
sleep 5
BEFORE=0; [ -f "$BB" ] && BEFORE=$(stat -c %Y "$BB")
MSG="SCHEDULED TEAMCITY MONITOR RUN ($(date '+%Y-%m-%d %H:%M %Z')). First read ./CLAUDE.md and follow it (role, POLICY, memory, failure-playbook, TEAM.md). Then Read $D/latest-teamcity.txt — the fresh read-only snapshot — and produce your run-health report:
- per-lab status (queued/running/passed/failed, trend across the nightly window),
- classify each new/active failure as SETUP-ABORT (route Gattuso) / REAL TEST FAILURE (route Ronaldinho+Buffon, include the failing test name + first traceback line) / CI-CONFIG (your lane),
- flag any schedule-vs-cron-agent mismatches (e.g. scitl1 schedule enabled but cron agent-start disabled -> builds strand),
- if you learned a NEW distinct failure signature, append a terse entry to ~/lab-team/failure-playbook.md and file a Kata ticket.
WRITE your findings to ~/lab-team/state/teamcity.md (this is your deliverable -- overwrite it) and append durable learnings to ~/lab-team/memory/teamcity-monitor.md. READ-ONLY: recommend, do not execute. End with NEED: lines for anything needing approval."
agent-deck session send teamcity-monitor "$MSG" --queue >/dev/null 2>&1

FRESH=0
for i in $(seq 1 30); do
  sleep 10
  NOW=0; [ -f "$BB" ] && NOW=$(stat -c %Y "$BB")
  if [ "$NOW" -gt "$BEFORE" ]; then FRESH=1; break; fi
done
if [ "$FRESH" -eq 1 ]; then
  echo "$(date) teamcity cycle: state/teamcity.md freshly written by Maldini" >> "$D/cron.log"
else
  echo "$(date) teamcity cycle: state/teamcity.md NOT freshly written this cycle (fresh=$FRESH) -- left as-is" >> "$D/cron.log"
fi

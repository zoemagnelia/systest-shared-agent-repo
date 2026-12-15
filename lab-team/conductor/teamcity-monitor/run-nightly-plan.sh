#!/usr/bin/env bash
# run-nightly-plan.sh — gather nightly-plan.json, then Maldini WRITES a plan narrative
# to a file which we inject into the JSON. Durable publish: fire via --queue (no live
# composer), poll the narrative FILE for a fresh write, then inject. No --wait capture.
export PATH="$HOME/.local/bin:$PATH"
D="$HOME/.local/share/agent-deck/conductor/teamcity-monitor"
set -a; source "$HOME/lab-team/teamcity.env" 2>/dev/null; set +a
mkdir -p "$D/reports"
STAMP="$(date +%Y%m%d_%H%M)"
NARR="$D/latest-plan-narrative.txt"

python3 "$D/gather_nightly_plan.py" > "$D/reports/plan_$STAMP.log" 2>&1
python3 "$D/attach_fm_ids.py" ~/lab-team/webroot/nightly-plan.json >> "$D/reports/plan_$STAMP.log" 2>&1

agent-deck session start teamcity-monitor >/dev/null 2>&1 || true
sleep 5
BEFORE=0; [ -f "$NARR" ] && BEFORE=$(stat -c %Y "$NARR")
MSG="NIGHTLY PLAN dispatch ($(date '+%Y-%m-%d %H:%M %Z')). nightly-plan.json is \"Today's runs\": a live view of the CURRENT 9am->9am cycle. labs[lab].nightly/.continuous each = {passed,failed,running,queued,builds}, builds[] mixing state:\"finished\"|\"running\"|\"queued\" chronologically (finished oldest->newest, then running, then queued). Read that file, then WRITE a SHORT plan narrative (3-6 sentences, plain prose, NO preamble) DIRECTLY TO THE FILE $NARR (overwrite it) -- do NOT reply in chat, just write the file. Cover: what already ran today and how it went (pass/fail), what's running now, what's queued for tonight, anything to watch (scitl1 stranded-queue schedule-vs-cron mismatch, known flaky areas), and any NEED. Base it on nightly-plan.json + your memory/playbook; no live queries needed."
agent-deck session send teamcity-monitor "$MSG" --queue >/dev/null 2>&1

FRESH=0
for i in $(seq 1 30); do
  sleep 10
  NOW=0; [ -f "$NARR" ] && NOW=$(stat -c %Y "$NARR")
  if [ "$NOW" -gt "$BEFORE" ]; then FRESH=1; sleep 1; break; fi
done
SIZE=0; [ -f "$NARR" ] && SIZE=$(stat -c %s "$NARR")
if [ "$FRESH" -eq 1 ] && [ "$SIZE" -gt 20 ] && ! grep -qiE '^error|never confirmed|not ready|API Error' "$NARR"; then
  cp "$NARR" "$D/reports/plan_narrative_$STAMP.txt"
  python3 - "$NARR" <<'PY'
import json, os, sys
p = os.path.expanduser("~/lab-team/webroot/nightly-plan.json")
d = json.load(open(p)); d["narrative"] = open(sys.argv[1]).read().strip()
json.dump(d, open(p, "w"), indent=2); print("narrative injected")
PY
  echo "$(date) nightly-plan published + narrative injected from file (size=$SIZE)" >> "$D/cron.log"
else
  echo "$(date) nightly-plan published; narrative NOT freshly written this cycle (fresh=$FRESH size=$SIZE) -- left prior narrative" >> "$D/cron.log"
fi

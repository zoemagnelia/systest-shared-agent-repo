#!/usr/bin/env bash
# run-nightly-report.sh — gather nightly-report.json, then Maldini WRITES a report
# narrative to a file which we inject into the JSON. Durable publish via --queue + file poll.
export PATH="$HOME/.local/bin:$PATH"
D="$HOME/.local/share/agent-deck/conductor/teamcity-monitor"
set -a; source "$HOME/lab-team/teamcity.env" 2>/dev/null; set +a
mkdir -p "$D/reports"
STAMP="$(date +%Y%m%d_%H%M)"
NARR="$D/latest-report-narrative.txt"

python3 "$D/gather_nightly_report.py" > "$D/reports/report_$STAMP.log" 2>&1
INGEST_SINCE="$(date -d '4 days ago' +%Y-%m-%d 2>/dev/null || date -v-4d +%Y-%m-%d)"
python3 ~/lab-team/analytics/ingest.py --since "$INGEST_SINCE" >> "$D/reports/report_$STAMP.log" 2>&1
python3 "$D/attach_fm_ids.py" >> "$D/reports/report_$STAMP.log" 2>&1
python3 "$D/export_failure_modes.py" >> "$D/reports/report_$STAMP.log" 2>&1

agent-deck session start teamcity-monitor >/dev/null 2>&1 || true
sleep 5
BEFORE=0; [ -f "$NARR" ] && BEFORE=$(stat -c %Y "$NARR")
MSG="NIGHTLY REPORT dispatch ($(date '+%Y-%m-%d %H:%M %Z')). Write Maldini's improved S4SYSV FEATURE-HEALTH report (critical-vs-noise lens) DIRECTLY TO THE FILE $NARR (overwrite it) -- do NOT reply in chat, just write the file; then keep state/teamcity.md in sync (the blackboard is your working copy, this file is what the dashboard shows via nightly-report.json.narrative). DATA: lead from ~/lab-team/webroot/s4sysv-rollup.json last_night (authoritative per-lab aggregate; by_lab/by_subsystem each carry the feat_clean/feature critical-tests-clean block + newly_clean), and classify per-scenario fails against ~/lab-team/webroot/s4sysv-tests.json classes (critical/scaffolding/review/excluded + syst); resolve SaaS scenario ids from the build property env.FLIGHT_SCRIPT_FILE; pull failing-test names read-only (testOccurrences, status:FAILURE) to split each Failing build by class. The nightly-report.json labs[] two-mode block (nightly/continuous) stays as the structured data; the NARRATIVE is where the feature-health lens lives. FORMAT: Fleet headline = N critical-tests-clean (pct) = X Ready / Y Failing / Z Never ran; then PER LAB (every lab that ran): critical-tests-clean rate + Ready/Failing/Never ran, then REAL BREAKS = the Failing scenarios critical-first, most-broken first (name the lead failing CRITICAL test; show the excluded/scaffolding noise alongside but de-emphasized; note cross-lab repeats). SEPARATE the noise (excluded/harness families, scaffolding, lab_configuration setup-aborts, IGNORED) -- never let it dominate. CELEBRATE newly-clean (newly_clean.raw/feature). End with ROUTING + NEED lines (SETUP-ABORT / lab_configuration -> Gattuso; REAL TEST FAILURE -> Ronaldinho+Buffon; CI-CONFIG -> your lane/Rashad). Also include the small DATA-QUALITY WATCH from nightly-report.json data_quality.no_verification (standing, 2026-10-20): the count + the SCRIPTED-FLIGHT list (the concern), and EXPLICITLY flag changes.new / changes.resolved (a scripted-flight test gaining a verify = good; a NEW scripted-flight no-verify appearing = flag to Ronaldinho/Adrian); hardware-emulation ones are EXPECTED, mention lightly. NO Kata for these (visibility only). A lab with zero builds = DARK coverage gap (infra), not a feature result. LABELS (display only, JSON keys like feat_clean/verified_ready unchanged): critical-tests-clean (the critical/review tests ran+passed) / scenario-clean (every test passed) / Ready / Failing / Never ran -- do NOT use the word verification. Also do normal bookkeeping: Kata + playbook ONLY for a NEW distinct failure signature or a real CI-CONFIG/safety bug (standing no-Kata-for-automation-results rule). Read-only on TeamCity and all labs throughout."
agent-deck session send teamcity-monitor "$MSG" --queue >/dev/null 2>&1

FRESH=0
for i in $(seq 1 36); do
  sleep 10
  NOW=0; [ -f "$NARR" ] && NOW=$(stat -c %Y "$NARR")
  if [ "$NOW" -gt "$BEFORE" ]; then FRESH=1; sleep 1; break; fi
done
SIZE=0; [ -f "$NARR" ] && SIZE=$(stat -c %s "$NARR")
if [ "$FRESH" -eq 1 ] && [ "$SIZE" -gt 20 ] && ! grep -qiE '^error|never confirmed|not ready|API Error' "$NARR"; then
  cp "$NARR" "$D/reports/report_narrative_$STAMP.txt"
  python3 - "$NARR" <<'PY'
import json, os, sys
p = os.path.expanduser("~/lab-team/webroot/nightly-report.json")
d = json.load(open(p)); d["narrative"] = open(sys.argv[1]).read().strip()
json.dump(d, open(p, "w"), indent=2); print("narrative injected")
PY
  echo "$(date) nightly-report published + narrative injected from file (size=$SIZE)" >> "$D/cron.log"
else
  echo "$(date) nightly-report published; narrative NOT freshly written this cycle (fresh=$FRESH size=$SIZE) -- left prior narrative" >> "$D/cron.log"
fi

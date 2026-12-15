#!/usr/bin/env bash
# s4sysv-pipeline.sh — full refresh of the S4SYSV data layer, then bounce Datasette so it
# re-reads the rebuilt store. Order: metrics (cmd=all: catalogue + ingest + enrich + rollup)
# -> tests (classify) + runtotals -> coverage (authored-vs-run) -> releases (usid->release date from docs) -> datasette restart.
# flock-guarded by the cron caller. Logs to ~/lab-team/s4sysv-pipeline.log.
set -u
cd "$HOME/lab-team" || exit 1
export PATH="$HOME/.local/bin:$PATH"
L="$HOME/lab-team/s4sysv-pipeline.log"
echo "===== $(date '+%F %T %Z') pipeline start =====" >> "$L"
/usr/bin/python3 s4sysv-metrics.py   >> "$L" 2>&1 ; echo "[metrics  rc=$?]" >> "$L"
# store-only steps (no TeamCity): per-scenario test classification -> webroot/s4sysv-tests.json, run totals ->
# webroot/s4sysv-runtotals.json; they run even if the metrics step could not reach TeamCity
/usr/bin/python3 s4sysv-metrics.py tests     >> "$L" 2>&1 ; echo "[tests    rc=$?]" >> "$L"
/usr/bin/python3 s4sysv-metrics.py runtotals >> "$L" 2>&1 ; echo "[runtotals rc=$?]" >> "$L"
/usr/bin/python3 s4sysv-coverage.py  >> "$L" 2>&1 ; echo "[coverage rc=$?]" >> "$L"
/usr/bin/python3 s4sysv-releases.py  >> "$L" 2>&1 ; echo "[releases rc=$?]" >> "$L"
# push the rebuilt store to Databricks main.system_test: incremental (results append + builds/classes reload)
set -a; . "$HOME/lab-team/secrets/extra-secrets.env" 2>/dev/null || true; set +a
/usr/bin/python3 s4sysv_databricks_sync.py incremental --execute >> "$L" 2>&1 ; echo "[databricks rc=$?]" >> "$L"
# per-build verdicts (critical-scenarios-clean / verification-run / disposition) -> s4sysv_build_verdicts (full reload of the store window)
/usr/bin/python3 s4sysv_build_verdicts.py --days 0 --execute >> "$L" 2>&1 ; echo "[verdicts rc=$?]" >> "$L"
# bounce datasette so it picks up the rebuilt store + any schema (v_results) change
pkill -f "datasette serve $HOME/lab-team/s4sysv-store.db" 2>/dev/null || true
sleep 2
"$HOME/lab-team/datasette-launch.sh"
sleep 5   # give datasette time to bind before we log its status
echo "===== $(date '+%F %T %Z') pipeline done (datasette: $(curl -s -o /dev/null -w %{http_code} http://127.0.0.1:2901/-/versions)) =====" >> "$L"

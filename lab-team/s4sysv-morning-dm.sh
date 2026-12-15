#!/bin/bash
# Morning S4SYSV DM. Waits for the 08:20 pipeline to finish (so last_night is
# this morning cycle), sources the Slack token, then DMs the summary.
# Lands before 08:40 because the pipeline run is short; flock -w bounds the wait.
/usr/bin/flock -w 600 /tmp/s4sysv-pipeline.lock true 2>/dev/null
set -a; [ -f "$HOME/lab-team/secrets/extra-secrets.env" ] && . "$HOME/lab-team/secrets/extra-secrets.env"; set +a
cd "$HOME/lab-team" && /usr/bin/python3 s4sysv-morning-dm.py >> "$HOME/lab-team/s4sysv-morning-dm.log" 2>&1

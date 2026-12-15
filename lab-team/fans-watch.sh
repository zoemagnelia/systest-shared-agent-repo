#!/usr/bin/env bash
# Watch maint-scitl2's lab_control.log for the fans-low FIRE (now that fping detection works).
# Catches: "ESCs powered up (absent->present)", "fans-low OK/skipped/busy", "ESCs powered down".
# Exits on the first such event (or after ~2h). Line-count baseline => no integer-parse bugs.
H="itl.service@10.1.187.202"
OPT="-i $HOME/.ssh/id_ed25519 -o BatchMode=yes -o ConnectTimeout=12 -o StrictHostKeyChecking=no"
LOG='~/Documents/lab_config_reports/lab_control.log'
base=$(ssh $OPT "$H" "wc -l < $LOG 2>/dev/null"); base=${base//[^0-9]/}; base=${base:-0}
echo "fans-watch armed $(date): baseline lab_control.log lines=$base"
for i in $(seq 1 120); do
  new=$(ssh $OPT "$H" "tail -n +$((base+1)) $LOG 2>/dev/null | grep -iE 'powered up|fans-low|turn_low'")
  if [ -n "$new" ]; then
    echo "===== FANS EVENT poll $i $(date) ====="
    echo "$new"
    ssh $OPT "$H" 'echo "--- state ---"; cat /run/lab-control/lab_control_state.json; echo "--- newest turn_low_esc_fans log ---"; f=$(ls -t ~/Documents/lab_config_reports/turn_low_esc_fans*.log 2>/dev/null | head -1); echo "file=$f mtime=$(stat -c %y "$f" 2>/dev/null)"; tail -25 "$f" 2>/dev/null'
    exit 0
  fi
  sleep 60
done
echo "no fans-low fire in ~2h $(date); no ESC power cycle yet"

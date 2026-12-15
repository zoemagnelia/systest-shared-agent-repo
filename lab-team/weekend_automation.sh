#!/bin/bash
# weekend_automation.sh — toggle the 08:30 TeamCity-agent STOP on the scitl sim PCs.
#
# DEFAULT (resting) state is the normal DAILY stop:  30 8 * * *  (stops every morning,
# incl. weekends, so manual-lab testing at 08:30 works any day).
#
# Run this ON-DEMAND when you want a weekend's automation queues to run to completion:
#   weekend_automation.sh disable   -> gate the stop to weekdays only (30 8 * * 1-5);
#                                       the agent then runs THROUGH Sat/Sun.
#   weekend_automation.sh restore   -> put the daily stop back (30 8 * * *)  <-- the default.
#   weekend_automation.sh status    -> show the current stop line on each lab.
#
# It is NOT wired into any cron/automation — nothing runs it for you. After a weekend run,
# remember to `restore` (or ask the Supervisor to), otherwise weekends keep skipping the stop.
# Context: lab-team#cceh. Applies to scitl1 + scitl2 (critl runs the agent continuously; itl has none).
set -uo pipefail

MODE="${1:-status}"
case "$MODE" in disable|restore|status) ;; *) echo "usage: $0 disable|restore|status"; exit 2;; esac

SIM_IPS=(10.1.186.64 10.1.187.64)
SIM_NAMES=(scitl1 scitl2)

REMOTE='
set -uo pipefail
MODE="$1"
DAILY="30 8 * * * /usr/bin/systemctl stop teamcity-agent.service"
WKDY="30 8 * * 1-5 /usr/bin/systemctl stop teamcity-agent.service"
cur=$(sudo -n crontab -l -u root 2>/dev/null | grep -i "systemctl stop teamcity-agent" || true)
if [ -z "$cur" ]; then echo "  ERROR: no teamcity stop line found / sudo -n failed"; exit 0; fi
if [ "$MODE" = "status" ]; then echo "  current: $cur"; exit 0; fi
if ! sudo -n crontab -l -u root > /tmp/rc.bak 2>/dev/null; then echo "  ERROR: cannot read root cron"; exit 0; fi
if [ "$MODE" = "disable" ]; then
  sed "s#^30 8 \* \* \* /usr/bin/systemctl stop teamcity-agent.service#30 8 * * 1-5 /usr/bin/systemctl stop teamcity-agent.service#" /tmp/rc.bak > /tmp/rc.new
  want="$WKDY"
else
  sed "s#^30 8 \* \* 1-5 /usr/bin/systemctl stop teamcity-agent.service#30 8 * * * /usr/bin/systemctl stop teamcity-agent.service#" /tmp/rc.bak > /tmp/rc.new
  want="$DAILY"
fi
if [ -s /tmp/rc.new ] && [ "$(wc -l </tmp/rc.new)" = "$(wc -l </tmp/rc.bak)" ] && grep -qF "$want" /tmp/rc.new; then
  sudo -n crontab -u root - < /tmp/rc.new
  echo "  OK: $(sudo -n crontab -l -u root | grep -i "systemctl stop teamcity-agent")"
else
  echo "  SANITY CHECK FAILED - NO CHANGE (still: $cur)"
fi
'

echo "weekend_automation: mode=$MODE"
for i in "${!SIM_IPS[@]}"; do
  echo "=== ${SIM_NAMES[$i]} (${SIM_IPS[$i]}) ==="
  ssh -o ConnectTimeout=8 "joby@${SIM_IPS[$i]}" bash -s "$MODE" <<< "$REMOTE"
done

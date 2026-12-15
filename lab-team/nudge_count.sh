#!/bin/bash
# Box-side helper: report (or tail) PSU-watchdog nudge events on scitl1/scitl2.
# Kept on the box so the local watcher avoids nested Windows->box->sim quoting.
EVG='$HOME/Documents/lab_config_reports/fix_psu/events-*.ndjson'
SOPT='-o BatchMode=yes -o StrictHostKeyChecking=no -o ConnectTimeout=8'
c() { ssh $SOPT "$1" "cat $EVG 2>/dev/null | grep -c nudge" 2>/dev/null; }
t() { ssh $SOPT "$1" "cat $EVG 2>/dev/null | tail -8" 2>/dev/null; }
case "${1:-count}" in
  count) s1=$(c joby@10.1.186.64); s2=$(c joby@10.1.187.64); echo "${s1:-NA} ${s2:-NA}";;
  tail1) t joby@10.1.186.64;;
  tail2) t joby@10.1.187.64;;
esac

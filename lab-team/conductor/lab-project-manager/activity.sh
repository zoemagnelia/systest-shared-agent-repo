#!/usr/bin/env bash
# activity.sh — READ-ONLY situational-awareness gatherer for lab-project-manager.
# Per-lab: loaded SW (--lab-sw-status), schedule (show_lab_schedule.sh), live timers/activity, ledger.
# Mutates nothing.
set -uo pipefail
REPO="$HOME/repos/git.na.joby.aero/lab-automation"
KEY="$HOME/.ssh/id_ed25519"
PY="$HOME/venvs/itl_venv/bin/python"
SELFDIR="$(cd "$(dirname "$0")" && pwd)"
OUT="$SELFDIR/latest-activity.txt"
SSHO="-o BatchMode=yes -o ConnectTimeout=8 -o StrictHostKeyChecking=accept-new"

labs="scitl1 scitl2 critl itl1"
maint_scitl1="itl.service@10.1.186.202"
maint_scitl2="itl.service@10.1.187.202"
maint_critl="itl.service@10.29.96.202"
maint_itl1="itl.service@10.21.132.202"
mcl_host="joby.testgeneral@10.14.45.13"

{
  echo "===== LAB PROJECT MANAGER ACTIVITY $(date "+%Y-%m-%d %H:%M %Z") ====="
  echo
  echo "########## 1. LOADED SOFTWARE PER LAB (build tag + USID) ##########"
  ( cd "$REPO" && NO_COLOR=1 "$PY" all_labs_functions.py --lab-sw-status --key "$KEY" 2>&1 )
  echo
  echo "########## 2. SCHEDULE + LIVE ACTIVITY PER LAB ##########"
  echo "NOTE: crontab owner differs by PC. Maint PC: itl.service crontab (crontab -e, NOT sudo). Sim PC: root's crontab (sudo crontab -e)."
  for lab in $labs; do
    eval "host=\$maint_$lab"
    echo "===== $lab (maint: $host) ====="
    echo "--- combined schedule (both PCs, via show_lab_schedule.sh) ---"
    timeout 70 ssh $SSHO "$host" 'cd ~/Documents/lab-automation/scheduler 2>/dev/null && NO_COLOR=1 ./show_lab_schedule.sh 2>&1 | sed -n "/Combined schedule/,\$p"' 2>&1 || echo "(schedule query failed)"
    echo "--- systemd user timers (maint) ---"
    timeout 25 ssh $SSHO "$host" 'XDG_RUNTIME_DIR=/run/user/$(id -u) systemctl --user list-timers --all --no-pager 2>&1 | grep -iE "software|flight|fcc|NEXT|timers listed" | head -12' 2>&1 || echo "(timers n/a)"
    echo "--- active run_itl / software_update? (maint) ---"
    timeout 20 ssh $SSHO "$host" 'out=$(pgrep -af "run_itl|software_update|flight_config_loader" 2>/dev/null | grep -vE "pgrep|grep"); echo "${out:-none-running}"' 2>&1
    case $lab in scitl1) simhost=joby@10.1.186.64;; scitl2) simhost=joby@10.1.187.64;; critl) simhost=joby@10.29.96.64;; itl1) simhost=joby@10.21.132.64;; *) simhost=;; esac
    echo "--- teamcity-agent live state (sim: $simhost) ---"
    [ -n "$simhost" ] && timeout 15 ssh $SSHO "$simhost" 'a=$(systemctl is-active teamcity-agent 2>/dev/null); n=$(pgrep -c -f "BuildAgent|teamcity-agent|/opt/teamcity" 2>/dev/null); echo "is-active=${a:-unknown} agent-procs=${n:-0} => $([ "$a" = active ] && echo ARMED/RUNNING || echo OFF)"' 2>&1 || echo "(agent check failed)"
    echo
  done
  echo "===== mcl (single PC: $mcl_host) ====="
  timeout 25 ssh $SSHO "$mcl_host" 'echo "--- crontab ---"; crontab -l 2>/dev/null | grep -vE "^#|^$" | head -20; echo "--- timers ---"; XDG_RUNTIME_DIR=/run/user/$(id -u) systemctl --user list-timers --all --no-pager 2>&1 | head -8; echo "--- active? ---"; out=$(pgrep -af "run_itl|software_update" 2>/dev/null | grep -vE "pgrep|grep"); echo "${out:-none-running}"' 2>&1 || echo "(mcl query failed)"
  echo
  echo "########## 3. VFT VERSION PER LAB ##########"
  python3 "$HOME/lab-team/vft_versions.py" 2>&1 || echo "(vft query failed)"
  echo
  echo "########## 3.4 TICKET LEDGER open/closed-today/aging via kata CLI, MCP-independent ##########"
  python3 "$HOME/lab-team/ticket_gather.py" 2>&1 || echo "ticket gather failed"
  echo
  echo "########## 3.5 AMS VAULT TOKEN (shared jira-ams-ro; refresh: ~/lab-team/refresh-ams-tokens.sh) ##########"
  VA="https://vault.common.di.joby.aero"
  # Check ALL FOUR AMS sim PCs, not just scitl1: a manual `vault login`+ams-update
  # on any one lab silently forks it onto its own token/expiry (2026-10-01 critl).
  min_days=""; accs=""; any_bad=0
  for t in "scitl1 joby@10.1.186.64" "scitl2 joby@10.1.187.64" "critl joby@10.29.96.64" "itl1 joby@10.21.132.64"; do
    lab=${t%% *}; host=${t#* }
    tj=$(timeout 20 ssh -n $SSHO "$host" "VAULT_ADDR=$VA vault token lookup -format=json" 2>/dev/null)
    if [ -z "$tj" ]; then echo "  $lab: !! TOKEN EXPIRED/MISSING or host unreachable"; any_bad=1; continue; fi
    parsed=$(printf '%s' "$tj" | "$PY" -c 'import sys,json;d=json.load(sys.stdin)["data"];print(d.get("ttl",0), d.get("expire_time","?"), (d.get("accessor") or "?")[:8])' 2>/dev/null)
    ttl=$(printf '%s' "$parsed" | cut -d" " -f1); exp=$(printf '%s' "$parsed" | cut -d" " -f2); acc=$(printf '%s' "$parsed" | cut -d" " -f3)
    if [ -z "${ttl:-}" ]; then echo "  $lab: !! could not parse token TTL"; any_bad=1; continue; fi
    days=$(( ttl / 86400 ))
    echo "  $lab: ${days}d left (expires ${exp}) [acc ${acc}]"
    accs="$accs $acc"
    if [ -z "$min_days" ] || [ "$days" -lt "$min_days" ]; then min_days="$days"; fi
    [ "$days" -lt 7 ] && any_bad=1
  done
  uniq_accs=$(printf '%s\n' $accs | grep -v '^$' | sort -u | wc -l)
  if [ "${uniq_accs:-0}" -gt 1 ]; then
    echo "!! AMS TOKEN DIVERGENCE -- the labs are NOT on the same token (accessors differ:${accs} ). Cause: a manual 'vault login'+ams-update on a lab overwrites its shared token. Re-unify by re-running ~/lab-team/refresh-ams-tokens.sh (one login, fans out to all 4)."
    any_bad=1
  fi
  if [ "$any_bad" = "1" ]; then
    echo "!! AMS TOKEN REFRESH DUE (a lab is <7d/expired/missing/diverged; min ${min_days:-?}d) -> tell Rashad to run ~/lab-team/refresh-ams-tokens.sh (one login, fans out to all 4 AMS labs: scitl1 scitl2 critl itl1)"
  fi
  echo
  echo "########## 3.7 ENV CONSISTENCY (fleet .env drift; secret-safe, mcl-exempt) ##########"
  ENVOUT=$(timeout 90 bash "$HOME/lab-team/env-consistency-check.sh" 2>&1)
  echo "$ENVOUT" | grep -iE "^ENV (DRIFT|OK)" || echo "(no ENV summary line)"
  echo "$ENVOUT" | tail -55
  echo
  echo "########## 4. MAINTENANCE LEDGER ##########"
  cat "$SELFDIR/maintenance-ledger.md" 2>/dev/null || echo "(no ledger)"
  echo
  echo "===== END ACTIVITY ====="
} > "$OUT" 2>&1
echo "Activity written to $OUT"

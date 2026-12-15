#!/bin/bash
# clear-conductors.sh -- daily context hygiene for the SCHEDULED agent-deck
# conductor sessions (Maldini/Puyol/Pirlo). Each persists all durable knowledge
# to MEMORY.md / state/*.md / the failure playbook / Kata every cycle, so the
# in-session transcript is disposable working memory. Left unmanaged it grows
# until agent-deck's send layer times out ("turn identity not established") --
# which stalled the 2026-09-23 nightly report at ~846k tokens. Runs 08:00 daily,
# before the 09:00 conductor activity, so each starts the day lean (and Maldini's
# 09:00 report runs on a fresh session instead of a bloated one).
# Only clears IDLE sessions; skips anything mid-task. DRY_RUN=1 logs, no send.
# On-demand agents (tester/software-developer) are intentionally NOT auto-cleared
# here -- the Supervisor clears those when their task is done.
export PATH="$HOME/.local/bin:$PATH"
LOG="$HOME/lab-team/clear-conductors.log"
TARGETS="teamcity-monitor git-branch-manager lab-project-manager"
ts(){ date '+%Y-%m-%d %H:%M:%S %Z'; }
for name in $TARGETS; do
  tsession=$(tmux list-sessions -F '#{session_name}' 2>/dev/null | grep -iE "agentdeck_(conductor-)?${name}_" | head -1)
  if [ -z "$tsession" ]; then echo "$(ts) $name: no tmux session, skip" >> "$LOG"; continue; fi
  st=$(agent-deck session show "$name" 2>/dev/null | grep -i 'Status:' | tr -s ' ')
  pane=$(tmux capture-pane -p -t "$tsession:0" 2>/dev/null)
  if echo "$pane" | grep -qiE 'esc to interrupt'; then
    echo "$(ts) $name: busy (esc-to-interrupt in pane), skip" >> "$LOG"; continue
  fi
  if ! echo "$st" | grep -qi 'waiting'; then
    echo "$(ts) $name: status not idle ($st), skip" >> "$LOG"; continue
  fi
  if [ "${DRY_RUN:-0}" = "1" ]; then
    echo "$(ts) $name: DRY_RUN -- would /clear ($tsession, $st)" >> "$LOG"; continue
  fi
  tmux send-keys -t "$tsession:0" '/clear'; sleep 1
  tmux send-keys -t "$tsession:0" Enter
  echo "$(ts) $name: /clear sent ($tsession)" >> "$LOG"
done

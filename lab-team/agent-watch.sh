#!/usr/bin/env bash
# Watch agent-deck sessions until each either FINISHES or BLOCKS on an
# interactive prompt. Written 2026-09-17 after Ronaldinho sat blocked on an
# MCP tool-approval prompt for ~10 min while a finish-only poll loop saw
# nothing wrong: a blocked agent and a working agent look identical if you
# only watch for "running -> waiting".
#
# Usage: agent-watch.sh [--interval N] [--max N] <session> [<session> ...]
set -u
export PATH="$HOME/.local/bin:$PATH"
INTERVAL=30; MAX=40
while [[ "${1:-}" == --* ]]; do
  case "$1" in
    --interval) INTERVAL="$2"; shift 2 ;;
    --max)      MAX="$2";      shift 2 ;;
    *) echo "unknown flag $1" >&2; exit 2 ;;
  esac
done
SESSIONS=("$@")
[[ ${#SESSIONS[@]} -eq 0 ]] && { echo "usage: agent-watch.sh [--interval N] [--max N] <session>..." >&2; exit 2; }

tmux_target() { tmux ls -F '#{session_name}' 2>/dev/null | grep -E "^agentdeck_(conductor-)?$1_" | head -1; }

# signatures that mean "this agent is waiting on a human, not thinking"
BLOCKED_RE='Do you want to proceed\?|New MCP server found|new MCP servers found|Enter to confirm|Press up to edit queued messages|Enable selected'

declare -A done_ seen_
for s in "${SESSIONS[@]}"; do done_[$s]=0; seen_[$s]=0; done

for ((i=1; i<=MAX; i++)); do
  sleep "$INTERVAL"
  for s in "${SESSIONS[@]}"; do
    [[ "${done_[$s]}" == 1 ]] && continue
    st=$(agent-deck session show "$s" 2>/dev/null | grep -i status | head -1)
    tgt=$(tmux_target "$s")
    pane=""
    [[ -n "$tgt" ]] && pane=$(tmux capture-pane -p -S -40 -t "$tgt" 2>/dev/null)

    if [[ -n "$pane" ]] && echo "$pane" | grep -qE "$BLOCKED_RE"; then
      done_[$s]=1
      echo "######## $s : BLOCKED ON A PROMPT (poll $i) -- needs a human ########"
      echo "$pane" | grep -vE '^$' | grep -E "$BLOCKED_RE|^ *❯|^ *[0-9]\. |\[✔\]" | head -8
      echo
      continue
    fi

    echo "$st" | grep -qi running && seen_[$s]=1
    if [[ "${seen_[$s]}" == 1 ]] && echo "$st" | grep -qiE 'waiting|idle'; then
      done_[$s]=1
      echo "######## $s : FINISHED (poll $i) ########"
      agent-deck session output "$s" 2>/dev/null | tail -35
      echo
    fi
  done
  allfin=1; for s in "${SESSIONS[@]}"; do [[ "${done_[$s]}" == 0 ]] && allfin=0; done
  [[ $allfin == 1 ]] && exit 0
done
echo "######## watch window ended ########"
for s in "${SESSIONS[@]}"; do printf '%-22s done=%s\n' "$s" "${done_[$s]}"; done

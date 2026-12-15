#!/bin/bash
# Heartbeat for conductor: lab-project-manager (profile: default)
# Sends a check-in message to the conductor session (non-blocking)

SESSION="conductor-lab-project-manager"
PROFILE="default"

# Check if conductor is enabled (grep -q avoids quoting issues in subshells)
if ! agent-deck conductor status --json 2>/dev/null | grep -q '"enabled".*true'; then
    exit 0
fi

# Only send if the session is running
STATUS=$(agent-deck session show "$SESSION" --json 2>/dev/null | awk -F'"' '/"status"/{print $4; exit}')

# Resolve HEARTBEAT_RULES.md (per-conductor, then per-profile, then global fallback).
# Mirrors the lookup order used by conductor/bridge.py since PR #218.
CONDUCTOR_ROOT="/home/rashad.ajward/.local/share/agent-deck/conductor"
RULES_FILE=""
for candidate in \
    "$CONDUCTOR_ROOT/lab-project-manager/HEARTBEAT_RULES.md" \
    "$CONDUCTOR_ROOT/default/HEARTBEAT_RULES.md" \
    "$CONDUCTOR_ROOT/HEARTBEAT_RULES.md" \
    "$HOME/.agent-deck/conductor/lab-project-manager/HEARTBEAT_RULES.md" \
    "$HOME/.agent-deck/conductor/default/HEARTBEAT_RULES.md" \
    "$HOME/.agent-deck/conductor/HEARTBEAT_RULES.md"; do
    if [ -f "$candidate" ]; then
        RULES_FILE="$candidate"
        break
    fi
done

MSG="[HEARTBEAT] Check sessions in your group (lab-project-manager). List any that are waiting, auto-respond where safe, and report what needs my attention."
if [ -n "$RULES_FILE" ]; then
    RULES=$(cat "$RULES_FILE")
    if [ -n "$RULES" ]; then
        MSG="$MSG

$RULES"
    fi
fi

if [ "$STATUS" = "idle" ] || [ "$STATUS" = "waiting" ]; then
    agent-deck session send "$SESSION" "$MSG" --no-wait -q
fi

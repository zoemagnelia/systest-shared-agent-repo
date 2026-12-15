#!/usr/bin/env bash
# Mirror the LIVE conductor scripts/config into the repo (they run from the
# agent-deck conductor dir, outside git). Covers ALL conductors. Whitelists
# code + config only (*.sh, *.py, .mcp.json, CLAUDE.md, POLICY.md, LEARNINGS.md)
# -- excludes agent MEMORY.md, logs, reports/, runtime state (meta/state.json),
# generated latest-*.txt, __pycache__, and anything secret-shaped. Commits only
# on change; secret-guarded; local repo, no push. Runs hourly via cron.
set -uo pipefail
CR="$HOME/.local/share/agent-deck/conductor"
REPO="$HOME/lab-team"
DEST="$REPO/conductor"
mkdir -p "$DEST"

rsync -a --prune-empty-dirs --delete \
  --exclude='__pycache__/' --exclude='reports/' \
  --include='*/' \
  --include='*.sh' --include='*.py' --include='.mcp.json' \
  --include='CLAUDE.md' --include='POLICY.md' --include='LEARNINGS.md' \
  --exclude='*' \
  "$CR/" "$DEST/"

# Also persist Maldini's cycle reports into git (durable history + backup). The
# live copies accumulate in the conductor's reports/ dir, which the code sync
# excludes; mirror the .md/.txt reports into a tracked repo location instead.
mkdir -p "$REPO/reports/teamcity"
rsync -a --include='*.md' --include='*.txt' --exclude='*' \
  "$CR/teamcity-monitor/reports/" "$REPO/reports/teamcity/" 2>/dev/null || true

cd "$REPO" || exit 1
git add -A conductor/ reports/

if git diff --cached --quiet -- conductor/ reports/; then
  echo "$(date '+%F %T') conductor-sync: no changes"
  exit 0
fi

# safety: never auto-commit a secret-shaped string
if git diff --cached -- conductor/ reports/ | grep -qiE "TEAMCITY_TOKEN=[a-z0-9]|Bearer [a-z0-9]{20}|xox[bp]-|-----BEGIN [A-Z ]*PRIVATE KEY|(PASSWORD|PASSWD|SNMP_PASS|SWITCH_PASS|SECRET|API_KEY)=[^[:space:]\"\$<]"; then
  echo "$(date '+%F %T') conductor-sync: ABORT — secret-shaped string in diff; left staged, not committed"
  exit 2
fi

git commit -q -m "auto-sync: conductor scripts + Maldini reports ($(date '+%Y-%m-%d %H:%M %Z'))"
echo "$(date '+%F %T') conductor-sync: committed changes"

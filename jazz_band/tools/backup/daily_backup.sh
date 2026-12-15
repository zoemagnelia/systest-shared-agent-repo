#!/usr/bin/env bash
# Daily sanitized backup of ~/jazz_band -> GitHub (private: zoemagnelia/Personal-agent-repo)
# Installed 2026-12-15. Secrets are stripped every run; the push ABORTS if any secret
# pattern survives the scrub. The live ~/jazz_band is never modified.
set -euo pipefail
export HOME=/home/zoe.magnelia
export PATH=/usr/local/bin:/usr/bin:/bin:/home/zoe.magnelia/.local/bin
SRC="$HOME/jazz_band"
DST="$HOME/jazz_band_backup"
LOG="$HOME/jazz_band_backup.log"
exec >>"$LOG" 2>&1
echo "=== $(date -Is) daily backup ==="

# 1. mirror live -> backup working tree, preserving the git repo
rsync -a --delete --exclude ".git" "$SRC"/ "$DST"/
cd "$DST"

# 2. redacted .example copies of the secret MCP configs, then drop the real ones
for f in $(find "$SRC" -name ".mcp.json"); do
  rel="${f#$SRC/}"
  sed -E "s/(mcp_[A-Za-z0-9]{4})[A-Za-z0-9]+/\1_REDACTED/g; s/(Bearer )[A-Za-z0-9._-]{8,}/\1<REDACTED>/g" "$f" > "$rel.example"
done
find . -name ".mcp.json" -delete
find . -type d -name "__pycache__" -prune -exec rm -rf {} + 2>/dev/null || true
find . -name "*.pyc" -delete

# 3. scrub inline secret values in text files
for f in $(grep -rIl -E "mcp_[A-Za-z0-9]{20,}|Bearer [A-Za-z0-9._-]{8,}|gh[pousr]_[A-Za-z0-9]{20,}|<REDACTED>|<REDACTED>|<REDACTED>" . 2>/dev/null || true); do
  sed -i -E "s/mcp_[A-Za-z0-9]{20,}/mcp_<REDACTED>/g; s/(Bearer )[A-Za-z0-9._-]{8,}/\1<REDACTED>/g; s/gh[pousr]_[A-Za-z0-9]{20,}/<REDACTED>/g; s/<REDACTED>/<REDACTED>/g; s/<REDACTED>/<REDACTED>/g; s/<REDACTED>/<REDACTED>/g" "$f"
done

printf "%s\n" ".mcp.json" "*.credentials*" "pat.txt" "__pycache__/" "*.pyc" ".git/" > .gitignore

# 4. SAFETY GATE - never push if a known secret pattern survives the scrub
if grep -rIl -E "mcp_[A-Za-z0-9]{20,}|Bearer [A-Za-z0-9._-]{8,}|gh[pousr]_[A-Za-z0-9]{20,}|<REDACTED>|<REDACTED>" . 2>/dev/null; then
  echo "ABORT: residual secret pattern detected; nothing committed or pushed."
  exit 1
fi

# 5. commit + push only when something changed
git add -A
if git diff --cached --quiet; then
  echo "no changes; nothing to push"
else
  git -c user.name="jazz_band-backup" -c user.email="backup@localhost" \
    commit -q -m "Daily backup $(date -Is) (secrets stripped)" \
    -m "Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
  git push -q origin main
  echo "pushed $(git rev-parse --short HEAD)"
fi
echo "=== done $(date -Is) ==="

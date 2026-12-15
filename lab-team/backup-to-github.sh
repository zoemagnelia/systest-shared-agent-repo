#!/bin/bash
# Daily backup of the lab-team stack to github.com/rashad-joby/lab-team (private).
# Snapshots drift items + live agent memory, commits (secret-guarded), pushes.
# No agent in the loop (lab-team agents are push-blocked) -- pure cron.
set -uo pipefail
export PATH="/usr/local/bin:/usr/bin:/bin:$HOME/.local/bin"
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export GIT_SSH_COMMAND="ssh -o BatchMode=yes"
cd "$HOME/lab-team" || exit 1
ts() { date '+%F %T'; }

# 1. snapshot drift items (stdin from /dev/null so nothing eats it)
crontab -l > crontab.current 2>/dev/null </dev/null
kata export --allow-running-daemon --output kata-export.jsonl </dev/null >/dev/null 2>&1

# 2. snapshot live agent memory -- read-only copy OUT, never edits the agents' files
for m in "$HOME"/.local/share/agent-deck/conductor/*/MEMORY.md; do
  [ -f "$m" ] || continue
  cp "$m" "memory/$(basename "$(dirname "$m")").md"
done

# 2b. snapshot custom (non-org) Claude Code skills + regenerate the repo clone manifest
rsync -a --delete "$HOME/.claude/skills/pdif-repo-management/" skills/pdif-repo-management/ 2>/dev/null
{
  echo "# Repos the dev box clones under ~/repos -- regenerated nightly by backup-to-github.sh."
  echo "# On a new box, run these to restore the fleet/tooling repos the team references."
  echo "# (lab-team itself is cloned from github per REDEPLOY.md step 1.)"
  for g in "$HOME"/repos/*/*/.git; do
    [ -d "$g" ] || continue; d="${g%/.git}"
    url=$(git -C "$d" remote get-url origin 2>/dev/null); br=$(git -C "$d" rev-parse --abbrev-ref HEAD 2>/dev/null)
    [ -n "$url" ] && echo "git clone -b $br $url ${d/#$HOME/\~}"
  done
} > repos-manifest.txt

# 2c. box config: custom systemd user units + box-level Claude settings (autoMode guardrails)
mkdir -p systemd
cp "$HOME"/.config/systemd/user/agent-deck-*.service systemd/ 2>/dev/null
cp "$HOME"/.claude/settings.json claude-settings.json 2>/dev/null

# 3. stage everything (respects .gitignore) + the secret-free ops scripts
git add -A
git add -f refresh-ams-tokens.sh set_pdif_token.sh 2>/dev/null
# force-add trusted dirs whose filenames may contain token/secret (e.g. ams-vault-token-workflow.md)
# — these hold process notes, not secret values, and are covered by the strict guard below.
git add -f supervisor-memory/ memory/ skills/ 2>/dev/null
# force-add ONLY the safe secret-backup files (encrypted blob + public key + scripts) -- the
# `secrets/` dir is gitignored by *secret*; NEVER add plaintext (extra-secrets.env stays out).
# Per-file so a not-yet-created file (e.g. before the first encrypt) doesn't fail the whole add.
for f in secrets/secrets.tar.age secrets/.age-recipients secrets/backup-secrets.sh secrets/README.md; do
  [ -f "$f" ] && git add -f "$f" 2>/dev/null
done

# 4a. strict REAL-TOKEN scan of the trusted internal snapshots (memory/ + kata export).
#     These are internal prose that may say "password"/"secret" benignly, so only hard
#     token formats abort here.
if git diff --cached -- memory/ kata-export.jsonl skills/ supervisor-memory/ secrets/ 2>/dev/null \
   | grep -qiE "gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|xox[bp]-[A-Za-z0-9-]{10,}|AGE-SECRET-KEY-1[A-Z0-9]{10,}"; then
  echo "$(ts) backup-push: ABORT -- real token/plaintext in memory/, kata-export, skills/, supervisor-memory/, or secrets/; left staged, not pushed" >&2
  exit 2
fi

# 4b. BROAD secret guard on everything else (scripts/config/dashboard that actually change).
if git diff --cached -- . ':(exclude)memory/' ':(exclude)kata-export.jsonl' ':(exclude)skills/' \
     ':(exclude)supervisor-memory/' ':(exclude)secrets/' ':(exclude)backup-to-github.sh' \
     ':(exclude)sync-conductor-to-repo.sh' 2>/dev/null \
   | grep -qiE "TEAMCITY_TOKEN=[a-z0-9]|Bearer [a-z0-9]{20}|xox[bp]-|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|AGE-SECRET-KEY-1[A-Z0-9]{10,}|(PASSWORD|PASSWD|SNMP_PASS|SWITCH_PASS|SECRET|API_KEY)=[^[:space:]\"\$<]"; then
  echo "$(ts) backup-push: ABORT -- secret-shaped string in a tracked change; left staged, not pushed" >&2
  exit 2
fi

# 5. commit only on change
if ! git diff --cached --quiet; then
  git commit -q -m "daily backup: lab-team snapshot $(date '+%F %H:%M %Z')"
fi

# 6. push (covers this commit + any local commits the hourly conductor-sync left ahead)
if git push -q origin master </dev/null 2>/dev/null; then
  echo "$(ts) backup-push: ok @ $(git rev-parse --short HEAD)"
else
  echo "$(ts) backup-push: PUSH FAILED" >&2
  exit 3
fi

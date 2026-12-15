#!/usr/bin/env bash
# audit.sh — READ-ONLY git audit gatherer for the Git Branch Manager conductor.
# Collects fleet per-host git status + box-clone branch overview. Mutates NO remote/working tree.
# (git fetch --prune only updates local remote-tracking refs; safe.)
set -uo pipefail
REPO="$HOME/repos/git.na.joby.aero/lab-automation"
KEY="$HOME/.ssh/id_ed25519"
PY="$HOME/venvs/itl_venv/bin/python"
SELFDIR="$(cd "$(dirname "$0")" && pwd)"
OUT="$SELFDIR/latest-audit.txt"

{
  echo "===== GIT BRANCH MANAGER AUDIT $(date "+%Y-%m-%d %H:%M %Z") ====="
  echo
  echo "########## 1. FLEET PER-HOST GIT STATUS (9 lab PCs) ##########"
  ( cd "$REPO" && NO_COLOR=1 "$PY" all_labs_functions.py --git-status --key "$KEY" 2>&1 )
  echo
  echo "########## 2. BOX-CLONE BRANCH OVERVIEW (reference: $REPO) ##########"
  git -C "$REPO" fetch --prune --quiet origin 2>&1 || echo "(fetch failed)"
  echo "--- all branches (local + remote, verbose) ---"
  git -C "$REPO" branch -a -vv 2>&1
  echo
  echo "--- remote branches MERGED into origin/main (safe-delete candidates) ---"
  git -C "$REPO" branch -r --merged origin/main 2>&1 | grep -vE "origin/main|HEAD ->" || echo "(none)"
  echo
  echo "--- remote branches NOT merged into origin/main ---"
  git -C "$REPO" branch -r --no-merged origin/main 2>&1 | grep -vE "HEAD ->" || echo "(none)"
  echo
  echo "--- last-commit date per remote branch (oldest = stale candidates) ---"
  git -C "$REPO" for-each-ref --sort=committerdate refs/remotes/origin --format="%(committerdate:short)  %(refname:short)  <%(authorname)>" 2>&1
  echo
  echo "########## 3. CONFIG-SNAPSHOTS (fleet switch+netplan config drift; redacted, orphan branch) ##########"
  echo "--- recent config-snapshots commits (newest first) ---"
  git -C "$REPO" log origin/config-snapshots --oneline -8 2>&1 || echo "(no config-snapshots branch)"
  echo "--- files/labs changed in the LATEST snapshot (which lab configs drifted) ---"
  git -C "$REPO" diff --stat "origin/config-snapshots~1" origin/config-snapshots 2>/dev/null | tail -25 || echo "(only bootstrap so far -- no config change captured yet)"
  echo
  echo "===== END AUDIT ====="
} > "$OUT" 2>&1
echo "Audit written to $OUT"

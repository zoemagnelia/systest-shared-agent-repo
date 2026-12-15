#!/usr/bin/env bash
# config-snapshot-pull.sh — snapshot the fleet's Aruba switch + netplan configs into the
# dedicated orphan `config-snapshots` git branch. Read-only on every lab/switch; the main
# clone and `main` are never touched -- everything happens in a separate git worktree.
#
# Idempotent / safe to re-run:
#   - bootstraps the worktree+orphan branch only if it doesn't already exist
#   - commits ONLY when the pulled config content actually differs from the last snapshot
#   - REDACTS cleartext secret values (SNMP community, key-chain key-string, ...) to a stable
#     hash placeholder before ever staging/committing them (see config-snapshot-pull.py) --
#     it only aborts (commits nothing) if something secret-shaped shows up that the redaction
#     pass didn't classify/redact (fail-safe, should never happen in normal operation)
#
# Push is meant to be the final step, gated so that only the Supervisor (first push, to
# create the branch on origin) and the scheduled cron (subsequent pushes) actually publish
# a snapshot -- NOT whoever is developing/testing this script. CONFIG_SNAPSHOT_SKIP_PUSH=1
# skips the push step entirely (still runs everything else, including the local commit) --
# use this while developing/testing so you don't publish real snapshot data prematurely.
# Unset/0 (the default) attempts the push, matching the spec's intended default behavior.
set -uo pipefail

MAIN_REPO="$HOME/repos/git.na.joby.aero/lab-automation"
WT="$HOME/lab-team/config-snapshots-wt"
BRANCH="config-snapshots"
PYBIN="$HOME/venvs/itl_venv/bin/python3"
DRIVER="$HOME/lab-team/config-snapshot-pull.py"

echo "=== config-snapshot-pull: $(date '+%Y-%m-%d %H:%M:%S') ==="

# ── 1. Bootstrap the worktree + orphan branch (only if missing) ─────────────────────────
if [ -d "$WT" ]; then
  echo "[bootstrap] worktree already present at $WT"
else
  echo "[bootstrap] no worktree at $WT yet -- setting one up"
  # Read-only check: does the branch already exist (locally or on origin) from a prior run
  # or a prior manual bootstrap? If so, attach a worktree to it instead of re-orphaning.
  git -C "$MAIN_REPO" fetch origin "$BRANCH" >/dev/null 2>&1 || true
  if git -C "$MAIN_REPO" show-ref --verify --quiet "refs/remotes/origin/$BRANCH"; then
    echo "[bootstrap] origin/$BRANCH already exists -- attaching worktree to it"
    git -C "$MAIN_REPO" worktree add -B "$BRANCH" "$WT" "origin/$BRANCH"
  elif git -C "$MAIN_REPO" show-ref --verify --quiet "refs/heads/$BRANCH"; then
    echo "[bootstrap] local branch $BRANCH already exists -- attaching worktree to it"
    git -C "$MAIN_REPO" worktree add "$WT" "$BRANCH"
  else
    echo "[bootstrap] creating new orphan branch $BRANCH"
    git -C "$MAIN_REPO" worktree add --orphan -b "$BRANCH" "$WT"
    (
      cd "$WT"
      cat > README.md <<'EOF'
# config-snapshots

This is an **orphan branch** — it has no shared history with `main` and holds no code, only
point-in-time snapshots of the lab fleet's:

- Aruba switch `show running-config` output (`lab_configs/<lab>/switch_running_config/`)
- netplan configs pulled from each host (`lab_configs/<lab>/netplan/`)

Populated read-only by `~/lab-team/config-snapshot-pull.sh`, which commits a new snapshot
only when the pulled content actually differs from the previous one (no empty/no-op commits).

Do not hand-edit this branch. Do not merge it into `main` — it's a parallel history kept
purely for drift tracking, wired up separately (git-branch-manager / lab-pm).
EOF
      cat > .gitignore <<'EOF'
# Pull-timestamp marker files that all_labs_functions.py's pull_netplan_host()/
# pull_aruba_config() write alongside each config (.last_pulled) always differ run-to-run
# regardless of whether the config content itself changed -- tracking them would defeat the
# whole point of "commit only on real change". Left on disk (harmless), just not tracked.
**/.last_pulled
EOF
      mkdir -p lab_configs
      git add README.md .gitignore
      git commit -q -m "chore: initialize orphan config-snapshots branch"
    )
    echo "[bootstrap] orphan branch + worktree created, seed commit made"
  fi
fi

cur_branch="$(git -C "$WT" rev-parse --abbrev-ref HEAD 2>/dev/null || echo '?')"
if [ "$cur_branch" != "$BRANCH" ]; then
  echo "[ERROR] $WT is checked out on '$cur_branch', not '$BRANCH' -- refusing to proceed." >&2
  exit 1
fi

# ── 2. Pull configs, read-only, into the worktree (never the main clone) ────────────────
echo
echo "[pull] reading fleet configs (read-only) into $WT/lab_configs/ ..."
if ! "$PYBIN" "$DRIVER" "$WT"; then
  echo "[ERROR] pull driver failed -- not staging/committing anything." >&2
  exit 1
fi

# ── 3. Secret-safety check: REDACT, don't abort ──────────────────────────────────────────
# Aruba `show running-config` is NOT secret-safe by default -- it always shows the SNMP
# community string and any key-chain key-string in cleartext (every switch config has an
# SNMP community, so "abort whenever one is found" would block every switch snapshot
# forever). The actual redaction happens INSIDE the pull driver above
# (config-snapshot-pull.py's redact_switch_config_text()/redact_netplan_text()), which
# replaces each secret VALUE with a stable REDACTED:<sha256(value)[:8]> placeholder before
# this script ever sees the files -- a rotation still shows as a changed line in the diff,
# the real value is never written to disk or committed.
#
# This step is a FAIL-SAFE VERIFIER ONLY: it does not redact anything itself. It scans every
# snapshot file (not just the diff, so we never even stage a bad one) and aborts the commit
# only if it finds a secret-shaped value the driver should have redacted but didn't -- i.e.
# something unclassified slipped through -- never on a REDACTED: placeholder itself.
echo
echo "[secret-check] verifying every secret value was redacted (fail-safe; redaction itself already happened in the pull driver) ..."
secret_hit=0
secret_detail=""
if [ -d "$WT/lab_configs" ]; then
  while IFS= read -r -d '' f; do
    # Generic marker heuristic (kept from the original check): catches any secret-ish line
    # that literally says "plaintext", regardless of file type/pattern below.
    if grep -qiE '(password|secret|community|key)[^\n]{0,20}\bplaintext\b|\bplaintext\b[^\n]{0,20}(password|secret|community|key)' "$f"; then
      secret_hit=1
      secret_detail+="  [PLAINTEXT MARKER] $f"$'\n'
    fi
    case "$f" in
      */switch_running_config/*)
        # snmp-server community "<value>" and key-chain ... key-string "<value>" must always
        # read back as REDACTED:<8-hex> by the time we get here.
        if grep -iE 'snmp-server community' "$f" | grep -qvi 'REDACTED:[0-9a-f]\{8\}'; then
          secret_hit=1
          secret_detail+="  [UNREDACTED SNMP COMMUNITY] $f"$'\n'
        fi
        if grep -iE 'key-string' "$f" | grep -qvi 'REDACTED:[0-9a-f]\{8\}'; then
          secret_hit=1
          secret_detail+="  [UNREDACTED KEY-STRING] $f"$'\n'
        fi
        # password <value> -- Aruba's own masked forms (`password manager`/`password
        # operator`, `password ciphertext ...`/`password encrypted ...`) carry no
        # reconstructable secret value and are the only unredacted first-tokens allowed here.
        while IFS= read -r line; do
          tok="$(awk '{print tolower($2)}' <<<"$line")"
          case "$tok" in
            manager|operator|ciphertext|encrypted|redacted:*|"") ;;
            *)
              secret_hit=1
              secret_detail+="  [UNCLASSIFIED PASSWORD VALUE] $f"$'\n'
              ;;
          esac
        done < <(grep -iE '^[[:space:]]*password[[:space:]]+' "$f")
        ;;
      */netplan/*)
        # Any password:/psk:/token:/key: field (wired netplan usually has none) must be a
        # REDACTED:<hash> value, never the raw one.
        while IFS= read -r line; do
          val="$(sed -E 's/^[^:]*:[[:space:]]*//' <<<"$line" | sed -E 's/[[:space:]]*#.*$//')"
          case "$val" in
            ""|null|~|none|NONE|REDACTED:*) ;;
            *)
              secret_hit=1
              secret_detail+="  [UNREDACTED NETPLAN SECRET FIELD] $f"$'\n'
              ;;
          esac
        done < <(grep -iE '^[[:space:]]*[[:alnum:]_.-]*(password|psk|token|key)[[:space:]]*:' "$f")
        ;;
    esac
  done < <(find "$WT/lab_configs" -type f -not -name ".last_pulled" -not -name ".gitignore" -print0)
fi

if [ "$secret_hit" -eq 1 ]; then
  echo "[ABORT] possible plaintext secret detected -- committing nothing:" >&2
  printf '%s' "$secret_detail" >&2
  exit 1
fi
echo "[secret-check] clean -- no plaintext secrets found."

# ── 4. Commit ONLY on real change ────────────────────────────────────────────────────────
echo
cd "$WT"
git add lab_configs/ .gitignore README.md >/dev/null 2>&1 || true

# ── 4a. Never commit a DELETION of a snapshot file (lab-team#3c3g) ──────────────────────
# Nothing in the normal flow removes a snapshot file: the driver only writes on a successful,
# non-empty pull and restores last-known-good on a failed one. So a staged deletion here can
# only mean a device/host dropped out some other way (a stray rm/clean, a failed restore, ...)
# -- never a real config change worth recording, and committing it would show up as a phantom
# "config removed" that reappears on the next good run, hiding any REAL removal. Un-stage and
# restore from HEAD instead. (Retiring a device on purpose is a manual `git rm` + commit.)
deleted_snapshots="$(git diff --cached --diff-filter=D --name-only -z -- lab_configs/ | tr '\0' '\n')"
if [ -n "$deleted_snapshots" ]; then
  echo "[guard] refusing to commit deletion of snapshot file(s) -- restoring last-known-good:" >&2
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    if git reset -q HEAD -- "$f" && git checkout -- "$f"; then
      echo "[guard]   kept: $f" >&2
    else
      echo "[guard]   COULD NOT RESTORE: $f" >&2
    fi
  done <<<"$deleted_snapshots"
fi

if git diff --cached --quiet; then
  echo "[commit] no changes vs. the last snapshot -- nothing to commit."
  committed=0
else
  changed_files="$(git diff --cached --name-only | wc -l | tr -d ' ')"
  ts="$(date '+%Y-%m-%d %H:%M')"
  msg="snapshot: fleet config ${ts} (${changed_files} file(s) changed)"
  git commit -q -m "$msg"
  echo "[commit] created: $msg"
  committed=1
fi

# ── 5. Diff summary to stdout (for git-branch-manager to surface) ───────────────────────
echo
echo "=== Diff summary ==="
if [ "$committed" -eq 1 ]; then
  # diff-tree's plumbing output never abbreviates paths (unlike `git show --stat`, which
  # elides long paths with a leading "..." once they don't fit the terminal width -- that
  # silently dropped the switch_running_config rows from this list during testing).
  echo "Changed files, by lab:"
  git diff-tree --no-commit-id --name-status -r HEAD | sed 's/^/  /'
  echo
  echo "-- unified diff excerpt (first 60 lines; binary files show as such, not inline) --"
  git show HEAD -- lab_configs/ | head -n 60
else
  echo "(no commit this run -- fleet config snapshot unchanged since last run)"
fi

# ── 6. Push (final step) ──────────────────────────────────────────────────────────────
echo
echo "=== Push ==="
if [ "${CONFIG_SNAPSHOT_SKIP_PUSH:-0}" = "1" ]; then
  echo "[push] CONFIG_SNAPSHOT_SKIP_PUSH=1 -- skipped (dev/test mode; commit above is local-only)."
elif git push origin "$BRANCH" 2>push_err.tmp; then
  echo "[push] pushed $BRANCH to origin."
  rm -f push_err.tmp
else
  echo "[push] DENIED/FAILED for this session -- expected. Push is Supervisor/cron-gated:"
  echo "         the Supervisor does the first push (creates the branch on origin);"
  echo "         the scheduled cron (running as the box user) pushes on subsequent runs."
  sed 's/^/  /' push_err.tmp 2>/dev/null
  rm -f push_err.tmp
fi

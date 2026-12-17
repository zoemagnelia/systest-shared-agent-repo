#!/usr/bin/env bash
#
# Correspondent Kit — launch the standing Correspondent agent  (onboarding Step 9).
#
# Materializes a role folder from role-template/ (filled in from your team.toml) and starts a
# standing agent-deck `correspondent` session pointed at this toolkit. Idempotent: if a
# correspondent session already exists in your team group, it reuses it and launches nothing.
#
# Usage:   ./launch_correspondent.sh [--dry-run]
# Config:  $CORRESPONDENT_CONFIG or ~/.config/correspondent/team.toml
#            [team] name          -> agent-deck group + persona
#            [correspondent] model    (default: opus)
#            [correspondent] role_dir (default: <kit>/../correspondent-role)
#
set -euo pipefail

KIT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PATH="$HOME/.local/bin:$PATH"

command -v agent-deck >/dev/null 2>&1 || { echo "ERROR: agent-deck not on PATH (need agent-deck + the claude CLI)." >&2; exit 1; }
command -v python3    >/dev/null 2>&1 || { echo "ERROR: python3 not found." >&2; exit 1; }
[ -d "$KIT_DIR/role-template" ] || { echo "ERROR: role-template/ missing next to this script." >&2; exit 1; }

DRY=0; [ "${1:-}" = "--dry-run" ] && DRY=1

CFG="${CORRESPONDENT_CONFIG:-$HOME/.config/correspondent/team.toml}"
read_cfg() {  # read_cfg <section> <key>
  python3 - "$CFG" "$1" "$2" <<'PY'
import sys, os
cfg, section, key = sys.argv[1], sys.argv[2], sys.argv[3]
try:
    import tomllib
    with open(os.path.expanduser(cfg), "rb") as f:
        d = tomllib.load(f)
except Exception:
    d = {}
v = (d.get(section) or {}).get(key)
print("" if v is None else v)
PY
}

TEAM="$(read_cfg team name)";            TEAM="${TEAM:-my-team}"
MODEL="$(read_cfg correspondent model)"; MODEL="${MODEL:-opus}"
ROLE_DIR="$(read_cfg correspondent role_dir)"
ROLE_DIR="${ROLE_DIR:-$(dirname "$KIT_DIR")/correspondent-role}"
ROLE_DIR="${ROLE_DIR/#\~/$HOME}"
TITLE="correspondent"

# --- idempotency: is a correspondent session already up? ---
EXISTING="$(agent-deck list -json 2>/dev/null | python3 -c "
import sys, json
try:
    d = json.load(sys.stdin)
    ss = d if isinstance(d, list) else d.get('sessions', [])
    print(next((s.get('id','') for s in ss if s.get('title')=='$TITLE'), ''))
except Exception:
    print('')
" 2>/dev/null || true)"
if [ -n "$EXISTING" ]; then
  echo "A '$TITLE' session already exists ($EXISTING) — reusing it; nothing launched."
  exit 0
fi

# --- materialize the role folder (never clobber: notes/persona you've edited survive relaunch) ---
mkdir -p "$ROLE_DIR"
for f in CLAUDE.md correspondent.md POLICY.md ROUTING-NOTES.md MEMORY.md TODO.md; do
  [ -f "$ROLE_DIR/$f" ] && continue
  sed -e "s|{{TEAM}}|$TEAM|g" -e "s|{{TOOLKIT_DIR}}|$KIT_DIR|g" -e "s|{{ROLE_DIR}}|$ROLE_DIR|g" \
      "$KIT_DIR/role-template/$f" > "$ROLE_DIR/$f"
done

# --- pre-accept the folder-trust dialog so the standing session doesn't hang on first launch ---
python3 - "$ROLE_DIR" <<'PY'
import json, os, sys
p = os.path.expanduser("~/.claude.json"); rd = sys.argv[1]
try:
    d = json.load(open(p))
except Exception:
    d = {}
d.setdefault("projects", {}).setdefault(rd, {})["hasTrustDialogAccepted"] = True
json.dump(d, open(p, "w"), indent=2)
PY

# --- launch the standing session (normal claude tools; cwd = role dir; group = team) ---
set -- agent-deck launch "$ROLE_DIR" -c claude -model "$MODEL" -t "$TITLE" -g "$TEAM" -create-dir
if [ "$DRY" = 1 ]; then
  printf 'DRY-RUN — would run:'; printf ' %q' "$@"; echo
  echo "DRY-RUN — role folder materialized at: $ROLE_DIR"
  exit 0
fi
"$@"
echo
echo "Launched standing Correspondent '$TITLE'  (model=$MODEL, group=$TEAM)"
echo "  role folder : $ROLE_DIR"
echo "  talk to it  : agent-deck session send <id> \"<your question>\" --wait --timeout 300s"
echo "  (find <id> with: agent-deck list)"

#!/usr/bin/env bash
# Daily snapshot of OPEN pull requests on Joby/lab-automation for the dashboard
# Git tab (Puyol page). Writes webroot/open-prs.json. Added 2026-10-23.
export GH_HOST=git.na.joby.aero
REPO_DIR="$HOME/repos/git.na.joby.aero/lab-automation"
OUT="$HOME/lab-team/webroot/open-prs.json"
TMP="$(mktemp)"
cd "$REPO_DIR" || exit 1
if gh pr list --state open --limit 100 \
     --json number,title,author,headRefName,baseRefName,isDraft,createdAt,updatedAt,url,additions,deletions,changedFiles,reviewDecision \
     > "$TMP" 2>/dev/null && [ -s "$TMP" ]; then
  OUT="$OUT" python3 - "$TMP" <<'PY'
import json, os, sys, datetime
prs = json.load(open(sys.argv[1]))
out = {
    "updated": datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z"),
    "repo": "Joby/lab-automation",
    "count": len(prs),
    "prs": prs,
}
json.dump(out, open(os.environ["OUT"], "w"), indent=0)
PY
  echo "wrote $OUT ($(wc -c < "$OUT") bytes)"
else
  echo "gh pr list failed or empty; leaving previous $OUT untouched" >&2
  exit 1
fi
rm -f "$TMP"

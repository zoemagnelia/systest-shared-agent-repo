#!/usr/bin/env python3
"""Collect LIVE per-lab-PC repo state -> webroot/git-fleet-live.json

One SSH per host, each independently timed out, so one unreachable PC degrades to
a single "unreachable" row instead of failing the run. Read-only: git log /
status / rev-list only, no fetch, no pull, nothing that writes to a lab PC.

MDC hosts are excluded on purpose: they have no repo and no venv, so they would
contribute six permanent "no repo" rows (see lab-team#pzax).
"""
import json, subprocess, datetime, os, sys, collections

HOME = os.path.expanduser("~")
HOSTS_JSON = os.path.join(HOME, "repos", "git.na.joby.aero", "lab-automation", "hosts.json")
OUT = os.path.join(HOME, "lab-team", "webroot", "git-fleet-live.json")
KEY = os.path.join(HOME, ".ssh", "id_ed25519")
REPO = "~/Documents/lab-automation"
SSH_TIMEOUT = 20
BOX_CLONE = os.path.join(HOME, "repos", "git.na.joby.aero", "lab-automation")
DRY = "--dry-run" in sys.argv

# One shot per host. Unit-separator delimited so a commit subject containing a
# comma or pipe cannot corrupt the parse.
US = "\x1f"
REMOTE = (
    f'cd {REPO} 2>/dev/null || {{ echo "NOREPO"; exit 0; }}; '
    f'printf "%s{US}%s{US}%s{US}%s{US}%s{US}%s\\n" '
    f'"$(git rev-parse --short HEAD 2>/dev/null)" '
    f'"$(git rev-parse --abbrev-ref HEAD 2>/dev/null)" '
    f'"$(git log -1 --format=%s 2>/dev/null)" '
    f'"$(git status --porcelain --untracked-files=no 2>/dev/null | wc -l)" '
    f'"$(git rev-parse --abbrev-ref --symbolic-full-name @{{u}} 2>/dev/null)" '
    f'"$(git log -1 --format=%cI 2>/dev/null)"'
)


def probe(host):
    cmd = ["timeout", str(SSH_TIMEOUT + 5), "ssh", "-o", "BatchMode=yes",
           "-o", "ConnectTimeout=8", "-o", "StrictHostKeyChecking=accept-new",
           "-i", KEY, f"{host['user']}@{host['ip']}", REMOTE]
    row = {"label": host["label"], "lab": host["lab"], "ip": host["ip"],
           "user": host["user"], "reachable": False, "repo": False}
    try:
        r = subprocess.run(cmd, capture_output=True, text=True,
                           timeout=SSH_TIMEOUT + 10)
    except subprocess.TimeoutExpired:
        row["error"] = "ssh timeout"
        return row
    out = (r.stdout or "").strip()
    if r.returncode != 0 and not out:
        row["error"] = (r.stderr or "").strip().splitlines()[-1][:120] if r.stderr else f"rc={r.returncode}"
        return row
    row["reachable"] = True
    if out == "NOREPO" or not out:
        row["error"] = "no repo at ~/Documents/lab-automation"
        return row
    parts = out.split(US)
    if len(parts) < 6:
        row["error"] = f"unparsable: {out[:80]}"
        return row
    commit, branch, subject, dirty, upstream, when = parts[:6]
    row.update({
        "repo": True,
        "commit": commit,
        "branch": branch or "(detached)",
        "subject": subject,
        "dirty": int(dirty or 0),
        "upstream": upstream or None,
        "committed_at": when,
    })
    return row


def behind_count(commit, branch):
    """Commits from `commit` to origin/<branch>, or None if not determinable."""
    if not commit or not branch or branch == "(detached)":
        return None
    r = subprocess.run(
        ["git", "-C", BOX_CLONE, "rev-list", "--count", f"{commit}..origin/{branch}"],
        capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        return None
    try:
        return int(r.stdout.strip())
    except ValueError:
        return None


def main():
    hosts = [h for h in json.load(open(HOSTS_JSON))
             if h.get("type") == "host" and not h.get("label", "").startswith("mdc")]
    rows = [probe(h) for h in hosts]

    # How far behind is each host from the tip of the branch IT is on? Measured
    # in the box's own clone, which tracks the same origin. Deliberately NOT a
    # majority vote across hosts: most hosts being stale would then redefine
    # "current" and hide the drift.
    subprocess.run(["git", "-C", BOX_CLONE, "fetch", "-q", "origin"],
                   capture_output=True, timeout=120)
    for r in rows:
        if not r.get("repo"):
            continue
        r["behind"] = behind_count(r["commit"], r["branch"])
        r["state"] = ("current" if r["behind"] == 0
                      else f"behind {r['behind']}" if isinstance(r["behind"], int)
                      else "unknown")
    commits = collections.Counter(r["commit"] for r in rows if r.get("repo"))

    doc = {
        "updated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M") + " (live probe)",
        "distinct_commits": len(commits),
        "not_current": sum(1 for r in rows if r.get("repo") and r.get("behind")),
        "reachable": sum(1 for r in rows if r["reachable"]),
        "total": len(rows),
        "note": "MDC hosts excluded (no repo) — lab-team#pzax. Read-only probe: no fetch/pull.",
        "hosts": rows,
    }

    for r in rows:
        if r.get("repo"):
            flag = "" if r.get("behind") == 0 else f"  <-- {r.get('state')}"
            print(f"  {r['label']:<14} {r['commit']:<9} {r['branch']:<32} "
                  f"dirty={r['dirty']:<3}{flag}")
        else:
            print(f"  {r['label']:<14} {'--':<9} {r.get('error', 'unknown')}")
    print(f"\ndistinct commits={len(commits)}  not current={doc['not_current']}  "
          f"reachable={doc['reachable']}/{doc['total']}")

    if DRY:
        print("\n[dry-run] git-fleet-live.json NOT written")
        return
    tmp = OUT + ".tmp"
    with open(tmp, "w") as f:
        json.dump(doc, f, indent=2)
    os.replace(tmp, OUT)
    print(f"wrote {OUT}")


main()

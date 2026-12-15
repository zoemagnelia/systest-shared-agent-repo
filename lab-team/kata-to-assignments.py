#!/usr/bin/env python3
"""Kata -> webroot/assignments.json

One row per team member: who owns what, what state it's in, and whether that
member's agent session is actually alive right now. Runs on the same cron tick
as kata-to-board.py so the two views can never disagree.

Read-only against kata and agent-deck; the only write is assignments.json.
"""
import json, subprocess, datetime, os, sys

HOME = os.path.expanduser("~")
TRACKER = os.path.join(HOME, "lab-team", "tracker")
OUT = os.path.join(HOME, "lab-team", "webroot", "assignments.json")
# Absolute paths: cron's PATH does not include ~/.local/bin, so bare
# "kata"/"agent-deck" raise FileNotFoundError under cron (they work fine in a
# login shell, which is why the dry run passed and the cron run did not).
BIN = os.path.join(HOME, ".local", "bin")
KATA = os.path.join(BIN, "kata")
DECK = os.path.join(BIN, "agent-deck")
DRY = "--dry-run" in sys.argv

# name -> (role, agent-deck session title). Session None = not an agent.
# name, role, agent-deck session title (None = not an agent),
# jersey = {number, shirt fill, number colour} matching the sidebar Members nav.
# None = no jersey (Rashad is a human, not a squad member).
ROSTER = [
    ("Xavi",       "Supervisor",          None,                  {"no": "6",  "fill": "#d11e2a", "fg": "#fff"}),
    ("Rashad",     "Human (owner)",       None,                  {"ref": True}),
    ("Puyol",      "git-branch-manager",  "git-branch-manager",  {"no": "5",  "fill": "#d11e2a", "fg": "#fff"}),
    ("Pirlo",      "lab-project-manager", "lab-project-manager", {"no": "21", "fill": "#1a6fc4", "fg": "#fff"}),
    ("Ronaldinho", "software-developer",  "software-developer",  {"no": "10", "fill": "#f5c518", "fg": "#14351f"}),
    ("Buffon",     "tester",              "tester",              {"no": "1",  "fill": "#1a6fc4", "fg": "#fff"}),
    ("Gattuso",    "lab-operator",        "lab-operator",        {"no": "8",  "fill": "#1a6fc4", "fg": "#fff"}),
    ("Pep",        "pdif-coach",          "pdif-coach",          {"no": "4",  "fill": "#d11e2a", "fg": "#fff"}),
    ("Maldini",    "teamcity-monitor",    "teamcity-monitor",    {"no": "3",  "fill": "#1a6fc4", "fg": "#fff"}),
]


def kata_issues():
    out = subprocess.run(
        [KATA, "list", "--json", "--status", "all", "--limit", "0"],
        cwd=TRACKER, capture_output=True, text=True, timeout=60,
    )
    if out.returncode != 0:
        raise SystemExit(f"kata list failed: {out.stderr.strip()[:300]}")
    return json.loads(out.stdout).get("issues", [])


def session_states():
    """Map agent-deck session title -> status word. Never fatal."""
    states = {}
    try:
        for _, _, sess, _j in ROSTER:
            if not sess:
                continue
            s = subprocess.run([DECK, "session", "show", sess],
                               capture_output=True, text=True, timeout=30)
            state = "unknown"
            for line in s.stdout.splitlines():
                if line.lower().startswith("status:"):
                    state = line.split(":", 1)[1].strip()
                    # strip the leading glyph agent-deck prints
                    state = state.lstrip("●◐○✗✓ ").strip() or "unknown"
                    break
            states[sess] = state
    except Exception as e:                      # noqa: BLE001 - never break the page
        print(f"warning: could not read agent-deck state: {e}", file=sys.stderr)
    return states


def main():
    issues = kata_issues()
    states = session_states()

    by_owner = {}
    for iss in issues:
        by_owner.setdefault(iss.get("owner") or "(unassigned)", []).append(iss)

    owners = []
    for name, role, sess, jersey in ROSTER:
        mine = by_owner.pop(name, [])
        owners.append(build_row(name, role, sess, states, mine, jersey))

    # anyone with tickets who isn't on the roster still gets a row
    for name in sorted(by_owner):
        owners.append(build_row(name, "(not on roster)", None, states,
                                by_owner[name], None))

    doc = {
        "updated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M") + " (kata-synced)",
        "total_issues": len(issues),
        "owners": owners,
    }

    for o in owners:
        print(f"  {o['name']:<12} {o['role']:<22} "
              f"open={o['counts']['open']:<3} closed={o['counts']['closed']:<3} "
              f"p0p1={o['counts']['p0p1']:<3} session={o['session_state']}")

    if DRY:
        print("\n[dry-run] assignments.json NOT written")
        return
    tmp = OUT + ".tmp"
    with open(tmp, "w") as f:
        json.dump(doc, f, indent=2)
    os.replace(tmp, OUT)
    print(f"\nwrote {OUT}  ({len(owners)} owners, {len(issues)} issues)")


def build_row(name, role, sess, states, mine, jersey=None):
    tickets = sorted(
        ({
            "ref": i.get("short_id"),
            "title": i.get("title", ""),
            "status": i.get("status", "open"),
            "priority": i.get("priority"),
            "labels": i.get("labels") or [],
            "updated": (i.get("updated_at") or "")[:10],
        } for i in mine),
        key=lambda t: (t["status"] != "open",
                       t["priority"] if t["priority"] is not None else 9),
    )
    op = [t for t in tickets if t["status"] == "open"]
    return {
        "name": name,
        "role": role,
        "jersey": jersey,
        "session": sess,
        "session_state": states.get(sess, "n/a" if not sess else "unknown"),
        "counts": {
            "open": len(op),
            "closed": len([t for t in tickets if t["status"] == "closed"]),
            "total": len(tickets),
            "p0p1": len([t for t in op
                         if t["priority"] is not None and t["priority"] <= 1]),
        },
        "tickets": tickets,
    }


main()

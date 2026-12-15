#!/usr/bin/env python3
"""Sync Kata issues (project lab-team) into the :2900 dashboard's board.json.

Kata is the source of truth; the dashboard renders it. Items produced here are
tagged {"src":"kata"} and are the ONLY items this script touches -- existing
hand-maintained items are preserved untouched. Idempotent: re-running replaces
the previous kata-derived set.

Usage: kata-to-board.py [--dry-run]
"""
import json, subprocess, sys, datetime, shutil, os, glob

KATA = "/home/rashad.ajward/.local/bin/kata"
WS = "/home/rashad.ajward/lab-team/tracker"
BOARD = "/home/rashad.ajward/lab-team/webroot/board.json"
BAK_KEEP = 10   # rolling backup window; see the prune in main()
DRY = "--dry-run" in sys.argv


def kata(*args):
    r = subprocess.run([KATA, *args, "--json", "--project", "lab-team"],
                       cwd=WS, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"kata {' '.join(args)} failed: {r.stderr.strip()}")
    return json.loads(r.stdout)


def status_of(iss):
    if iss.get("status") == "closed":
        return "done"
    labels = [l.lower() for l in (iss.get("labels") or [])]
    if "blocked" in labels:
        return "blocked"
    if "parked" in labels:
        return "parked"
    if "backlog" in labels:
        return "backlog"
    return "in-progress"


def unpark_trigger(ref):
    """Pull the UN-PARK TRIGGER comment, if any, so it shows on the board."""
    try:
        d = kata("show", ref)
    except SystemExit:
        return None
    iss = d.get("issue", d)
    for c in (iss.get("comments") or d.get("comments") or []):
        body = (c.get("body") or "")
        if "UN-PARK TRIGGER" in body.upper():
            return body.strip()
    return None


def activity_item():
    """A live 'what is happening' feed for the dashboard, from kata digest.

    Answers the question the board could not: issue STATE was visible, recent
    ACTIVITY was not. Keeps the digest header, totals and per-actor lines and
    drops the per-issue detail so it stays readable in a board note.
    """
    r = subprocess.run([KATA, "digest", "--since", "24h", "--project", "lab-team"],
                       cwd=WS, capture_output=True, text=True)
    txt = (r.stdout or "").strip()
    if r.returncode != 0 or not txt:
        return None
    keep = [l for l in txt.splitlines()
            if l.startswith("digest") or "totals:" in l or " — created=" in l or " - created=" in l]
    note = chr(10).join(keep).strip()
    if len(note) > 900:
        note = note[:897] + "..."
    return {
        "title": "Team activity - last 24h (auto-generated from kata)",
        "status": "in-progress",
        "note": note or "no recorded activity",
        "who": "refreshed every 3 min by kata-to-board.py",
        "src": "kata",
    }


def main():
    issues = kata("list", "--status", "all").get("issues", [])
    items = []
    for iss in sorted(issues, key=lambda x: (x.get("priority", 9), x.get("short_id", ""))):
        ref = iss.get("short_id", "?")
        st = status_of(iss)
        labels = ", ".join(iss.get("labels") or []) or "-"
        body = (iss.get("body") or "").strip().replace("\r", "")
        if len(body) > 420:
            body = body[:417].rstrip() + "..."
        parts = [f"kata {ref} - priority {iss.get('priority','?')} - labels: {labels}"]
        if body:
            parts.append(body)
        if st in ("parked", "blocked"):
            t = unpark_trigger(ref)
            if t:
                parts.append(t)
        items.append({
            "title": f"[{ref}] {iss.get('title','')}",
            "status": st,
            "note": "\n\n".join(parts),
            "who": iss.get("owner") or "unowned",
            "src": "kata",
        })

    act = activity_item()
    if act:
        items.insert(0, act)

    board = json.load(open(BOARD))
    kept = [i for i in board.get("items", []) if i.get("src") != "kata"]
    board["items"] = kept + items
    board["updated"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M") + " (kata-synced)"

    print(f"kata issues: {len(items)}  |  preserved hand-maintained items: {len(kept)}")
    for i in items:
        print(f"  {i['status']:<12} {i['who']:<12} {i['title']}")
    if DRY:
        print("\n[dry-run] board.json NOT written")
        return
    # Keep a short rolling window of backups, not one per cron tick. This runs
    # every 3 minutes, which had accumulated 566 files / 15 MB in the webroot
    # before this cap was added.
    shutil.copy(BOARD, BOARD + ".bak." + str(int(datetime.datetime.now().timestamp())))
    baks = sorted(glob.glob(BOARD + ".bak.*"), key=os.path.getmtime, reverse=True)
    for stale in baks[BAK_KEEP:]:
        try:
            os.remove(stale)
        except OSError:
            pass
    tmp = BOARD + ".tmp"
    with open(tmp, "w") as f:
        json.dump(board, f, indent=2)
    os.replace(tmp, BOARD)
    print(f"\nwrote {BOARD}")


main()

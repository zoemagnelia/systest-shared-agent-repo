#!/usr/bin/env python3
"""Build webroot/ticket-history.json — daily opened/closed/open ticket time series,
fully reconstructed from every Kata ticket's created_at + closed_at (whole history
backfilled each run, not just from first run). Cron: once/day. Read-only on Kata."""
import subprocess, json, os, datetime
try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("America/Los_Angeles")
except Exception:
    TZ = None
HOME = os.path.expanduser("~")
KATA = os.path.join(HOME, ".local/bin/kata")
WS   = os.path.join(HOME, "lab-team/tracker")
OUT  = os.path.join(HOME, "lab-team/webroot/ticket-history.json")

def kata(status):
    out = subprocess.run([KATA, "list", "--status", status, "--json", "--limit", "0"],
                         cwd=WS, capture_output=True, text=True, timeout=60).stdout
    return json.loads(out).get("issues", [])

def day(ts):
    if not ts:
        return None
    dt = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if TZ:
        dt = dt.astimezone(TZ)
    return dt.date()

issues = kata("all")
opened, closed = {}, {}
for it in issues:
    d = day(it.get("created_at"))
    if d:
        opened[d] = opened.get(d, 0) + 1
    if it.get("status") == "closed":
        c = day(it.get("closed_at") or it.get("updated_at"))
        if c:
            closed[c] = closed.get(c, 0) + 1

series, run = [], 0
if opened:
    start = min(opened)
    today = (datetime.datetime.now(TZ) if TZ else datetime.datetime.now()).date()
    d = start
    while d <= today:
        o, c = opened.get(d, 0), closed.get(d, 0)
        run += o - c
        series.append({"date": d.isoformat(), "opened": o, "closed": c, "open": run})
        d += datetime.timedelta(days=1)

data = {
    "generated": (datetime.datetime.now(TZ) if TZ else datetime.datetime.utcnow()).isoformat(),
    "open_now": run,
    "series": series,
}
tmp = OUT + ".tmp"
with open(tmp, "w") as f:
    json.dump(data, f, indent=2)
os.replace(tmp, OUT)
print("wrote", OUT, "days:", len(series), "open_now:", data["open_now"])

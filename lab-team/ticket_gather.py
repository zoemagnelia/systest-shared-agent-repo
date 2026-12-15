#!/usr/bin/env python3
"""Ticket ledger for the lab-pm gather: open count, closed-today, and the 8 oldest
open tickets. Uses the kata CLI (reliable) so Pirlo's report never depends on the
Kata MCP staying connected. Plain-text output for latest-activity.txt."""
import subprocess, json, os, datetime
try:
    from zoneinfo import ZoneInfo; TZ = ZoneInfo("America/Los_Angeles")
except Exception:
    TZ = None
KATA = os.path.expanduser("~/.local/bin/kata"); WS = os.path.expanduser("~/lab-team/tracker")
def kata(*args):
    try:
        out = subprocess.run([KATA, "list", *args, "--json", "--limit", "0"],
                             cwd=WS, capture_output=True, text=True, timeout=60).stdout
        return json.loads(out).get("issues", [])
    except Exception:
        return None
def today():
    return (datetime.datetime.now(TZ) if TZ else datetime.datetime.now()).date()
def day(ts):
    if not ts: return None
    dt = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return (dt.astimezone(TZ) if TZ else dt).date()
op, cl = kata("--status", "open"), kata("--status", "closed")
if op is None or cl is None:
    print("(kata CLI query failed)"); raise SystemExit(0)
td = today()
closed_today = sum(1 for t in cl if day(t.get("closed_at") or t.get("updated_at")) == td)
print(f"Open tickets: {len(op)}")
print(f"Closed today: {closed_today}")
print("Aging (8 oldest open): short_id | age_days | owner | title")
for t in sorted(op, key=lambda t: t.get("created_at") or "")[:8]:
    d = day(t.get("created_at")); age = (td - d).days if d else "?"
    print(f"  {t.get('short_id','?')} | {age}d | {t.get('owner') or '-'} | {t.get('title','')[:60]}")

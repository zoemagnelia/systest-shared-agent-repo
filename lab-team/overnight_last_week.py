#!/usr/bin/env python3
"""Spreadsheet of the past 7 days of OVERNIGHT lab automation (the nightly builds
Maldini tracks): for each nightly lab agent, the S4SYSV + FSCI nightly-family
builds that finished in the window. CSV -> ~/lab-team/overnight_automation_last_week.csv."""
import os, csv, json, datetime, urllib.request, re
env = {}
for line in open(os.path.expanduser("~/lab-team/teamcity.env")):
    if "=" in line and not line.strip().startswith("#"):
        k, v = line.strip().split("=", 1); env[k] = v.strip().strip('"')
URL, TOK = env["TEAMCITY_URL"], env["TEAMCITY_TOKEN"]
PT = None
try:
    from zoneinfo import ZoneInfo; PT = ZoneInfo("America/Los_Angeles")
except Exception: pass
SIM_AGENTS = {"scitl1": "itl-sim05", "scitl2": "itl-sim03", "critl": "critl-sim01"}
FIELDS = "id,number,status,statusText,startDate,finishDate,buildTypeId,buildType(name),branchName,triggered(type,user(username))"
def api(path):
    req = urllib.request.Request(URL + path, headers={"Authorization": "Bearer " + TOK, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r: return json.load(r)
def subfamily(bid):
    if "FsciNightly" in bid: return "fsci"
    if "IntegrationLabsNightlyTests" in bid: return "s4sysv"
    return None
def parse(ts):
    if not ts: return None
    dt = datetime.datetime.strptime(ts[:15], "%Y%m%dT%H%M%S").replace(tzinfo=datetime.timezone.utc)
    return dt.astimezone(PT) if PT else dt
since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=7)).strftime("%Y%m%dT%H%M%S") + "-0000"
rows = []
for lab, agent in SIM_AGENTS.items():
    loc = f"agent:(name:{agent}),state:finished,sinceDate:{since},count:10000"
    builds = api(f"/app/rest/builds?locator={loc}&fields=count,build({FIELDS})").get("build", [])
    for b in builds:
        fam = subfamily(b.get("buildTypeId", ""))
        if not fam: continue  # nightly-family only (skip continuous/SaaS)
        st, fi = parse(b.get("startDate")), parse(b.get("finishDate"))
        dur = round((fi - st).total_seconds() / 60, 1) if st and fi else ""
        trig = b.get("triggered", {})
        rows.append({
            "night": st.strftime("%Y-%m-%d") if st else "?", "lab": lab, "agent": agent, "family": fam,
            "suite": b.get("buildType", {}).get("name", ""), "build_num": b.get("number", ""),
            "status": b.get("status", ""), "status_text": (b.get("statusText") or "")[:80],
            "start_pt": st.strftime("%Y-%m-%d %H:%M") if st else "", "finish_pt": fi.strftime("%H:%M") if fi else "",
            "dur_min": dur, "branch": b.get("branchName", ""),
            "trigger": trig.get("type", "") + (":" + trig.get("user", {}).get("username", "") if trig.get("user") else ""),
            "buildTypeId": b.get("buildTypeId", ""),
        })
rows.sort(key=lambda r: (r["night"], r["lab"], r["family"], r["start_pt"]))
OUT = os.path.expanduser("~/lab-team/overnight_automation_last_week.csv")
cols = ["night","lab","agent","family","suite","build_num","status","dur_min","start_pt","finish_pt","branch","trigger","status_text","buildTypeId"]
with open(OUT, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
print("window: last 7 days since", since, "UTC")
print("wrote", OUT, "rows:", len(rows))
import collections
for (n, l, fam), c in sorted(collections.Counter((r["night"], r["lab"], r["family"]) for r in rows).items()):
    p = sum(1 for r in rows if r["night"]==n and r["lab"]==l and r["family"]==fam and r["status"]=="SUCCESS")
    print(f"  {n} {l:7} {fam:6} total={c:3} pass={p} fail={c-p}")

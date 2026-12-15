#!/usr/bin/env python3
"""automation_state.py — live per-lab automation state for the dashboard badge (Option D).
Reads TeamCity: agent connected/enabled + any running build -> OFF | ARMED | RUNNING.
This mirrors the physical warning trigger (agent armed = teamcity-agent.service up).
Writes ~/lab-team/webroot/automation-state.json. Token from teamcity.env (already on the box)."""
import json, os, datetime, urllib.request
URL = os.environ["TEAMCITY_URL"].rstrip("/"); TOK = os.environ["TEAMCITY_TOKEN"]
AGENTS = {"scitl1": "itl-sim05", "scitl2": "itl-sim03", "critl": "critl-sim01"}
def api(p):
    r = urllib.request.Request(URL + p, headers={"Authorization": f"Bearer {TOK}", "Accept": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=20))
labs = {}
for lab, agent in AGENTS.items():
    st = {"agent": agent, "connected": False, "enabled": False, "state": "OFF", "build": None}
    try:
        a = api(f"/app/rest/agents/name:{agent}?fields=name,connected,enabled")
        st["connected"] = bool(a.get("connected")); st["enabled"] = bool(a.get("enabled"))
        if st["connected"] and st["enabled"]:
            rb = api(f"/app/rest/builds?locator=agent:(name:{agent}),running:true,count:1&fields=build(id,number,buildType(name))").get("build", [])
            if rb:
                b = rb[0]; st["state"] = "RUNNING"
                st["build"] = {"name": b.get("buildType", {}).get("name"), "number": b.get("number"), "id": b.get("id")}
            else:
                st["state"] = "ARMED"
        else:
            st["state"] = "OFF"
    except Exception as e:
        st["error"] = str(e)[:200]
    labs[lab] = st
# labs without a TeamCity agent -> informational only
for lab in ("itl1", "mcl"):
    labs[lab] = {"agent": None, "state": "NO-AGENT", "note": "no TeamCity nightly/SaaS agent"}
res = {"generated": datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z"), "labs": labs}
json.dump(res, open(os.path.expanduser("~/lab-team/webroot/automation-state.json"), "w"), indent=2)
print(json.dumps(res, indent=2))

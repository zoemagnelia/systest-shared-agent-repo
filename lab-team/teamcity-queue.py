#!/usr/bin/env python3
"""teamcity-queue.py — per-lab TeamCity status for the dashboard.

Attribution (learned 2026-09-18): the lab is an explicit token in the build's
buildTypeId, e.g. ..._IntegrationLabsNightlyTests_SCITL2_... . QUEUED builds
have no agent yet, so the token is the only option there, and RUNNING builds
still cross-check it against the agent (itl-sim03=scitl2, itl-sim05=scitl1,
critl-sim01=critl — the sim-PC agents; note the itl-simNN names are stale from
before the hosts were renamed).

FINISHED pass/fail (revised 2026-09-19): the token method undercounts any lab
sharing a busy window, because it filters ONE capped global "recent finished
builds" list, and a lower-volume lab's older builds fall off the end of that
cap before the fleet's total finished-build count in the window does. So the
three sim-agent labs (scitl1/scitl2/critl) are queried by THEIR OWN agent
directly instead — no shared cap to fall off of. itl1/mcl have no sim agent
and are low volume, so the cap isn't a problem for them; they keep the
original token method.

Writes webroot/teamcity-queue.json:
  labs[lab] = {queued, running, passed, failed, running_names[], agents[]}
plus queue_total and the finished-window length.

READ-ONLY: only GETs. Falls back to a 'not configured'/'error' status file so the
cron and dashboard degrade gracefully.
"""
import json, os, sys, datetime, urllib.request, urllib.error

from lab_attribution import LABS, AGENT_LAB, lab_of

HOME = os.path.expanduser("~")
ENVF = os.path.join(HOME, "lab-team", "teamcity.env")
OUT = os.path.join(HOME, "lab-team", "webroot", "teamcity-queue.json")
WINDOW_H = 12          # count finished pass/fail over the last N hours


def load_env():
    if not os.path.exists(ENVF):
        return None, None
    url = tok = None
    for ln in open(ENVF):
        ln = ln.strip()
        if ln.startswith("TEAMCITY_URL="):
            url = ln.split("=", 1)[1].strip().strip('"').rstrip("/")
        elif ln.startswith("TEAMCITY_TOKEN="):
            tok = ln.split("=", 1)[1].strip().strip('"')
    return url, tok


def write(doc):
    tmp = OUT + ".tmp"
    json.dump(doc, open(tmp, "w"), indent=2)
    os.replace(tmp, OUT)


def main():
    now = datetime.datetime.now()
    ts = now.strftime("%Y-%m-%d %H:%M")
    url, tok = load_env()
    if not (url and tok):
        write({"updated": ts, "status": "not configured — create ~/lab-team/teamcity.env",
               "labs": {l: None for l in LABS}})
        print("teamcity.env missing — wrote 'not configured'"); return

    def get(path):
        req = urllib.request.Request(url + path, headers={
            "Authorization": f"Bearer {tok}", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.loads(r.read())

    labs = {l: {"queued": 0, "running": 0, "passed": 0, "failed": 0,
                "running_names": [], "queued_builds": [], "agents": set()} for l in LABS}
    try:
        q = get("/app/rest/buildQueue?fields=count,build(id,buildTypeId,queuePosition,buildType(name,projectName),webUrl,triggered(user(username)))")
        for b in q.get("build", []):
            lab = lab_of(b.get("buildTypeId"))
            if lab in labs:
                labs[lab]["queued"] += 1
                bt = b.get("buildType") or {}
                labs[lab]["queued_builds"].append({
                    "name": bt.get("name", ""), "project": bt.get("projectName", ""),
                    "link": b.get("webUrl", ""),
                    "user": ((b.get("triggered") or {}).get("user") or {}).get("username"),
                    "qpos": b.get("queuePosition"),
                })
        qtotal = int(q.get("count", 0))

        run = get("/app/rest/builds?locator=state:running,count:200"
                  "&fields=build(buildTypeId,agent(name),buildType(name))")
        for b in run.get("build", []):
            lab = lab_of(b.get("buildTypeId"))
            ag = (b.get("agent") or {}).get("name", "")
            # confirm/repair with agent map when the agent is a known lab agent
            lab = AGENT_LAB.get(ag, lab)
            if lab in labs:
                labs[lab]["running"] += 1
                nm = (b.get("buildType") or {}).get("name", "")
                if nm: labs[lab]["running_names"].append(nm[:60])
                if ag: labs[lab]["agents"].add(ag)

        since = (now - datetime.timedelta(hours=WINDOW_H)).strftime("%Y%m%dT%H%M%S") + "-0700"

        # Sim-agent labs (scitl1/scitl2/critl): query each agent's OWN finished
        # builds directly, instead of filtering a capped global list. A busy
        # fleet (busy scitl2 + per-user sandbox builds) produces more finished
        # builds in the window than any single global-list count cap, so a
        # lower-volume lab's older builds fall off the end and get undercounted
        # -- verified 2026-09-18: the global-list method showed critl at ~2-5
        # builds, but querying critl-sim01 directly returned 18 in the same
        # 12h window.
        SIM_AGENTS = {lab: agent for agent, lab in AGENT_LAB.items()}
        for lab, agent in SIM_AGENTS.items():
            per_agent = get(f"/app/rest/builds?locator=agent:(name:{agent}),state:finished,"
                            f"sinceDate:{since},count:500&fields=build(status)")
            for b in per_agent.get("build", []):
                if b.get("status") == "SUCCESS": labs[lab]["passed"] += 1
                else: labs[lab]["failed"] += 1
            labs[lab]["agents"].add(agent)

        # itl1/mcl: no sim agent, low volume -- the global-list cap is not a
        # problem for them, so keep the existing buildTypeId-token method.
        # Skip anything whose agent is actually one of the three sim agents
        # (a mislabeled buildTypeId token) -- that build is already counted
        # under its real lab via the per-agent queries above; letting it
        # through here would double-count it under the wrong lab.
        fin = get("/app/rest/builds?locator=state:finished,sinceDate:" + since +
                  ",count:500&fields=build(status,buildTypeId,agent(name))")
        for b in fin.get("build", []):
            lab = lab_of(b.get("buildTypeId"))
            if lab not in ("itl1", "mcl"):
                continue
            ag = (b.get("agent") or {}).get("name", "")
            if ag in AGENT_LAB:
                continue
            if b.get("status") == "SUCCESS": labs[lab]["passed"] += 1
            else: labs[lab]["failed"] += 1
            if ag: labs[lab]["agents"].add(ag)
    except urllib.error.HTTPError as e:
        write({"updated": ts, "status": f"TeamCity HTTP {e.code}", "labs": {l: None for l in LABS}})
        print(f"TeamCity HTTP {e.code}"); return
    except Exception as e:                        # noqa: BLE001
        write({"updated": ts, "status": f"error: {e}", "labs": {l: None for l in LABS}})
        print(f"error: {e}"); return

    for l in labs:
        labs[l]["agents"] = sorted(labs[l]["agents"])
        labs[l]["queued_builds"].sort(key=lambda x: (x.get("qpos") if x.get("qpos") is not None else 99999))
    write({"updated": ts, "status": "ok", "window_hours": WINDOW_H,
           "queue_total": qtotal, "labs": labs})
    for l in LABS:
        d = labs[l]
        print(f"  {l:<7} queued={d['queued']:<3} running={d['running']:<2} "
              f"passed={d['passed']:<3} failed={d['failed']:<3} agents={d['agents']}")


main()

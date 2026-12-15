#!/usr/bin/env python3
"""Build nightly-plan.json — "Today's runs" (Rashad, 2026-09-23): a LIVE view
of the CURRENT (in-progress) 9am->9am cycle. Supersedes the earlier
"Today's plan" (queued-only) model, which had a gap: a build that already
finished this cycle just vanished from the page until the 9am report the
next morning -- you couldn't see results until they were "yesterday's."

WINDOW: cycle_start = the most recent 9:00 AM PT at-or-before "now" (same
9am boundary gather_nightly_report.py uses for "Yesterday's runs"), but
this is the CURRENTLY OPEN cycle -- cycle_end is "now", not a fixed close.

Per lab, per mode (nightly = the scheduled S4SYSV/FSCI/orchestration
pipeline; continuous = SaaS/SimulatorAsAService -- same classifier as
before, CONTINUOUS is SimulatorAsAService ONLY, everything else is
NIGHTLY), gather all three states -- finished (this cycle), running, and
queued -- and merge into one chronological list per bucket: finished
oldest->newest, then running, then queued (a timeline up to now + what's
next). passed/failed tally the FINISHED builds only; running/queued are
counts of those states.

fm_ids on finished builds: NOT done in this script -- run attach_fm_ids.py
against this file afterward (it now takes a target-file argument), same
logic Ronaldinho's results.db already provides for the report side.
"""
import json, os, re, datetime, urllib.request
from zoneinfo import ZoneInfo

URL = os.environ["TEAMCITY_URL"].rstrip("/"); TOK = os.environ["TEAMCITY_TOKEN"]
OUT = os.path.expanduser("~/lab-team/webroot/nightly-plan.json")
_PT = ZoneInfo("America/Los_Angeles")
CYCLE_BOUNDARY_HOUR = 9   # 9:00 AM PT -- same boundary as gather_nightly_report.py


def api(path):
    r = urllib.request.Request(URL + path, headers={"Authorization": f"Bearer {TOK}", "Accept": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=30))


def lab_of(bid):
    u = bid.upper()
    if "SCITL2" in u: return "scitl2"
    if "SCITL1" in u: return "scitl1"
    if "CRITL" in u: return "critl"
    if re.search(r"(?<!S)ITL1", u): return "itl1"
    if "MCL" in u: return "mcl"
    return None


def family_of(bid):
    """CONTINUOUS = SimulatorAsAService (SaaS) ONLY. Everything else
    queued/running/finished for a lab is part of its scheduled-nightly
    PIPELINE (S4SYSV leaf, FSCI leaf, Provision*, Launch*, *Chain,
    *Composite, Grafana-upload, etc.) -- Rashad, 2026-09-22. Unchanged by
    this rewrite."""
    if "SimulatorAsAService" in bid: return "continuous"
    return "nightly"


def t(x):
    if not x: return "-"
    try:
        return datetime.datetime.strptime(x, "%Y%m%dT%H%M%S%z").astimezone(_PT).strftime("%H:%M")
    except Exception:
        return datetime.datetime.strptime(x[:15], "%Y%m%dT%H%M%S").strftime("%H:%M")


def d(x):
    if not x: return "-"
    try:
        return datetime.datetime.strptime(x, "%Y%m%dT%H%M%S%z").astimezone(_PT).strftime("%m/%d")
    except Exception:
        return datetime.datetime.strptime(x[:15], "%Y%m%dT%H%M%S").strftime("%m/%d")


def tc_since(dt_pt):
    return dt_pt.astimezone(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S") + "-0000"


now_pt = datetime.datetime.now(_PT)
cycle_start = datetime.datetime.combine(now_pt.date(), datetime.time(CYCLE_BOUNDARY_HOUR, 0), _PT)
if cycle_start > now_pt:
    cycle_start -= datetime.timedelta(days=1)

WINDOW = {"scitl1": "22:00 PT", "scitl2": "22:00 PT", "critl": "00:00 PT",
          "itl1": None, "mcl": None}
AGENT_ID = {"scitl2": 1439868, "scitl1": 1582841, "critl": 1623000}
SIM_AGENTS = {"scitl2": "itl-sim03", "scitl1": "itl-sim05", "critl": "critl-sim01"}

labs = {l: {
    "window": WINDOW.get(l),
    "nightly": None if WINDOW.get(l) is None else {"passed": 0, "failed": 0, "running": 0, "queued": 0, "builds": []},
    "continuous": {"passed": 0, "failed": 0, "running": 0, "queued": 0, "builds": []},
} for l in ["scitl1", "scitl2", "critl", "itl1", "mcl"]}


def bucket_for(lab, bid):
    if family_of(bid) == "nightly" and labs[lab]["nightly"] is not None:
        return labs[lab]["nightly"]
    return labs[lab]["continuous"]


def add_finished(lab, b):
    bid = b.get("buildTypeId", "")
    bt = b.get("buildType", {}) or {}
    entry = {
        "state": "finished",
        "name": bt.get("name") or bid,
        "id": b.get("id"),
        "status": b.get("status"),
        "statusText": b.get("statusText", ""),
        "start": t(b.get("startDate")),
        "date": d(b.get("startDate")),
        "link": f"{URL}/viewLog.html?buildId={b.get('id')}",
        "_ts": b.get("startDate") or "",
    }
    bucket = bucket_for(lab, bid)
    bucket["builds"].append(entry)
    if entry["status"] == "SUCCESS": bucket["passed"] += 1
    else: bucket["failed"] += 1


def add_running(lab, b):
    bid = b.get("buildTypeId", "")
    bt = b.get("buildType", {}) or {}
    trg_user = ((b.get("triggered") or {}).get("user") or {}).get("username")
    entry = {
        "state": "running",
        "name": bt.get("name") or bid,
        "id": b.get("id"),
        "percentage_complete": b.get("percentageComplete"),
        "link": f"{URL}/viewLog.html?buildId={b.get('id')}",
        "_ts": b.get("startDate") or "",
    }
    if trg_user:
        entry["trigger_user"] = trg_user
    bucket = bucket_for(lab, bid)
    bucket["builds"].append(entry)
    bucket["running"] += 1


def add_queued(lab, b):
    bid = b.get("buildTypeId", "")
    bt = b.get("buildType", {}) or {}
    trg_user = ((b.get("triggered") or {}).get("user") or {}).get("username")
    entry = {
        "state": "queued",
        "name": bt.get("name") or bid,
        "id": b.get("id"),
        "project": bt.get("projectName", ""),
        "link": f"{URL}/buildConfiguration/{bid}",
        "queue_link": f"{URL}/viewQueued.html?itemId={b.get('id')}",
        "queue_position": b.get("queuePosition"),
        "_ts": f"{(b.get('queuePosition') or 99999):06d}",
    }
    if trg_user:
        entry["trigger_user"] = trg_user
    bucket = bucket_for(lab, bid)
    bucket["builds"].append(entry)
    bucket["queued"] += 1


# --- Queued: one global buildQueue query, split by lab+family. ---
q = api("/app/rest/buildQueue?locator=count:1000&fields=build(id,buildTypeId,queuePosition,buildType(name,projectName),triggered(type,user(username)))").get("build", [])
for b in q:
    bid = b.get("buildTypeId", ""); lab = lab_of(bid)
    if not lab: continue
    add_queued(lab, b)

# --- Running (right now) + finished (this cycle so far): each sim-agent
# lab's own agent, queried directly. ---
FIN_FIELDS = "id,status,statusText,startDate,finishDate,buildTypeId,buildType(name,projectName)"
RUN_FIELDS = "id,buildTypeId,buildType(name,projectName),percentageComplete,startDate,triggered(type,user(username))"
for lab, agent_id in AGENT_ID.items():
    running = api(f"/app/rest/builds?locator=agent:(id:{agent_id}),state:running&fields=build({RUN_FIELDS})").get("build", [])
    for b in running:
        add_running(lab, b)

    finished = api(f"/app/rest/builds?locator=agent:(name:{SIM_AGENTS[lab]}),state:finished,"
                    f"sinceDate:{tc_since(cycle_start)},count:500&fields=build({FIN_FIELDS})").get("build", [])
    for b in finished:
        start_pt = None
        try:
            start_pt = datetime.datetime.strptime(b.get("startDate"), "%Y%m%dT%H%M%S%z").astimezone(_PT)
        except Exception:
            pass
        if start_pt is not None and start_pt < cycle_start:
            continue   # sinceDate already excludes most of these; belt-and-suspenders
        add_finished(lab, b)

# --- itl1/mcl: no sim agent, no scheduled nightly, and no dedicated agent id
# for a running query -- finished-only via the buildTypeId-token global list
# (they've shown zero activity every cycle so far, low-stakes gap). ---
SIM_AGENT_NAMES = set(SIM_AGENTS.values())
fin = api("/app/rest/builds?locator=state:finished,sinceDate:" + tc_since(cycle_start) +
          f",count:800&fields=build({FIN_FIELDS},agent(name))").get("build", [])
for b in fin:
    bid = b.get("buildTypeId", ""); lab = lab_of(bid)
    if lab not in ("itl1", "mcl"): continue
    if (b.get("agent") or {}).get("name") in SIM_AGENT_NAMES: continue
    start_pt = None
    try:
        start_pt = datetime.datetime.strptime(b.get("startDate"), "%Y%m%dT%H%M%S%z").astimezone(_PT)
    except Exception:
        pass
    if start_pt is not None and start_pt < cycle_start:
        continue
    add_finished(lab, b)

# Sort each bucket: finished oldest->newest, then running, then queued
# (queued entries keep their original queue order -- stable sort, all tie
# on the empty "_ts" secondary key).
STATE_ORDER = {"finished": 0, "running": 1, "queued": 2}
for l in labs:
    for section in ("nightly", "continuous"):
        sec = labs[l][section]
        if sec is None: continue
        sec["builds"].sort(key=lambda x: (STATE_ORDER[x["state"]], x.get("_ts", "")))
        for b in sec["builds"]:
            b.pop("_ts", None)

# Carry the existing narrative forward (unchanged reasoning from before --
# this script also runs hourly, data-only, via refresh-plan.sh).
prev_narrative = None
try:
    prev_narrative = json.load(open(OUT)).get("narrative")
except Exception:
    pass

out = {
    "generated": now_pt.strftime("%Y-%m-%d %H:%M %Z"),
    "window": f"today's runs: {cycle_start.strftime('%m/%d %H:%M')} PT -> now (current 9am->9am cycle, in progress)",
    "teamcity_url": URL,
    "queue_total": sum(
        (labs[l]["nightly"]["queued"] if labs[l]["nightly"] else 0) + labs[l]["continuous"]["queued"]
        for l in labs
    ),
    "labs": labs,
    "narrative": prev_narrative,   # carried forward; replaced by Maldini's 21:30 dispatch
}
json.dump(out, open(OUT, "w"), indent=2)
print("wrote", OUT, "· total queued", out["queue_total"])
for l in ["scitl1", "scitl2", "critl", "itl1", "mcl"]:
    n = labs[l]["nightly"]; c = labs[l]["continuous"]
    nstr = "no scheduled nightly" if n is None else f"nightly {n['passed']}p/{n['failed']}f, {n['running']} running, {n['queued']} queued"
    print(f"  {l:8} {nstr} · continuous {c['passed']}p/{c['failed']}f, {c['running']} running, {c['queued']} queued")

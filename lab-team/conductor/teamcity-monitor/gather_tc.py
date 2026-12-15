#!/usr/bin/env python3
"""Read-only TeamCity snapshot for Maldini's cycle. Prints per-lab counts (from
teamcity-queue.json, refreshed by the wrapper), recent builds for each sim-agent
lab, and the failed-test names of the most recent failing build per lab."""
import json, os, datetime, urllib.request
URL = os.environ["TEAMCITY_URL"]; TOK = os.environ["TEAMCITY_TOKEN"]
AGENT_LAB = {"itl-sim03": "scitl2", "itl-sim05": "scitl1", "critl-sim01": "critl"}
def api(path):
    r = urllib.request.Request(URL + path, headers={"Authorization": f"Bearer {TOK}", "Accept": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=30))
def t(x):
    return datetime.datetime.strptime(x[:15], "%Y%m%dT%H%M%S").strftime("%m-%d %H:%M") if x else "-"

print(f"# TeamCity snapshot — {datetime.datetime.now():%Y-%m-%d %H:%M %Z} (read-only)")
print("# NOTE times from TeamCity are UTC; subtract 7h for PT (PDT).\n")

print("## Per-lab (queued / running / passed / failed over the pass-fail window)")
try:
    q = json.load(open(os.path.expanduser("~/lab-team/webroot/teamcity-queue.json")))
    print(f"(queue json updated {q.get('updated')}, window {q.get('window_hours')}h, queue_total {q.get('queue_total')})")
    for lab, v in q.get("labs", {}).items():
        rn = ", ".join(v.get("running_names", []))[:70]
        print(f"  {lab:8} q={v.get('queued',0):<3} run={v.get('running',0):<2} pass={v.get('passed',0):<3} fail={v.get('failed',0):<3} {rn}")
except Exception as e:
    print("  (queue json unavailable:", e, ")")

for agent, lab in AGENT_LAB.items():
    print(f"\n## {lab} — recent builds on agent {agent}")
    try:
        for st in ("running", "finished"):
            b = api(f"/app/rest/builds?locator=agent:(name:{agent}),state:{st},count:6"
                    "&fields=build(id,number,status,startDate,finishDate,statusText)").get("build", [])
            for x in b:
                print(f"  [{st:8}] {str(x.get('status')):7} {t(x.get('startDate'))}->{t(x.get('finishDate'))}  {str(x.get('statusText'))[:64]}")
        # failed tests of most recent FAILURE build
        fin = api(f"/app/rest/builds?locator=agent:(name:{agent}),state:finished,count:8"
                  "&fields=build(id,status)").get("build", [])
        fb = next((x for x in fin if x.get("status") == "FAILURE"), None)
        if fb:
            occ = api(f"/app/rest/testOccurrences?locator=build:(id:{fb['id']}),status:FAILURE,count:10"
                      "&fields=testOccurrence(name,details)").get("testOccurrence", [])
            if occ:
                print(f"  failed tests in latest FAILURE build id={fb['id']}:")
                for o in occ:
                    det = (o.get("details") or "").strip().replace("\n", " ")
                    print(f"    - {o.get('name')}")
                    if det:
                        print(f"        {det[:160]}")
    except Exception as e:
        print("  (query failed:", e, ")")

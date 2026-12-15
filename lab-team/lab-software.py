#!/usr/bin/env python3
# lab-software.py - per-lab loaded software tag/USID (from the s4sysv store) + the
# maestro CI image EACH lab actually pulled on its latest build (read from the
# TeamCity build log, cached per build-id so logs are fetched only on a new build).
# Writes webroot/lab-software.json for the dashboard Schedules tab.
import sqlite3, json, subprocess, os, re

ROOT  = "/home/rashad.ajward/lab-team"
STORE = ROOT + "/s4sysv-store.db"
OUT   = ROOT + "/webroot/lab-software.json"
CACHE = ROOT + "/.lab-software-maestro-cache.json"
ENVF  = ROOT + "/teamcity.env"
AGENTS = {"scitl2": "itl-sim03", "critl": "critl-sim01", "scitl1": "itl-sim05"}

def now():
    try: return subprocess.check_output(["date", "+%Y-%m-%d %H:%M %Z"]).decode().strip()
    except Exception: return ""

def load_env(path):
    env = {}
    try:
        for line in open(path):
            line = line.strip()
            if not line or line.startswith("#"): continue
            if line.startswith("export "): line = line[7:]
            if "=" not in line: continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    except Exception: pass
    return env

ENV = load_env(ENVF)
TC  = ENV.get("TEAMCITY_URL", ""); TOK = ENV.get("TEAMCITY_TOKEN", "")

def curl_json(url):
    try:
        p = subprocess.run(["curl","-s","-H","Authorization: Bearer "+TOK,"-H","Accept: application/json",url],
                           capture_output=True, text=True, timeout=25)
        return json.loads(p.stdout)
    except Exception: return None

def latest_build(agent):
    d = curl_json(TC + "/app/rest/builds?locator=agent:(name:%s),state:finished,count:1&fields=build(id,number,finishDate)" % agent)
    if not d or not d.get("build"): return None
    b = d["build"][0]
    return {"id": str(b.get("id")), "finish": (b.get("finishDate") or "")[:15]}

def maestro_for_build(bid, cache):
    if bid in cache: return cache[bid]
    img = {"image": "", "tag": "", "digest": "", "short": ""}
    try:
        cmd = ("curl -s -H 'Authorization: Bearer %s' '%s/downloadBuildLog.html?buildId=%s' "
               "| grep -oE 'joby-maestro:[^ @]+@sha256:[0-9a-f]{64}' | head -1") % (TOK, TC, bid)
        p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=120)
        m = re.search(r"joby-maestro:([^ @]+)@sha256:([0-9a-f]{64})", p.stdout.strip())
        if m:
            img = {"image": "joby-maestro:" + m.group(1), "tag": m.group(1),
                   "digest": "sha256:" + m.group(2), "short": m.group(2)[:8]}
    except Exception: pass
    cache[bid] = img
    return img

def latest_per_lab():
    c = sqlite3.connect(STORE); c.row_factory = sqlite3.Row
    out = {}
    for r in c.execute("select lab,build_tag,usid,substr(ts,1,16) ts,source from builds "
                       "where build_tag is not null and build_tag!='' order by ts desc"):
        lab = (r["lab"] or "").lower()
        if not lab or lab in out: continue
        usid = r["usid"] or ""
        out[lab] = {"tag": r["build_tag"], "usid": usid, "usid_short": usid[:8],
                    "source": r["source"], "ts": r["ts"]}
    c.close(); return out

cache = {}
try: cache = json.load(open(CACHE))
except Exception: cache = {}

labs = latest_per_lab()
for lab, agent in AGENTS.items():
    if lab not in labs: continue
    lb = latest_build(agent) if (TC and TOK) else None
    if lb:
        mz = dict(maestro_for_build(lb["id"], cache))
        mz["build_id"] = lb["id"]; mz["build_finish"] = lb["finish"]
        labs[lab]["maestro"] = mz
    else:
        labs[lab]["maestro"] = None

cur = {labs[l]["maestro"]["build_id"] for l in labs if labs[l].get("maestro")}
cache = {k: v for k, v in cache.items() if k in cur}
try: json.dump(cache, open(CACHE, "w"))
except Exception: pass

data = {"generated": now(), "labs": labs}
tmp = OUT + ".tmp"; open(tmp, "w").write(json.dumps(data, indent=1)); os.replace(tmp, OUT)
print("wrote", OUT)
print(json.dumps(data, indent=1))

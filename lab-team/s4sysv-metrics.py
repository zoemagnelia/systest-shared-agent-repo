#!/usr/bin/env python3
"""s4sysv-metrics.py — S4SYSV scenario catalogue (kata jqs1, Phase 1a).

Builds the nightly SCENARIO CATALOGUE that every later S4SYSV metric maps onto:
one entry per S4SYSV scenario id, with subsystem, facet, speed, release and the
labs/build configs it runs in. Writes webroot/s4sysv-catalogue.json.

Source: nightly build configs
  Joby_TestAutomation_IntegrationLabsNightlyTests_<LAB>_<Category>_S4SYSV_<id><name>
for LAB in SCITL1/SCITL2/CRITL. Every Sandbox / Dsl copy is excluded (sandbox
false-positive trap). The scenario key comes from the config's
env.FLIGHT_SCRIPT_FILE parameter (s4sysv_<id>_iteration_<n>_<name>), falling back
to the id/name in the buildTypeId.

SELF-EXTENDING TAXONOMY: subsystem/facet names are NOT hardcoded. KNOWN_* below
only supplies display names; any category or facet token that is not in the lookup
is kept as "(unmapped: <raw token>)", counted, and listed in new_tokens, so a newly
developed subsystem / test type shows up by itself and flags itself for naming.

READ-ONLY: TeamCity GETs only (Bearer token from teamcity.env, never printed).
"""
import json
import os
import re
import sys
import argparse
import datetime
import hashlib
import sqlite3
import subprocess
from zoneinfo import ZoneInfo
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s4sysv_classify as CLS
import s4sysv_terms as TERMS
import s4sysv_scope as SCOPE

# software scope (see s4sysv_scope): predicates every compute query ANDs in so excluded builds never reach a metric
KEEP = SCOPE.keep_builds()          # for results / builds queries with an unqualified build_id
KEEP_B = KEEP                       # builds table
KEEP_R = SCOPE.keep_builds("r.build_id")   # aliased results r

# ---- display-name lookups: add new names here (raw token -> display name) ----
KNOWN_SUBSYSTEMS = {
    "FlightSensors": "Flight Sensors",
    "PilotInceptors": "Pilot Inceptors",
    "PoweredNetwork": "Powered Network",
    "Claw": "Claw",
}
KNOWN_FACETS = {
    "Fmet": "FMET",
    "Rbv": "RBV",
}
# ------------------------------------------------------------------------------

LABS = ("SCITL1", "SCITL2", "CRITL")
# Category-token prefixes that carry no subsystem meaning (Weekly rotation, SCITL2 variants).
CATEGORY_PREFIXES = ("Weekly", "Scitl2")
ID_PREFIX = "Joby_TestAutomation_IntegrationLabsNightlyTests_"
ROOT_PROJECT = "Joby_TestAutomation_IntegrationLabs_Tests"
EXCLUDE_RE = re.compile(r"sandbox|dsl", re.I)
CONFIG_RE = re.compile(r"^(?P<lab>[A-Za-z0-9]+?)_(?P<cat>[A-Za-z0-9]+)_S4SYSV_(?P<sid>\d+)(?P<name>.*)$")
FSF_RE = re.compile(r"s4sysv_(?P<id>\d+)_iteration_(?P<iter>\d+)_(?P<name>.+?)(?:\.feature)?$", re.I)
S4_FILE_RE = re.compile(r"s4sysv_(?P<id>\d+)", re.I)
S4_NAME_RE = re.compile(r"S4SYSV-(?P<id>\d+)", re.I)
SPEED_RE = re.compile(r"(?P<speed>\d+)[_ ]?knots", re.I)
BARE_SPEED_RE = re.compile(r"v[sn]c\d_(?P<speed>\d{2,3})_(?!knots)", re.I)
RELEASE_RE = re.compile(r"(?:^|/)releases/(?P<rel>[^/]+)/")

NOTE = ("variants = atomic unit, keyed '<LAB>|<feature basename lowercased>' (one per per-speed/iteration "
        ".feature). speed+lab are variant attributes; tests{} is a base-test_id grouping only (a TEST = a .feature file). "
        "SaaS env.FLIGHT_SCRIPT_FILE is that same basename (no path/.feature), so the union key is "
        "(lab, feature basename, scenario name). SCITL2 nightly configs that list several .feature files "
        "(multi_feature_config) run them in ONE build: per-scenario->variant attribution needs a rule in 1b.")
# SaaS dev-CI configs (buildTypeId -> lab). CHIPS/PILSIM/SLL/HEF/2p1/Replay are deliberately absent.
SAAS_CONFIGS = {
    "Joby_Joby_SimulatorAsAService_SCITL1_BDD": "SCITL1",
    "Joby_Joby_SimulatorAsAService_SCITL2_BDD": "SCITL2",
    "Joby_Joby_SimulatorAsAService_CRITL1_BDD": "CRITL",
}
WINDOW_DAYS = 30
RUN_PREFIX_RE = re.compile(r"^sim-automation\.run_(?P<run>\d+):\s*")
# last-resort subsystem guess for features missing from the catalogue (discovery §3a)
# confirmed subsystem/facet for scenarios the catalogue does not carry (id -> attribution); consulted after the
# catalogue and before the keyword guess. 5114 confirmed Powered Network by Rashad (2026-10-19); FMET matches its
# sibling 'loss of redundant podl' scenarios.
SCENARIO_OVERRIDES = {
    "5114": {"subsystem": "Powered Network", "facet": "FMET"},
}
HEURISTIC = (
    ("Pilot Inceptors", ("rhi", "lhi", "inceptor", "isp", "remote")),
    ("Flight Sensors", ("angle_of_attack", "static_pressure", "dynamic_pressure", "magnetometer",
                        "gps", "imu", "adm", "sideslip", "air_data", "oat")),
    ("Powered Network", ("vsc", "bcdm", "fcc", "fccs", "esc", "csi", "quadphy", "podl", "jpodl", "inverter")),
    ("Claw", ("claw",)),
)

HOME = os.path.expanduser("~")
ENVF = os.path.join(HOME, "lab-team", "teamcity.env")
OUT = TERMS.out_path("s4sysv-catalogue.json")
ROLLUP_OUT = TERMS.out_path("s4sysv-rollup.json")
DB = os.environ.get("S4SYSV_DB", os.path.join(HOME, "lab-team", "s4sysv-store.db"))


def load_env():
    url = tok = None
    for ln in open(ENVF):
        ln = ln.strip()
        if ln.startswith("TEAMCITY_URL="):
            url = ln.split("=", 1)[1].strip().strip('"').rstrip("/")
        elif ln.startswith("TEAMCITY_TOKEN="):
            tok = ln.split("=", 1)[1].strip().strip('"')
    return url, tok


def make_get(url, tok):
    def get(path):
        req = urllib.request.Request(url + path, headers={
            "Authorization": "Bearer " + tok, "Accept": "application/json"})
        last = None
        for _ in range(3):
            try:
                with urllib.request.urlopen(req, timeout=90) as r:
                    return json.load(r)
            except urllib.error.HTTPError as e:
                if e.code < 500:
                    raise
                last = e
            except (urllib.error.URLError, TimeoutError) as e:
                last = e
        raise last
    return get


def split_category(cat, project_name, lab):
    """-> (subsystem_raw, facet_raw). Facet: the project-path segment right after the
    lab (FMET/RBV) when present, else a trailing facet word on the category token."""
    sub = cat
    for p in CATEGORY_PREFIXES:
        if sub.startswith(p) and len(sub) > len(p):
            sub = sub[len(p):]
            break
    suffix_facet = None
    for f in KNOWN_FACETS:
        if sub.endswith(f) and len(sub) > len(f):
            sub, suffix_facet = sub[:-len(f)], f
            break
    path_facet = None
    parts = [p.strip() for p in (project_name or "").split("/")]
    for i, p in enumerate(parts[:-1]):
        if p.replace(" ", "").upper() == lab.upper():
            path_facet = parts[i + 1]
            break
    facet = None
    if suffix_facet:
        facet = suffix_facet
    elif path_facet:
        facet = path_facet
    return sub, facet


def parse_speed(base, cfg_name):
    """Speed of a run variant -> (knots|None, source). Tries the per-speed .feature basename,
    then the build-config NAME, then a bare '<vsc3>_<120>_' form some features use (heuristic)."""
    for text, src in ((base, "feature"), (cfg_name, "config_name")):
        sp = SPEED_RE.search(text) if text else None
        if sp:
            return int(sp.group("speed")), src
    for text in (base, cfg_name):
        sp = BARE_SPEED_RE.search(text) if text else None
        if sp:
            return int(sp.group("speed")), "bare_heuristic"
    return None, None


def display(raw, lookup):
    if raw is None:
        return None, False
    for k, v in lookup.items():
        if k.lower() == raw.lower():
            return v, False
    return "(unmapped: %s)" % raw, True


def fetch_flight_script(get, bt_id):
    try:
        d = get("/app/rest/buildTypes/id:%s/parameters/env.FLIGHT_SCRIPT_FILE" % bt_id)
        return (d.get("value") or "").strip(), None
    except Exception as e:  # missing parameter (404) or transient error
        return "", "%s: %s" % (type(e).__name__, e)


def build(get):
    path = ("/app/rest/buildTypes?locator=affectedProject:(id:%s),count:100000"
            "&fields=count,buildType(id,name,projectName,paused)" % ROOT_PROJECT)
    bts = get(path).get("buildType", [])
    counts = {"build_configs_scanned": len(bts), "s4sysv_configs": 0, "sandbox_excluded": 0,
              "other_lab_skipped": 0, "unparsed_ids": 0, "flight_script_missing": 0,
              "scenarios": 0, "id_conflicts": 0}
    cands = []
    other_labs = {}
    for b in bts:
        bid = b["id"]
        if "S4SYSV" not in bid.upper():
            continue
        if EXCLUDE_RE.search(bid) or EXCLUDE_RE.search(b.get("projectName", "")):
            counts["sandbox_excluded"] += 1
            continue
        if not bid.startswith(ID_PREFIX):
            counts["unparsed_ids"] += 1
            continue
        m = CONFIG_RE.match(bid[len(ID_PREFIX):])
        if not m:
            counts["unparsed_ids"] += 1
            continue
        if m.group("lab").upper() not in LABS:
            counts["other_lab_skipped"] += 1
            other_labs.setdefault(m.group("lab"), bid)
            continue
        cands.append((b, m))
    counts["s4sysv_configs"] = len(cands)

    with ThreadPoolExecutor(max_workers=8) as ex:
        fsf = list(ex.map(lambda c: fetch_flight_script(get, c[0]["id"]), cands))

    variants = {}     # "<LAB>|<feature>" -> run variant (the atomic unit)
    unmapped = {}     # (kind, raw) -> {"count":n, "example":id}
    for (b, m), (script, err) in zip(cands, fsf):
        lab = m.group("lab").upper()
        name = b.get("name", "")
        # FLIGHT_SCRIPT_FILE may hold several space-separated .feature paths
        files = script.split() if script else []
        if not files:
            counts["flight_script_missing"] += 1
        sub_raw, facet_raw = split_category(m.group("cat"), b.get("projectName", ""), lab)
        sub_disp, sub_un = display(sub_raw, KNOWN_SUBSYSTEMS)
        fac_disp, fac_un = display(facet_raw, KNOWN_FACETS)
        for kind, raw, flag in (("subsystem", sub_raw, sub_un), ("facet", facet_raw, fac_un)):
            if flag:
                u = unmapped.setdefault((kind, raw), {"count": 0, "example": b["id"]})
                u["count"] += 1
        # scenario id fallback: config NAME "S4SYSV-<id> ...", never the buildTypeId digits
        # (they run into the speed: ..._181760knots)
        nm = S4_NAME_RE.search(name)
        name_sid = nm.group("id") if nm else m.group("sid")
        for f in files or [None]:
            base = os.path.splitext(os.path.basename(f))[0] if f else None
            fm = S4_FILE_RE.search(base) if base else None
            sid = fm.group("id") if fm else name_sid
            it = FSF_RE.search(base) if base else None
            speed, src = parse_speed(base, name)
            rel = RELEASE_RE.search(f) if f else None
            vkey = "%s|%s" % (lab, base.lower() if base else "cfg:" + b["id"])
            v = variants.get(vkey)
            if v is None:
                v = variants[vkey] = {
                    "lab": lab, "scenario_id": sid, "feature": base,
                    "iteration": int(it.group("iter")) if it else None,
                    "subsystem": sub_disp, "facet": fac_disp,
                    "speed": speed, "speed_src": src,
                    "release": rel.group("rel") if rel else None,
                    "multi_feature_config": len(files) > 1,
                    "source_configs": []}
            if b["id"] not in v["source_configs"]:
                v["source_configs"].append(b["id"])
    counts["variants"] = len(variants)

    scenarios = {}    # grouping view: base scenario_id -> rollup of its variants
    for vkey, v in sorted(variants.items()):
        sid = v["scenario_id"]
        key = sid
        ex_ = scenarios.get(key)
        if ex_ is not None and (ex_["subsystem"], ex_["facet"]) != (v["subsystem"], v["facet"]):
            # same id catalogued under a different subsystem/facet: keep it, don't merge
            counts["id_conflicts"] += 1
            key = "%s@%s/%s" % (sid, v["subsystem"], v["facet"])
            ex_ = scenarios.get(key)
        if ex_ is None:
            ex_ = scenarios[key] = {"subsystem": v["subsystem"], "facet": v["facet"],
                                    "labs": [], "speeds": [], "releases": [], "variants": []}
        ex_["labs"].append(v["lab"])
        ex_["variants"].append(vkey)
        if v["speed"] is not None:
            ex_["speeds"].append(v["speed"])
        if v["release"]:
            ex_["releases"].append(v["release"])
    for e in scenarios.values():
        e["labs"] = sorted(set(e["labs"]))
        e["speeds"] = sorted(set(e["speeds"]))
        e["releases"] = sorted(set(e["releases"]))
        e["release"] = e["releases"][0] if len(e["releases"]) == 1 else None
    counts["scenarios"] = len(scenarios)

    def tally(items, field):
        t = {}
        for e in items:
            t[str(e[field])] = t.get(str(e[field]), 0) + 1
        return dict(sorted(t.items()))
    vs = list(variants.values())
    counts["variants_by_lab"] = tally(vs, "lab")
    counts["variants_by_subsystem"] = tally(vs, "subsystem")
    counts["variants_by_facet"] = tally(vs, "facet")
    counts["variants_by_speed"] = tally(vs, "speed")
    counts["variants_speed_src"] = tally(vs, "speed_src")
    counts["variants_with_speed"] = sum(1 for v in vs if v["speed"] is not None)
    counts["scenarios_by_subsystem"] = tally(scenarios.values(), "subsystem")
    counts["scenarios_by_facet"] = tally(scenarios.values(), "facet")
    counts["scenarios_with_speed"] = sum(1 for e in scenarios.values() if e["speeds"])

    new_tokens = [{"kind": k, "token": raw, "display": "(unmapped: %s)" % raw, **v}
                  for (k, raw), v in sorted(unmapped.items(), key=lambda kv: (kv[0][0], str(kv[0][1])))]
    for lab, ex_id in sorted(other_labs.items()):
        new_tokens.append({"kind": "lab", "token": lab, "count": None, "example": ex_id,
                           "display": "(unmapped: %s)" % lab})
    nightly = [{"config": b["id"], "lab": m.group("lab").upper()} for b, m in cands]
    return counts, new_tokens, scenarios, variants, nightly


# --------------------------------------------------------------------------- Phase 1b: store

SCHEMA = """
CREATE TABLE IF NOT EXISTS builds (
  build_id INTEGER PRIMARY KEY, ts TEXT, lab TEXT, source TEXT, config TEXT, branch TEXT,
  number TEXT, status TEXT, flight_script TEXT, ntests INTEGER, ingested_at TEXT);
CREATE TABLE IF NOT EXISTS results (
  build_id INTEGER, run_idx INTEGER, test_name TEXT, ts TEXT, lab TEXT, source TEXT, branch TEXT,
  scenario_id TEXT, variant_key TEXT, feature_basename TEXT, candidates TEXT, multi INTEGER,
  subsystem TEXT, facet TEXT, speed INTEGER, status TEXT, duration_ms INTEGER, attr_src TEXT,
  PRIMARY KEY (build_id, run_idx, test_name));
CREATE INDEX IF NOT EXISTS results_variant ON results (variant_key, test_name);
CREATE INDEX IF NOT EXISTS results_ts ON results (ts);
"""


# software-identity columns added to builds in the enrich step (migrated in place, idempotent)
BUILD_META_COLS = ("vcs_number", "maestro_tag", "preset", "usid", "build_tag", "mdc_tag", "saas_client",
                   "meta_at")


VIEW_RESULTS = """
CREATE VIEW IF NOT EXISTS v_results AS
SELECT r.build_id, r.scenario_id, r.test_name, r.subsystem, r.facet, r.speed, r.source, r.lab, r.status,
       r.duration_ms, r.variant_key,
       b.usid, b.build_tag, b.preset, b.vcs_number, b.maestro_tag, b.number AS build_number,
       b.ts AS build_ts, b.branch
FROM results r JOIN builds b USING(build_id)
"""


def open_db(path=None):
    db = sqlite3.connect(path or DB)
    db.executescript(SCHEMA)
    have = {r[1] for r in db.execute("PRAGMA table_info(builds)")}
    for c in BUILD_META_COLS:
        if c not in have:
            db.execute("ALTER TABLE builds ADD COLUMN %s TEXT" % c)
    db.execute(VIEW_RESULTS)   # Datasette explorer view; re-created on every open so a rebuilt store never loses it
    db.commit()
    return db


def tc_ts(s):
    """'20261008T120708+0000' -> '2026-10-08T12:07:08Z' (UTC)."""
    dt = datetime.datetime.strptime(s, "%Y%m%dT%H%M%S%z").astimezone(datetime.timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def bare_test(name):
    m = RUN_PREFIX_RE.match(name)
    return (int(m.group("run")) if m else 0), (name[m.end():] if m else name)


def heuristic_subsystem(text):
    t = (text or "").lower()
    for sub, toks in HEURISTIC:
        if any(re.search(r"(?:^|_)%s(?:\d|_|$)" % re.escape(k), t) for k in toks):
            return sub
    return None


class Attributor:
    """flight-script value -> per-build attribution, using the catalogue (variants + scenarios)."""

    def __init__(self, variants, scenarios):
        self.variants = variants
        self.by_feature = {}
        for k, v in variants.items():
            if v["feature"]:
                self.by_feature.setdefault(v["feature"].lower(), v)
        self.by_sid = {}
        for key, sc in scenarios.items():
            self.by_sid.setdefault(key.split("@")[0], sc)

    def one(self, lab, base):
        """attrs for a single feature basename on a lab."""
        b = base.lower()
        v = self.variants.get("%s|%s" % (lab, b))
        src = "catalogue_variant"
        if v is None:
            v = self.by_feature.get(b)
            src = "catalogue_feature_other_lab"
        if v is not None:
            return {"scenario_id": v["scenario_id"], "subsystem": v["subsystem"], "facet": v["facet"],
                    "speed": v["speed"], "attr_src": src}
        fm = S4_FILE_RE.search(b)
        sid = fm.group("id") if fm else None
        speed, _ = parse_speed(b, None)
        sc = self.by_sid.get(sid)
        if sc is not None:
            return {"scenario_id": sid, "subsystem": sc["subsystem"], "facet": sc["facet"],
                    "speed": speed, "attr_src": "catalogue_scenario"}
        ov = SCENARIO_OVERRIDES.get(sid)
        if ov:
            return {"scenario_id": sid, "subsystem": ov["subsystem"], "facet": ov["facet"], "speed": speed,
                    "attr_src": "override"}
        sub = heuristic_subsystem(b)
        return {"scenario_id": sid, "subsystem": sub or "(unclassified)", "facet": "(unknown)",
                "speed": speed, "attr_src": "heuristic" if sub else "none"}

    def build(self, lab, fsf_value):
        """-> list of (match_fn_or_None, attrs) not needed: returns dict describing the build binding.
        {"multi": bool, "variant_key", "feature", "candidates": [...], "attrs": {...}, "per_feature": {base: attrs}}"""
        bases = []
        for f in (fsf_value or "").split():
            b = os.path.splitext(os.path.basename(f))[0]
            if b and b not in bases:
                bases.append(b)
        per = {b: self.one(lab, b) for b in bases}
        if len(bases) == 1:
            b = bases[0]
            return {"multi": False, "variant_key": "%s|%s" % (lab, b.lower()), "feature": b,
                    "candidates": bases, "attrs": per[b], "per_feature": per}
        if not bases:
            return {"multi": False, "variant_key": "%s|(no-feature)" % lab, "feature": None,
                    "candidates": [], "attrs": {"scenario_id": None, "subsystem": "(unclassified)",
                                                "facet": "(unknown)", "speed": None, "attr_src": "none"},
                    "per_feature": {}}
        attrs = list(per.values())
        subs = {a["subsystem"] for a in attrs}
        facets = {a["facet"] for a in attrs}
        speeds = {a["speed"] for a in attrs}
        sids = {a["scenario_id"] for a in attrs}
        h = hashlib.sha1("\n".join(sorted(x.lower() for x in bases)).encode()).hexdigest()[:8]
        sid = sids.pop() if len(sids) == 1 else "mixed"
        return {"multi": True, "variant_key": "%s|multi:%s#%d:%s" % (lab, sid, len(bases), h),
                "feature": None, "candidates": bases,
                "attrs": {"scenario_id": sid if sid != "mixed" else None,
                          "subsystem": subs.pop() if len(subs) == 1 else "(mixed)",
                          "facet": facets.pop() if len(facets) == 1 else "(mixed)",
                          "speed": speeds.pop() if len(speeds) == 1 else None,
                          "attr_src": "multi"},
                "per_feature": per}


def bind_test(binding, test_name):
    """-> (variant_key, feature, attrs) for one test. Case 2 of the multi-feature rule."""
    if binding["multi"]:
        low = test_name.lower()
        hits = [b for b in binding["candidates"] if b.lower() in low]
        if len(hits) == 1:
            attrs = binding["per_feature"][hits[0]]
            lab = binding["variant_key"].split("|", 1)[0]
            return "%s|%s" % (lab, hits[0].lower()), hits[0], attrs, 0
    return binding["variant_key"], binding["feature"], binding["attrs"], binding["multi"]


def result_rows(build, binding, tests):
    rows = []
    for t in tests:
        run, name = bare_test(t["name"])
        vkey, feat, a, multi = bind_test(binding, name)
        if t.get("ignored") or t.get("status") not in ("SUCCESS", "FAILURE"):
            st = "IGNORED"
        else:
            st = t["status"]
        rows.append((build["build_id"], run, name, build["ts"], build["lab"], build["source"], build["branch"],
                     a["scenario_id"], vkey, feat, json.dumps(binding["candidates"]) if multi else None,
                     int(multi), a["subsystem"], a["facet"], a["speed"], st,
                     t.get("duration"), a["attr_src"]))
    return rows


def list_builds(get, config, cutoff_ts):
    since = cutoff_ts.strftime("%Y%m%dT%H%M%S") + "%2B0000"
    loc = "buildType:(id:%s),branch:(default:any),state:finished,sinceDate:%s,count:2000" % (config, since)
    d = get("/app/rest/builds?locator=%s&fields=build(id,number,status,finishDate,branchName)" % loc)
    out = []
    for b in d.get("build", []):
        if not b.get("finishDate"):
            continue
        ts = tc_ts(b["finishDate"])
        if ts < cutoff_ts.strftime("%Y-%m-%dT%H:%M:%SZ"):
            continue
        out.append({"build_id": b["id"], "number": b.get("number"), "status": b.get("status"),
                    "ts": ts, "branch": b.get("branchName") or "(default)"})
    return out


USID_RE = re.compile(r"Discovered simulation USID:\s*(?P<usid>[0-9a-fA-F]{8,})")
EXPECTED_USID_RE = re.compile(r"expected_usid=(?P<usid>[0-9a-fA-F]{8,})")
BUILD_TAG_RE = re.compile(r"build_tag=(?P<tag>[^,)\s]+)")
USID_LOG = "/scripted_flight_logs/flight_script_debug.zip!/itl_launcher/debug.log"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def get_artifact_text(url, tok, bid, path, max_bytes=8_000_000):
    """Artifact bytes as text, or None if absent. TeamCity answers artifact downloads with a 302 to a
    presigned S3 URL; the Bearer header MUST NOT follow it (S3 400s), so the redirect is followed by hand."""
    req = urllib.request.Request("%s/app/rest/builds/id:%s/artifacts/content%s" % (url, bid, path),
                                 headers={"Authorization": "Bearer " + tok})
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        try:
            r = opener.open(req, timeout=90)
        except urllib.error.HTTPError as e:
            if e.code not in (301, 302, 303, 307):
                raise
            r = urllib.request.urlopen(e.headers["Location"], timeout=90)
        with r:
            return r.read(max_bytes).decode("utf8", "ignore")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def fetch_meta(get, bid, art=None):
    """Software identity of one build: flight script + vcs_number/maestro_tag/preset/... from build params,
    and the REAL resolved USID + software build_tag from the launcher debug log (art = callable(bid, path)).
    Raises on transient errors so the build is retried."""
    d = get("/app/rest/builds/id:%s?fields=revisions(revision(version)),properties(property(name,value))" % bid)
    props = {p["name"]: (p.get("value") or "").strip()
             for p in d.get("properties", {}).get("property", []) if p.get("value") is not None}
    revs = d.get("revisions", {}).get("revision", [])
    meta = {"flight_script": props.get("env.FLIGHT_SCRIPT_FILE", ""),
            "vcs_number": revs[0]["version"] if revs else None,
            "maestro_tag": props.get("env.JOBY_MAESTRO_BASE_TAG") or None,
            "preset": props.get("env.SLL_AUTOMATION_PRESET") or None,
            "mdc_tag": props.get("env.MDC_IMAGE_TAG") or None,
            "saas_client": props.get("env.SAAS_CLIENT_VERSION") or None,
            "usid": None, "build_tag": None}
    if art is not None and "s4sysv" in meta["flight_script"].lower():
        txt = art(bid, USID_LOG)       # None when the build produced no launcher log
        if txt:
            m = USID_RE.search(txt) or EXPECTED_USID_RE.search(txt)
            meta["usid"] = m.group("usid").lower() if m else None
            t = BUILD_TAG_RE.search(txt)
            meta["build_tag"] = t.group("tag") if t else None
    return meta


def fetch_build(get, b, art=None):
    """(meta, tests) for one build; tests None when not an S4SYSV build. Raises on error (retried next run)."""
    meta = fetch_meta(get, b["build_id"], art)
    if "s4sysv" not in meta["flight_script"].lower():
        return meta, None
    tests = []
    path = ("/app/rest/testOccurrences?locator=build:(id:%s),count:5000"
            "&fields=count,nextHref,testOccurrence(name,status,duration,ignored)" % b["build_id"])
    while path:
        d = get(path)
        tests += d.get("testOccurrence", [])
        path = d.get("nextHref")
    return meta, tests


def ingest(get, attributor, nightly, days=WINDOW_DAYS, db=None, art=None):
    db = db or open_db()
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
    sources = [(c["config"], c["lab"], "nightly") for c in nightly]
    sources += [(c, lab, "saas") for c, lab in SAAS_CONFIGS.items()]
    have = {r[0] for r in db.execute("SELECT build_id FROM builds")}
    stats = {"configs": len(sources), "builds_listed": 0, "builds_new": 0, "builds_skipped_known": 0,
             "builds_non_s4sysv": 0, "builds_failed_fetch": 0, "rows_written": 0, "errors": []}

    def lst(src):
        try:
            return src, list_builds(get, src[0], cutoff), None
        except Exception as e:
            return src, [], "%s: %s" % (type(e).__name__, e)
    todo = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for src, bs, err in ex.map(lst, sources):
            if err:
                stats["errors"].append("list %s: %s" % (src[0], err))
            for b in bs:
                stats["builds_listed"] += 1
                if b["build_id"] in have:
                    stats["builds_skipped_known"] += 1
                    continue
                b.update(config=src[0], lab=src[1], source=src[2])
                todo.append(b)

    def fetch(b):
        try:
            return b, fetch_build(get, b, art), None
        except Exception as e:
            return b, None, "%s: %s" % (type(e).__name__, e)
    with ThreadPoolExecutor(max_workers=8) as ex:
        for b, res, err in ex.map(fetch, todo):
            if err:
                stats["builds_failed_fetch"] += 1
                stats["errors"].append("build %s: %s" % (b["build_id"], err))
                continue
            meta, tests = res
            fsf = meta["flight_script"]
            now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if tests is None:
                stats["builds_non_s4sysv"] += 1
                n = 0
            else:
                rows = result_rows(b, attributor.build(b["lab"], fsf), tests)
                db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?" * 18), rows)
                stats["rows_written"] += len(rows)
                n = len(rows)
            db.execute("INSERT OR REPLACE INTO builds (build_id, ts, lab, source, config, branch, number, status, "
                       "flight_script, ntests, ingested_at, vcs_number, maestro_tag, preset, usid, build_tag, "
                       "mdc_tag, saas_client, meta_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (b["build_id"], b["ts"], b["lab"], b["source"], b["config"], b["branch"],
                        b["number"], b["status"], fsf, None if tests is None else n, now,
                        meta["vcs_number"], meta["maestro_tag"], meta["preset"], meta["usid"],
                        meta["build_tag"], meta["mdc_tag"], meta["saas_client"], now))
            stats["builds_new"] += 1
            db.commit()
    db.commit()
    stats["errors"] = stats["errors"][:20]
    return stats


def enrich(get, art, db=None, force=False):
    """Backfill software identity (vcs_number, maestro_tag, preset, usid, build_tag, ...) on stored builds
    that have none yet (meta_at NULL), by GETting each build's params (+ launcher log for the USID).
    Idempotent: UPDATE only; results untouched. force=True redoes every build."""
    db = db or open_db()
    where = "ntests IS NOT NULL" + ("" if force else " AND meta_at IS NULL")
    ids = [r[0] for r in db.execute("SELECT build_id FROM builds WHERE %s" % where)]
    stats = {"builds": len(ids), "updated": 0, "with_usid": 0, "failed": 0, "errors": []}

    def one(bid):
        try:
            return bid, fetch_meta(get, bid, art), None
        except Exception as e:
            return bid, None, "%s: %s" % (type(e).__name__, e)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with ThreadPoolExecutor(max_workers=8) as ex:
        for bid, meta, err in ex.map(one, ids):
            if err:
                stats["failed"] += 1
                stats["errors"].append("build %s: %s" % (bid, err))
                continue
            db.execute("UPDATE builds SET vcs_number=?, maestro_tag=?, preset=?, usid=?, build_tag=?, mdc_tag=?,"
                       " saas_client=?, meta_at=? WHERE build_id=?",
                       (meta["vcs_number"], meta["maestro_tag"], meta["preset"], meta["usid"], meta["build_tag"],
                        meta["mdc_tag"], meta["saas_client"], now, bid))
            stats["updated"] += 1
            stats["with_usid"] += 1 if meta["usid"] else 0
    db.commit()
    stats["errors"] = stats["errors"][:20]
    return stats


def reattribute(attributor, db=None):
    """Recompute variant/subsystem/facet/speed of stored rows from builds.flight_script (e.g. after the
    catalogue improved, or a multi-feature positional rule is confirmed). Statuses are untouched."""
    db = db or open_db()
    n = 0
    for bid, ts, lab, src, br, fsf in db.execute(
            "SELECT build_id, ts, lab, source, branch, flight_script FROM builds WHERE ntests IS NOT NULL").fetchall():
        binding = attributor.build(lab, fsf)
        rows = db.execute("SELECT run_idx, test_name FROM results WHERE build_id=?", (bid,)).fetchall()
        for run, name in rows:
            vkey, feat, a, multi = bind_test(binding, name)
            db.execute("UPDATE results SET scenario_id=?, variant_key=?, feature_basename=?, candidates=?, multi=?,"
                       " subsystem=?, facet=?, speed=?, attr_src=? WHERE build_id=? AND run_idx=? AND test_name=?",
                       (a["scenario_id"], vkey, feat, json.dumps(binding["candidates"]) if multi else None,
                        int(multi), a["subsystem"], a["facet"], a["speed"], a["attr_src"], bid, run, name))
            n += 1
    db.commit()
    return n


# ------------------------------------------------------------------------- Phase 1b: rollup

def speed_bucket(speed, multi, candidates=None):
    """Speed bucket of a test. A multi-feature test with no single speed is 'mixed (multi)' when any
    candidate feature carries a speed token, else N/A."""
    if speed is not None:
        return "%dkt" % speed
    if multi and any(parse_speed(c, None)[0] is not None for c in (candidates or [])):
        return "mixed (multi)"
    return "N/A"


def _rate(p, a):
    return round(p / a, 4) if a else None


def _facet_rank(attr_src, facet):
    """Prefer catalogue/multi attribution with a known facet when a scenario test is classified differently."""
    known = attr_src in ("catalogue_variant", "catalogue_feature_other_lab", "catalogue_scenario", "multi", "override")
    return 0 if known and facet not in ("(unknown)", "(mixed)", None) else (1 if known else 2)


def _new_test(sub, facet, speed, multi, cands, rank, att):
    return {"sub": sub, "facet": facet, "speed": speed, "multi": multi,
            "cands": json.loads(cands) if cands else [], "rank": (rank, -att),
            "att": 0, "pass": 0, "fail": 0, "src": {}}


def _summarize(tests, list_cap):
    """tests: {id: {sub,facet,att,pass,fail,src{source:[att,pass]}}} -> rollup block."""
    def agg(keyfn):
        out = {}
        for t in tests.values():
            g = out.setdefault(keyfn(t), {"tests": 0, "attempts": 0, "passes": 0, "ever_passed": 0})
            g["tests"] += 1
            g["attempts"] += t["att"]
            g["passes"] += t["pass"]
            g["ever_passed"] += 1 if t["pass"] else 0
        for g in out.values():
            g["pass_rate"] = _rate(g["passes"], g["attempts"])
            g["never_passed"] = g["tests"] - g["ever_passed"]
        return out

    def nest(keyfn):
        res = {}
        for (a, b), g in sorted(agg(keyfn).items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
            res.setdefault(str(a), {})[str(b)] = g
        return res
    never, flaky = [], []
    for ident, t in sorted(tests.items(), key=lambda kv: str(kv[0])):
        rec = list(ident) + [t["sub"], t["facet"], t["att"], t["pass"]]
        if t["pass"] == 0:
            never.append(rec)
        elif t["fail"] > 0:
            flaky.append(rec + [t["fail"]])
    per_source = {}
    for name in ("nightly", "saas"):
        keys = [t for t in tests.values() if name in t["src"]]
        att = sum(t["src"][name][0] for t in keys)
        ps = sum(t["src"][name][1] for t in keys)
        per_source[name] = {"tests": len(keys), "attempts": att, "passes": ps, "pass_rate": _rate(ps, att),
                            "ever_passed": sum(1 for t in keys if t["src"][name][1] > 0)}
    # three MUTUALLY-EXCLUSIVE buckets from the per-source id sets; ever_passed = passed in ANY source
    buckets = {"both": [], "nightly_only": [], "saas_only": []}
    for t in tests.values():
        k = "both" if len(t["src"]) == 2 else ("nightly_only" if "nightly" in t["src"] else "saas_only")
        buckets[k].append(t)
    src = {}
    for k, ts in buckets.items():
        ep = sum(1 for t in ts if t["pass"])
        src[k] = {"tests": len(ts), "ever_passed": ep, "never_passed": len(ts) - ep,
                  "ever_passed_pct": round(100.0 * ep / len(ts), 1) if ts else None}
    src["total"] = sum(v["tests"] for v in src.values())
    assert src["total"] == len(tests)
    cols = ["test_id|variant_key", "scenario_name", "subsystem", "facet", "attempts", "passes"]
    return {
        "totals": {"tests": len(tests), "attempts": sum(t["att"] for t in tests.values()),
                   "passes": sum(t["pass"] for t in tests.values()),
                   "ever_passed": sum(1 for t in tests.values() if t["pass"]),
                   "never_passed": len(never), "flaky": len(flaky)},
        "by_subsystem": agg(lambda t: str(t["sub"])),
        "by_subsystem_facet": nest(lambda t: (t["sub"], t["facet"])),
        "by_source": src,
        "per_source": per_source,
        "never_passed": {"count": len(never), "truncated": len(never) > list_cap,
                         "columns": cols, "items": never[:list_cap]},
        "flaky": {"count": len(flaky), "truncated": len(flaky) > list_cap,
                  "columns": cols + ["fails"], "items": flaky[:list_cap]},
    }, agg, nest


def _short(v, n=10):
    return v[:n] if v else None


def software_key(b):
    """(kind, full key, display) from a builds row dict: the real USID when the build has one, else the
    exact code revision (vcs_number); display is the short form."""
    if b.get("usid"):
        return "usid", b["usid"], b["usid"][:10]
    if b.get("vcs_number"):
        return "vcs", b["vcs_number"], b["vcs_number"][:10]
    return "unknown", "(unknown)", "(unknown)"


def _run_pct(clean, n):
    return round(100.0 * clean / n, 1) if n else None


def _run_block(runs, tfb, cell_of, lab_of, sp_runs):
    """Per-RUN (operational reliability) view of one slice. A run = one test (sid) in one build (bid) with a critical/review row, in a
    conclusive build (trigger not failed); clean = CLS.build_clean over that run's critical/review rows (the last_night critical_clean_runs rule).
    runs {(sid, bid): [fail, ok]}; sp_runs {(speed bucket, sid, bid): [fail, ok]} (a run spanning speeds counts in each bucket, so buckets overlap)."""
    def tally(items):
        d = {}
        for key, (f, ok) in items:
            e = d.setdefault(key, {"critical_runs": 0, "critical_clean_runs": 0})
            e["critical_runs"] += 1
            e["critical_clean_runs"] += CLS.build_clean(f, ok)
        return {k: dict(v, critical_clean_pct=_run_pct(v["critical_clean_runs"], v["critical_runs"])) for k, v in d.items()}
    ok_runs = [(k, v) for k, v in runs.items() if k[1] not in tfb]
    tot = tally([(0, v) for k, v in ok_runs]).get(0, {"critical_runs": 0, "critical_clean_runs": 0, "critical_clean_pct": None})
    return dict(tot,
                by_subsystem=dict(sorted(tally([(cell_of[k[0]], v) for k, v in ok_runs]).items())),
                by_lab=dict(sorted(tally([(lab_of[k[1]], v) for k, v in ok_runs]).items())),
                by_speed=dict(sorted(tally([(k[0], v) for k, v in sp_runs.items() if k[2] not in tfb]).items(),
                                     key=lambda kv: _speed_order(kv[0]))))


def _slice(db, keyfn, top=60, breakdown=False, cmap=None, scope=None, readiness_list=False, speed_lab=False, now=None):
    """Scenario-level pass-rate / ever-passed grouped by keyfn(build row) -> (key, display, kind, extra).
    scope: optional set of scenario ids (authored manifest); the SCENARIO-level inputs (scenario_health, readiness and the
    breakdown's run_scenarios / clean_run_pct) only see scenarios inside it. Test-level counts (tests, attempts, pass_rate,
    ever_passed, breakdown tests) are unscoped.
    readiness_list: also emit readiness["scenarios"] (published `tests`), one {id, sub, tier} per scenario of the slice (see _readiness_list).
    speed_lab: also emit scenario_health.by_speed (same buckets / health as the global scenario_health_by_speed, restricted to the
    slice) and runs_by_lab {lab: {runs_30d = builds of the slice in the last 30 d (runtotals unit), run_scenarios}} (needs `now`)."""
    cols = ("build_id", "lab", "source", "branch", "ts", "usid", "vcs_number", "build_tag", "maestro_tag", "preset")
    builds = {r[0]: dict(zip(cols, r)) for r in db.execute("SELECT %s FROM builds WHERE %s" % (",".join(cols), KEEP_B))}
    groups = {}
    for bid, sid, vkey, name, st, sub, facet, asrc, n, speed, multi, cands in db.execute(
            "SELECT build_id, scenario_id, variant_key, test_name, status, subsystem, facet, attr_src, COUNT(*), speed, multi, candidates "
            "FROM results WHERE status IN ('SUCCESS','FAILURE') AND " + KEEP + " "
            "GROUP BY build_id, scenario_id, variant_key, test_name, status, subsystem, facet, attr_src, speed, multi, candidates"):
        b = builds.get(bid)
        if b is None:
            continue
        key = keyfn(b)
        g = groups.setdefault(key, {"tests": {}, "builds": set(), "labs": set(), "src": set(),
                                    "first": b["ts"], "last": b["ts"], "branches": set(), "usids": set(),
                                    "tags": set(), "vcs": set()})
        if speed_lab and cmap is not None:      # run-level (operational reliability) inputs; not scope-limited, like last_night
            if st == "FAILURE" and CLS.is_trigger(name):
                g.setdefault("rtf", set()).add(bid)
            if sid:
                rk3 = (_facet_rank(asrc, facet), -n)
                if rk3 < g.setdefault("rcell", {}).get(sid, ((9, 0), None))[0]:
                    g["rcell"][sid] = (rk3, str(sub))
                if CLS.is_critical_test(cmap.get((sid, name), "review")):
                    i_ = 0 if st == "FAILURE" else 1
                    g.setdefault("rn", {}).setdefault((sid, bid), [0, 0])[i_] += n
                    g.setdefault("rnsp", {}).setdefault((speed_bucket(speed, multi, json.loads(cands) if cands else []), sid, bid), [0, 0])[i_] += n
        t = g["tests"].setdefault((sid if sid else vkey, name), [0, 0, (9, 0), None, None])
        t[0] += n
        t[1] += n if st == "SUCCESS" else 0
        if sid and (scope is None or sid in scope):    # scenario-level health inputs (same definitions as scenario_health(); NULL scenario ids skipped)
            sh = g.setdefault("sc", {}).setdefault(sid, {"tests": {}, "builds": {}, "blab": {}, "cell": None,
                                                         "rank": (9, 0)})
            sh["blab"][bid] = b["lab"]
            rk2 = (_facet_rank(asrc, facet), -n)
            if rk2 < sh["rank"]:     # scenario's own (subsystem, facet) cell: its best-attributed rows
                sh["rank"], sh["cell"] = rk2, (str(sub), str(facet))
            tt = sh["tests"].setdefault(name, [0, 0])
            tt[0] += n
            tt[1] += n if st == "SUCCESS" else 0
            bb = sh["builds"].setdefault(bid, [0, 0])
            bb[0 if st == "FAILURE" else 1] += n
            if cmap is not None:
                _acc_crit(sh, cmap, sid, name, bid, st, n)
            if speed_lab and cmap is not None:      # per-speed-bucket copy of the scenario view, as scenario_health_by_speed builds it
                sp = g.setdefault("sp", {}).setdefault(speed_bucket(speed, multi, json.loads(cands) if cands else []), {}) \
                      .setdefault(sid, {"tests": {}, "builds": {}})
                st_ = sp["tests"].setdefault(name, [0, 0])
                st_[0] += n
                st_[1] += n if st == "SUCCESS" else 0
                sp["builds"].setdefault(bid, [0, 0])[0 if st == "FAILURE" else 1] += n
                _acc_crit(sp, cmap, sid, name, bid, st, n)
        tl = g.setdefault("lab_tests", {}).setdefault((b["lab"], (sid if sid else vkey, name)), [0, 0])
        tl[0] += n
        tl[1] += n if st == "SUCCESS" else 0
        rk = (_facet_rank(asrc, facet), -n)
        if rk < t[2]:          # best-attributed (then biggest) group names this scenario test, as in the headline
            t[2], t[3], t[4] = rk, sub, facet
        g["builds"].add(bid); g["labs"].add(b["lab"]); g["src"].add(b["source"]); g["branches"].add(b["branch"])
        g["first"] = min(g["first"], b["ts"]); g["last"] = max(g["last"], b["ts"])
        for fld, k in (("usid", "usids"), ("build_tag", "tags"), ("vcs_number", "vcs")):
            if b.get(fld):
                g[k].add(b[fld] if fld != "vcs_number" else b[fld][:10])
    for b in builds.values():       # every build of the slice, results or not (runs_by_lab counts executions, like runtotals)
        if keyfn(b) in groups:
            groups[keyfn(b)].setdefault("allb", set()).add(b["build_id"])
    rows = []
    for key, g in groups.items():
        att = sum(t[0] for t in g["tests"].values())
        ps = sum(t[1] for t in g["tests"].values())
        ep = sum(1 for t in g["tests"].values() if t[1] > 0)
        nev = len(g["tests"])
        item = {"key": key[0], "kind": key[1], "tests": nev, "attempts": att, "passes": ps,
                     "pass_rate": _rate(ps, att), "ever_passed": ep, "never_passed": nev - ep,
                     "builds": len(g["builds"]), "labs": sorted(g["labs"]), "sources": sorted(g["src"]),
                     "first_ts": g["first"], "last_ts": g["last"],
                     "tags": sorted(g["tags"]), "usids": sorted(g["usids"])[:5],
                     "vcs": sorted(g["vcs"])[:5]}
        if key[1] == "usid":
            item["usid"] = sorted(g["usids"])[0] if g["usids"] else None    # FULL usid (key is the short form)
        if breakdown:
            scs = g.get("sc", {})
            nsc = len(scs)
            clean = sum(1 for x in scs.values() if any(f == 0 and ok > 0 for f, ok in x["builds"].values()))
            green = sum(1 for x in scs.values() if x["tests"] and all(t[1] > 0 for t in x["tests"].values()))
            item["scenario_health"] = {
                "run_scenarios": nsc, "clean_run": clean, "fully_green": green,
                "clean_run_pct": round(100.0 * clean / nsc, 1) if nsc else None,
                "fully_green_pct": round(100.0 * green / nsc, 1) if nsc else None}
            if cmap is not None:
                item["scenario_health"]["critical"] = _crit_block(scs)
                item["scenario_health"]["readiness"] = _readiness([_crit_flags(x) for x in scs.values()], nsc)
                if readiness_list:
                    item["scenario_health"]["readiness"]["scenarios"] = _readiness_list(scs)
                if speed_lab:
                    sp = g.get("sp", {})
                    item["scenario_health"]["by_speed"] = {k: _sc_health(sp[k]) for k in sorted(sp, key=_speed_order)}
                    cut = ((now or datetime.datetime.now(datetime.timezone.utc)) - datetime.timedelta(days=WINDOW_DAYS)
                           ).strftime("%Y-%m-%dT%H:%M:%SZ")
                    rbl = {}
                    for bid_ in g["allb"]:
                        r_ = rbl.setdefault(builds[bid_]["lab"], {"runs_30d": 0, "run_scenarios": 0})
                        r_["runs_30d"] += builds[bid_]["ts"] >= cut
                    for x in scs.values():
                        for lab_ in set(x["blab"].values()):
                            rbl[lab_]["run_scenarios"] += 1
                    item["runs_by_lab"] = dict(sorted(rbl.items()))
                    item["runs"] = _run_block(g.get("rn", {}), g.get("rtf", set()), {k: v[1] for k, v in g.get("rcell", {}).items()},
                                              {b_: builds[b_]["lab"] for b_ in g["allb"]}, g.get("rnsp", {}))
            bd, bl = {}, {}
            cell = {}
            for tid, t in g["tests"].items():
                cell[tid] = (str(t[3]), str(t[4]))
                x = bd.setdefault(cell[tid], [0, 0, 0, 0])
                x[0] += 1; x[1] += 1 if t[1] else 0; x[2] += t[0]; x[3] += t[1]
            # per-lab pivot: same cell the test is binned in above; only labs with rows for that cell appear
            for (lab, tid), tl in g["lab_tests"].items():
                x = bl.setdefault((cell[tid], lab), [0, 0, 0, 0])
                x[0] += 1; x[1] += 1 if tl[1] else 0; x[2] += tl[0]; x[3] += tl[1]
            # scenario-level clean-run% per cell and per cell x lab (a scenario sits in its own best-attributed cell)
            scn_cell, scn_lab = {}, {}
            for sid, x in scs.items():
                c = x["cell"] or ("None", "None")
                cl = any(f == 0 and ok > 0 for f, ok in x["builds"].values())
                fcl = any(CLS.build_clean(f, ok) for f, ok in _cb(x).values())
                e = scn_cell.setdefault(c, [0, 0, 0]); e[0] += 1; e[1] += 1 if cl else 0; e[2] += 1 if fcl else 0
                for lab in set(x["blab"].values()):
                    cl_l = any(f == 0 and ok > 0 for bid2, (f, ok) in x["builds"].items() if x["blab"][bid2] == lab)
                    fcl_l = any(CLS.build_clean(f, ok) for bid2, (f, ok) in _cb(x).items() if x["blab"][bid2] == lab)
                    e = scn_lab.setdefault((c, lab), [0, 0, 0]); e[0] += 1; e[1] += 1 if cl_l else 0
                    e[2] += 1 if fcl_l else 0

            def sp(e):
                o = {"run_scenarios": e[0], "clean_run_pct": round(100.0 * e[1] / e[0], 1) if e[0] else None}
                if cmap is not None:
                    o["critical"] = {"clean_run_pct": round(100.0 * e[2] / e[0], 1) if e[0] else None}
                return o
            item["breakdown"] = [{"subsystem": a, "facet": f, "tests": x[0], "ever_passed": x[1],
                                  "pass_rate": _rate(x[3], x[2]), **sp(scn_cell.get((a, f), [0, 0, 0])),
                                  "by_lab": {lab: {"tests": y[0], "ever_passed": y[1], "pass_rate": _rate(y[3], y[2]),
                                                   **sp(scn_lab.get(((a, f), lab), [0, 0, 0]))}
                                             for (c, lab), y in sorted(bl.items()) if c == (a, f)}}
                                 for (a, f), x in sorted(bd.items())]
        rows.append(item)
    rows.sort(key=lambda r: r["last_ts"], reverse=True)
    return {"count": len(rows), "truncated": len(rows) > top, "items": rows[:top]}


def _software_slices(db, cmap, scope=None, now=None):
    def sw(b):
        kind, full, disp = software_key(b)
        return (disp, kind)
    return {
        "software_note": ("Scenario-level (test_id, scenario_name) pass-rate by the software the build ran on. "
                          "Each item's test_health / readiness / breakdown test counts are scoped to the AUTHORED manifest (same as test_health.overall; scenario-level numbers are not). "
                          "by_software key = real USID (launcher log 'Discovered simulation USID') when the build "
                          "has one, else vcs_number; short = first 10 chars; tags = every distinct build_tag seen under that key (multi-tag expected). A USID identifies a software build and can span labs "
                          "(9bfcc81bed ran on CRITL and SCITL2). Sorted newest first."),
        "by_software": _slice(db, sw, breakdown=True, cmap=cmap, scope=scope, readiness_list=True,
                                speed_lab=True, now=now),   # per-test readiness list: by_software ONLY (rollup size)
        "by_build_tag": _slice(db, lambda b: (b["build_tag"] or "(none)", "build_tag")),
        "by_maestro_tag": _slice(db, lambda b: (b["maestro_tag"] or "(none)", "maestro_tag")),
    }


RELEASES_JSON = TERMS.out_path("s4sysv-releases.json")


def by_release(db, cmap, path=None, scope=None):
    """scenario_health (scenario-clean + critical, with the per-subsystem/lab breakdown) per RELEASE: builds are mapped usid ->
    release tag via s4sysv-releases.json (written by s4sysv-releases.py); builds with no mapped release are grouped
    under '(no release)'. Each item also carries released (date) and usids. Empty if the map is unavailable."""
    try:
        with open(path or RELEASES_JSON) as f:
            rel = json.load(f).get("by_usid", {})
    except (OSError, ValueError):
        return {"count": 0, "truncated": False, "items": []}

    def key(b):
        r = rel.get(b.get("usid") or "")
        return ((r["tag"], "release") if r and r.get("tag") else ("(no release)", "release"))
    out = _slice(db, key, breakdown=True, cmap=cmap, scope=scope)
    dates = {}
    for u, r in rel.items():
        dates.setdefault(r.get("tag"), r.get("released"))
    for it in out["items"]:
        it["released"] = dates.get(it["key"])
    out["items"].sort(key=lambda i: (i["released"] or "0000", i["key"]), reverse=True)
    return out


PT = ZoneInfo("America/Los_Angeles")
CYCLE_HOUR = 8     # the nightly cycle runs 08:00 -> 08:00 Pacific (same window as the nightly report)


def last_night_window(now=None):
    """Last COMPLETED 08:00->08:00 PT cycle as (start, end) aware PT datetimes: end = the most recent 08:00 PT
    not after `now`, start = the 08:00 PT before it (wall-clock, DST-safe)."""
    now = (now or datetime.datetime.now(datetime.timezone.utc)).astimezone(PT)
    end = now.replace(hour=CYCLE_HOUR, minute=0, second=0, microsecond=0)
    if end > now:
        end -= datetime.timedelta(days=1)
    start = end - datetime.timedelta(days=1)
    start = start.replace(hour=CYCLE_HOUR)   # re-pin wall clock across a DST change
    return start, end


def newly_clean(db, cmap, u0, u1):
    """Scenarios whose FIRST-EVER critical-tests-clean (resp. scenario-clean) build in the whole store finished inside
    [u0, u1). Per build and scenario: scenario-clean = no FAILURE and >=1 SUCCESS; critical-tests-clean = same rule on
    the critical/review rows (CLS.build_clean, so it follows critical_clean.require_critical_pass). Output keys stay
    {feature: critical-tests-clean sids, raw: scenario-clean sids} (newly_clean was declared well-named). Usually empty."""
    first_raw, first_crit = {}, {}
    cur, rows = None, None

    def flush():
        if cur is None:
            return
        sid, ts = cur[0], cur[2]
        if not rows["rf"] and rows["ro"] and (sid not in first_raw or ts < first_raw[sid]):
            first_raw[sid] = ts
        if CLS.build_clean(rows["cf"], rows["co"]) and (sid not in first_crit or ts < first_crit[sid]):
            first_crit[sid] = ts
    for sid, bid, ts, name, st, n in db.execute(
            "SELECT scenario_id, build_id, MIN(ts), test_name, status, COUNT(*) FROM results "
            "WHERE scenario_id IS NOT NULL AND status IN ('SUCCESS','FAILURE') AND " + KEEP + " "
            "GROUP BY scenario_id, build_id, test_name, status ORDER BY scenario_id, build_id"):
        if cur is None or (sid, bid) != cur[:2]:
            flush()
            cur, rows = (sid, bid, ts), {"rf": 0, "ro": 0, "cf": 0, "co": 0}
        rows["rf" if st == "FAILURE" else "ro"] += n
        if CLS.is_critical_test(cmap.get((sid, name), "review")):
            rows["cf" if st == "FAILURE" else "co"] += n
    flush()
    inwin = lambda d: sorted((sid for sid, ts in d.items() if u0 <= ts < u1), key=lambda v: (len(v), v))
    return {"feature": inwin(first_crit), "raw": inwin(first_raw)}


def newly_clean_variants(db, cmap, u0, u1):
    """newly_clean at (test id, flight-script basename, lab) grain. A build belongs to ONE variant (the feature basename carrying most
    of its file-bound rows, as in tests.json variants[]; builds with no bound rows are unattributable and skipped) and to its lab.
    feature = (variant, lab) whose FIRST-EVER critical-clean build (all store history, same per-build rule as variants[].cells.clean:
    trigger ok + CLS.build_clean) has ts inside [u0, u1); raw = same for the first-ever test-clean build (no FAILURE row, >=1 pass).
    Each entry {id, variant, speed, lab}; speed = most-rowed results.speed of that first build (may be None)."""
    bld = {}    # (sid, bid) -> accumulated flags
    for sid, bid, ts, fb, lb, sp, name, st, n in db.execute(
            "SELECT scenario_id, build_id, MIN(ts), feature_basename, MIN(lab), speed, test_name, status, COUNT(*) FROM results "
            "WHERE scenario_id IS NOT NULL AND status IN ('SUCCESS','FAILURE') AND " + KEEP + " "
            "GROUP BY scenario_id, build_id, feature_basename, speed, test_name, status"):
        b = bld.setdefault((sid, bid), {"ts": ts, "lab": lb, "rf": 0, "ro": 0, "cf": 0, "co": 0, "trig": False, "fb": {}, "sp": {}})
        b["ts"] = min(b["ts"], ts)
        b["lab"] = b["lab"] or lb
        b["rf" if st == "FAILURE" else "ro"] += n
        if CLS.is_critical_test(cmap.get((sid, name), "review")):
            b["cf" if st == "FAILURE" else "co"] += n
        if st == "FAILURE" and CLS.is_trigger(name):
            b["trig"] = True
        if fb:
            b["fb"][fb] = b["fb"].get(fb, 0) + n
            if sp is not None:
                d = b["sp"].setdefault(fb, {})
                d[sp] = d.get(sp, 0) + n
    first = {"feature": {}, "raw": {}}      # (sid, variant, lab) -> (ts, speed)
    for (sid, bid), b in bld.items():
        if not b["fb"]:
            continue
        var = min(b["fb"], key=lambda k: (-b["fb"][k], k))
        sps = b["sp"].get(var, {})
        spd = max(sps, key=lambda k: (sps[k], -k)) if sps else None
        key = (sid, var, b["lab"])
        for kind, ok in (("feature", not b["trig"] and CLS.build_clean(b["cf"], b["co"])), ("raw", not b["rf"] and b["ro"])):
            if ok and (key not in first[kind] or b["ts"] < first[kind][key][0]):
                first[kind][key] = (b["ts"], spd)
    out = {}
    for kind, d in first.items():
        out[kind] = [{"id": sid, "variant": var, "speed": sp, "lab": lb}
                     for (sid, var, lb), (ts, sp) in sorted(d.items(), key=lambda kv: (len(str(kv[0][0])), str(kv[0][0]), kv[0][1], str(kv[0][2])))
                     if u0 <= ts < u1]
    return out


def run_verdicts(db, cmap, u0=None, u1=None):
    """Per-RUN verdict records, the single source of the run-level rule (last_night's critical_runs / critical_clean_runs /
    test_clean_runs AND the Databricks s4sysv_build_verdicts writer both consume this). A run = one test (scenario_id) in one
    build. Returns (runs, tfb): runs = {(sid, build_id): rec}, tfb = builds whose TRIGGER step FAILED (fault never injected -> the
    whole build is inconclusive). [u0, u1) bounds result ts (UTC ISO); u0 None = the whole store, u1 None = open-ended. rec: lab, f/ok (critical+review
    FAILURE/SUCCESS rows), runfail (any FAILURE row), cell (best-attributed subsystem), facet, speed, feature, ts, rows (attempted),
    names (distinct scenarios), scaf_f / excl_f (FAILURE rows of scaffolding / excluded class)."""
    win, args = " AND ts >= ?", (u0,)
    if u0 is None:
        win, args = "", ()
    elif u1 is not None:
        win, args = win + " AND ts < ?", (u0, u1)
    tfb = {r[0] for r in db.execute("SELECT build_id, test_name FROM results WHERE status='FAILURE' AND " + KEEP + win, args)
           if CLS.is_trigger(r[1])}
    runs, cellcnt = {}, {}
    for bid, sid, name, ts, sb, fc, lb, st, asrc, sp, multi, cands, feat in db.execute(
            "SELECT build_id, scenario_id, test_name, ts, subsystem, facet, lab, status, attr_src, speed, multi, candidates, "
            "feature_basename FROM results WHERE status IN ('SUCCESS','FAILURE') AND " + KEEP + win + " ORDER BY ts, build_id, test_name", args):
        if not sid:
            continue
        key = (str(sb), _facet_rank(asrc, fc))
        cc_ = cellcnt.setdefault(sid, {}).setdefault(key, [0, str(fc), speed_bucket(sp, multi, json.loads(cands) if cands else None)])
        cc_[0] += 1
        r = runs.setdefault((sid, bid), {"lab": lb, "f": 0, "ok": 0, "runfail": False, "ts": ts, "feature": feat, "rows": 0,
                                         "names": set(), "scaf_f": 0, "excl_f": 0})
        r["rows"] += 1
        r["names"].add(name)
        cls = cmap.get((sid, name), "review")
        if st == "FAILURE":
            r["runfail"] = True      # any scenario row failed (scaffolding included): not test-clean
            r["scaf_f"] += cls == "scaffolding"
            r["excl_f"] += cls == "excluded"
        if CLS.is_critical_test(cls):
            r["f" if st == "FAILURE" else "ok"] += 1
    for (sid, bid), r in runs.items():
        key, val = min(cellcnt[sid].items(), key=lambda kv: (kv[0][1], -kv[1][0], kv[0][0]))
        r["cell"], r["facet"], r["speed"] = key[0], val[1], val[2]
    return runs, tfb


def last_night(db, now=None, cmap=None):
    start, end = last_night_window(now)
    u0 = start.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    u1 = end.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    binfo = {r[0]: r[1:] for r in db.execute("SELECT build_id, usid, build_tag FROM builds WHERE " + KEEP_B)}
    cmap = cmap if cmap is not None else CLS.compute_classes(db, CLS.load_config())["map"]
    run_recs, tfb = run_verdicts(db, cmap, u0, u1)      # trigger failed -> build inconclusive

    def new():
        return {"tests": set(), "att": 0, "pass": 0, "fail": 0, "builds": set(), "failed": set(),
                "sc": set(), "scfail": set(), "cscfail": set()}
    tot, sub, subfac, lab, src, usid = new(), {}, {}, {}, {}, {}
    sublab = {}     # (subsystem, lab) -> group, for the subsystem x lab matrix
    usid_meta = {}
    for bid, sid, vkey, name, sb, fc, lb, so, st, asrc in db.execute(
            "SELECT build_id, scenario_id, variant_key, test_name, subsystem, facet, lab, source, status, attr_src FROM results "
            "WHERE ts >= ? AND ts < ? AND status IN ('SUCCESS','FAILURE') AND " + KEEP, (u0, u1)):
        tid = (sid if sid else vkey, name)
        us, tag = binfo.get(bid, (None, None))
        groups = [tot, sub.setdefault(str(sb), new()), subfac.setdefault((str(sb), str(fc)), new()),
                  lab.setdefault(lb, new()), src.setdefault(so, new()), sublab.setdefault((str(sb), lb), new())]
        if us:
            groups.append(usid.setdefault(us, new()))
            m = usid_meta.setdefault(us, {"tags": set(), "labs": set()})
            if tag:
                m["tags"].add(tag)
            m["labs"].add(lb)
        for g in groups:
            g["tests"].add(tid)
            g["att"] += 1
            g["builds"].add(bid)
            if sid:
                g["sc"].add(sid)
            if st == "SUCCESS":
                g["pass"] += 1
            else:
                g["fail"] += 1
                g["failed"].add(bid)
                if sid:
                    g["scfail"].add(sid)
                    if bid not in tfb and CLS.is_critical_test(cmap.get((sid, name), "review")):
                        g["cscfail"].add(sid)     # failed on a critical/review test (critical-tests view)

    # Run-level (execution) counts: a run = one test (test_id) in one build, belonging to exactly ONE lab (the build's) and ONE
    # subsystem (the test's own best-attributed one that night, as _slice bins it), so labs sum to the subsystem and subsystems
    # to the totals exactly. critical_runs = runs where a critical/review scenario ran in a conclusive build (trigger not failed);
    # critical_clean_runs = of those, the build-level critical-clean rule (CLS.build_clean) evaluated on that run's critical/review rows;
    # test_clean_runs = of those, runs with ZERO FAILURE rows at all (stricter, so <= critical_clean_runs; same denominator critical_runs).
    rc = lambda: {"critical_runs": 0, "critical_clean_runs": 0, "test_clean_runs": 0}
    run_tot, run_sub, run_lab, run_sublab = rc(), {}, {}, {}
    for (sid, bid), rn in run_recs.items():
        if bid in tfb or rn["f"] + rn["ok"] == 0:      # inconclusive build, or no critical/review row ran in this run
            continue
        cell = rn["cell"]
        clean = CLS.build_clean(rn["f"], rn["ok"])
        tclean = not rn["runfail"]      # zero FAILURE rows over ALL the run's rows (>=1 pass is implied: the run has a critical/review row)
        for d in (run_tot, run_sub.setdefault(cell, rc()), run_lab.setdefault(rn["lab"], rc()),
                  run_sublab.setdefault((cell, rn["lab"]), rc())):
            d["critical_runs"] += 1
            d["critical_clean_runs"] += clean
            d["test_clean_runs"] += tclean

    def fmt(g, builds=False):
        o = {"tests": len(g["tests"]), "attempts": g["att"], "passes": g["pass"], "fails": g["fail"],
             "pass_rate": _rate(g["pass"], g["att"])}
        if builds:
            o["builds"] = len(g["builds"])
            o["failed_builds"] = len(g["failed"])
        run, bad = len(g["sc"]), len(g["scfail"])      # scenario level: failed = >=1 FAILURE row that night
        o.update(run_scenarios=run, clean_scenarios=run - bad, failed_scenarios=bad,
                 clean_pct=round(100.0 * (run - bad) / run, 1) if run else None)
        cbad = len(g["cscfail"])      # critical view: only critical/review failures count; run_scenarios is unchanged
        o["critical"] = {"clean_scenarios": run - cbad, "failed_scenarios": cbad,
                        "clean_pct": round(100.0 * (run - cbad) / run, 1) if run else None}
        return o
    return {
        "window": {"start": start.isoformat(), "end": end.isoformat(), "tz": "America/Los_Angeles",
                   "start_utc": u0, "end_utc": u1},
        "note": ("Results whose build finished in the window. A TEST is a .feature file (test_id); a SCENARIO is one Gherkin Scenario: block inside it. "
                 "scenarios = distinct (test_id, scenario_name); "
                 "attempts/passes/fails count scenario-runs; a build is failed if ANY scenario in it failed. "
                 "run_tests = distinct test_id that ran; failed_tests = >=1 FAILURE row that night; "
                 "clean_tests = run - failed. Test counts are per group, so subsystem/lab/source rows can sum above totals. "
                 "Each group also has a nested `critical` {clean_tests, failed_tests, clean_pct}: same run_tests, "
                 "but only critical/review scenario failures make a test failed (scaffolding/excluded discounted). "
                 "critical_runs / critical_clean_runs (totals, by_subsystem, by_subsystem[].by_lab, by_lab) count EXECUTIONS: a run = one test in one build "
                 "(one lab, one subsystem), so labs sum to the subsystem and subsystems to totals exactly; critical_runs = runs whose critical/review scenarios "
                 "ran in a conclusive build, critical_clean_runs = those with no critical/review failure (+ >=1 pass per config); rate = clean / runs. test_clean_runs = same runs with no FAILURE scenario at all (scaffolding included), over the same critical_runs."),
        "newly_clean": newly_clean(db, cmap, u0, u1),
        "newly_clean_variants": newly_clean_variants(db, cmap, u0, u1),
        "totals": {**fmt(tot, builds=True), **run_tot},
        "by_subsystem": [dict(subsystem=k, **fmt(g), **run_sub.get(k, rc()), by_lab={
                             lb: {**{f: fmt(sublab.get((k, lb)) or new())[f] for f in ("run_scenarios", "clean_scenarios", "clean_pct")},
                                  "critical": {f: fmt(sublab.get((k, lb)) or new())["critical"][f] for f in ("clean_scenarios", "clean_pct")},
                                  **run_sublab.get((k, lb), rc())}
                             # union: a run sits in its test's best subsystem, which may have no row on that lab that night
                             for lb in sorted({l for (sk, l) in list(sublab) + list(run_sublab) if sk == k})}) for k, g in sorted(sub.items())],
        "by_subsystem_facet": [dict(subsystem=k[0], facet=k[1], **fmt(g)) for k, g in sorted(subfac.items())],
        "by_lab": [dict(lab=k, **fmt(g, builds=True), **run_lab.get(k, rc())) for k, g in sorted(lab.items())],
        "by_source": {k: fmt(g, builds=True) for k, g in sorted(src.items())},
        "usids": [dict(usid=k, tags=sorted(usid_meta[k]["tags"]), labs=sorted(usid_meta[k]["labs"]),
                       tests=len(g["tests"]), pass_rate=_rate(g["pass"], g["att"]))
                  for k, g in sorted(usid.items(), key=lambda kv: -kv[1]["att"])],
    }


def build_health(db, now=None, weeks=5, cmap=None):
    """Clean-run rate per rolling 7-day bucket ending now (PT): clean build = 0 FAILURE rows (IGNORED != FAILURE).
    A build counts when it has >=1 attempted (SUCCESS/FAILURE) test. Buckets are [now-7(i+1)d, now-7i d), oldest->newest."""
    now = (now or datetime.datetime.now(datetime.timezone.utc)).astimezone(PT)
    cmap = cmap if cmap is not None else CLS.compute_classes(db, CLS.load_config())["map"]
    cb, tfb = {}, set()      # build_id -> [critical/review fail, ok] (grain build_id, same as the per-scenario critical_clean rule)
    for bid, sid, name, st, n in db.execute(
            "SELECT build_id, scenario_id, test_name, status, COUNT(*) FROM results "
            "WHERE status IN ('SUCCESS','FAILURE') AND " + KEEP + " GROUP BY build_id, scenario_id, test_name, status"):
        if st == "FAILURE" and CLS.is_trigger(name):
            tfb.add(bid)      # fault never injected -> inconclusive, not critical-clean
        if CLS.is_critical_test(cmap.get((sid, name), "review")):
            cb.setdefault(bid, [0, 0])[0 if st == "FAILURE" else 1] += n
    blds = [(r[0], r[1], r[2], bool(r[3]), r[0] not in tfb and CLS.build_clean(*cb.get(r[0], [0, 0]))) for r in db.execute(
        "SELECT r.build_id, r.ts, r.source, SUM(r.status='FAILURE')>0 FROM results r "
        "WHERE r.status IN ('SUCCESS','FAILURE') AND " + KEEP_R + " GROUP BY r.build_id")]
    iso = lambda dt_: dt_.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def pct(clean, n):
        return round(100.0 * clean / n, 1) if n else None

    def stats(rows):
        n = len(rows)
        c = sum(1 for x in rows if not x[3])
        cc = sum(1 for x in rows if x[4])
        return {"builds": n, "clean_builds": c, "clean_rate_pct": pct(c, n),
                "critical_clean_builds": cc, "critical_clean_rate_pct": pct(cc, n)}

    def buckets(rows):
        out = []
        for i in range(weeks - 1, -1, -1):
            lo, hi = now - datetime.timedelta(days=7 * (i + 1)), now - datetime.timedelta(days=7 * i)
            sel = [x for x in rows if iso(lo) <= x[1] < iso(hi)]
            out.append(dict(week_start=lo.date().isoformat(), week_end=hi.date().isoformat(), **stats(sel)))
        return out

    def block(rows):
        wk = buckets(rows)
        this, last = wk[-1], wk[-2]
        d = (round(this["clean_rate_pct"] - last["clean_rate_pct"], 1)
             if this["clean_rate_pct"] is not None and last["clean_rate_pct"] is not None else None)
        cd = (round(this["critical_clean_rate_pct"] - last["critical_clean_rate_pct"], 1)
              if this["critical_clean_rate_pct"] is not None and last["critical_clean_rate_pct"] is not None else None)
        return {"this_week": {"clean_rate_pct": this["clean_rate_pct"], "builds": this["builds"],
                              "critical_clean_rate_pct": this["critical_clean_rate_pct"]},
                "last_week": {"clean_rate_pct": last["clean_rate_pct"], "builds": last["builds"],
                              "critical_clean_rate_pct": last["critical_clean_rate_pct"]},
                "delta_pts": d, "critical_delta_pts": cd, "overall": stats(rows), "weekly": wk}
    out = block(blds)
    out["note"] = ("clean build = 0 FAILURE rows (IGNORED != FAILURE); builds = those with >=1 attempted test. "
                   "Weeks are rolling 7-day buckets ending now (America/Los_Angeles dates), oldest->newest; "
                   "delta_pts = this_week - last_week. overall = whole store. critical_clean_builds = builds with no "
                   "critical/review FAILURE and >=1 critical/review pass (conclusive rule; scaffolding/excluded discounted); "
                   "critical_clean_rate_pct = critical_clean_builds / builds (inconclusive builds count as not clean).")
    out["as_of"] = now.isoformat()
    out["by_source"] = {src: block([x for x in blds if x[2] == src]) for src in ("nightly", "saas")}
    return out


COVERAGE_JSON = TERMS.out_path("s4sysv-coverage.json")


def authored_in_pipeline(path=None):
    """Authored scripted-flight scenario count, as published by s4sysv-coverage.py (None if unavailable)."""
    try:
        with open(path or COVERAGE_JSON) as f:
            c = json.load(f)
        t = c.get("totals", {})
        return t.get("authored_in_pipeline"), t.get("run_in_pipeline"), c.get("updated")
    except (OSError, ValueError):
        return None, None, None


def _acc_crit(sh, cmap, sid, name, bid, st, n):
    """Accumulate one result group into a scenario's CRITICAL-TESTS view: only critical/review tests count (scaffolding and
    excluded are discounted). sh gets ct = {build: {test: [att, pass]}}, cb = {build: [fail, ok]} (critical/review rows only) and
    tf = {build} whose TRIGGER (inject step) failed: the fault was never injected, so those builds are INCONCLUSIVE and are
    dropped by _cb()/_ct() before any clean / failing / ever-passed decision."""
    sh.setdefault("cb", {}).setdefault(bid, [0, 0])      # every build with an attempted row is evaluated
    if st == "FAILURE" and CLS.is_trigger(name):
        sh.setdefault("tf", set()).add(bid)
    if CLS.is_critical_test(cmap.get((sid, name), "review")):
        t = sh.setdefault("ct", {}).setdefault(bid, {}).setdefault(name, [0, 0])
        t[0] += n
        t[1] += n if st == "SUCCESS" else 0
        sh.setdefault("cb", {}).setdefault(bid, [0, 0])[0 if st == "FAILURE" else 1] += n


def _cb(x):
    """{build: [fail, ok]} of the CONCLUSIVE builds (trigger did not fail)."""
    tf = x.get("tf", ())
    return {b: v for b, v in x.get("cb", {}).items() if b not in tf}


def _ct(x):
    """{test: [att, pass]} over the conclusive builds."""
    tf, out = x.get("tf", ()), {}
    for b, tests in x.get("ct", {}).items():
        if b in tf:
            continue
        for name, (a, p) in tests.items():
            t = out.setdefault(name, [0, 0])
            t[0] += a
            t[1] += p
    return out


def _crit_flags(x):
    """(fully_green, clean_run, flaky) of one scenario's critical-tests view. clean = a build (grain build_id, SUCCESS/FAILURE rows) with NO
    critical/review failure (config critical_clean.require_critical_pass adds >=1 critical/review pass); fully_green = every attempted critical/review test ever passed."""
    ft, fb = _ct(x), _cb(x)
    clean = any(CLS.build_clean(f, ok) for f, ok in fb.values())
    inconclusive = not any(f + ok > 0 for f, ok in fb.values())     # no build where a critical/review test ran
    return (bool(ft) and all(t[1] > 0 for t in ft.values()), clean, clean and any(f > 0 for f, ok in fb.values()),
            inconclusive, bool(ft))


def _scenario_clean(x):
    return any(f == 0 and ok > 0 for f, ok in x["builds"].values())


def _crit_fmt(flags, n, flipped=None):
    """flags: list of (fully_green, clean, flaky) -> the nested `critical` block (mirrors the raw ever/never/flaky keys)."""
    g, c, fl = (sum(1 for x in flags if x[i]) for i in range(3))
    pct = lambda v: round(100.0 * v / n, 1) if n else None
    o = {"run_scenarios": n, "fully_green": g, "clean_run": c, "ever_passed_scenarios": c,
         "never_passed_scenarios": n - c, "flaky_scenarios": fl,
         "fully_green_pct": pct(g), "clean_run_pct": pct(c), "ever_passed_scenarios_pct": pct(c),
         "never_passed_scenarios_pct": pct(n - c), "flaky_scenarios_pct": pct(fl),
         "inconclusive_scenarios": sum(1 for x in flags if x[3])}
    if flipped is not None:
        o["flipped_never_passed"] = flipped
    return o


def _readiness(flags, n):
    """Three mutually exclusive scenario tiers from _crit_flags tuples (sum = n):
    verified_ready = critical-tests-clean on >=1 build; verified_failing = never critical-tests-clean but a critical/review test
    ran; never_verified = no critical/review test ever ran (every build aborts/short before the verification)."""
    ready = sum(1 for x in flags if x[1])
    never = sum(1 for x in flags if not x[1] and not x[4])
    failing = n - ready - never
    pct = lambda v: round(100.0 * v / n, 1) if n else None
    return {"run_scenarios": n, "verified_ready": ready, "verified_failing": failing, "never_verified": never,
            "verified_ready_pct": pct(ready), "verified_failing_pct": pct(failing), "never_verified_pct": pct(never)}


def _readiness_list(scs):
    """Per-scenario readiness tier for one slice, mirroring _readiness exactly (so the tier counts equal its verified_* counts):
    ready = clean on >=1 build; never = not clean and no critical/review test ran; failing = the rest. `sub` is the scenario's own
    (best-attributed) subsystem, the same cell the slice's breakdown bins it in ("None" when unattributed). Sorted by id."""
    out = []
    for sid, x in scs.items():
        f = _crit_flags(x)
        out.append({"id": sid, "sub": (x["cell"] or ("None", "None"))[0],
                    "tier": "ready" if f[1] else ("never" if not f[4] else "failing")})
    return sorted(out, key=lambda d: (len(str(d["id"])), str(d["id"])))


def _crit_block(scs):
    flags = [_crit_flags(x) for x in scs.values()]
    return _crit_fmt(flags, len(scs), sum(1 for x, f in zip(scs.values(), flags) if f[1] and not _scenario_clean(x)))


def _sc_health(scs):
    """scs: {sid: {"tests": {name: [att, pass]}, "builds": {bid: [fail, ok]}}} -> health counts (same definitions
    as scenario_health: clean_run = >=1 build with 0 FAILURE and >=1 SUCCESS; fully_green = every attempted test passed)."""
    n = len(scs)
    clean = sum(1 for x in scs.values() if any(f == 0 and ok > 0 for f, ok in x["builds"].values()))
    green = sum(1 for x in scs.values() if x["tests"] and all(t[1] > 0 for t in x["tests"].values()))
    return {"run_scenarios": n, "clean_run": clean, "fully_green": green,
            "clean_run_pct": round(100.0 * clean / n, 1) if n else None,
            "fully_green_pct": round(100.0 * green / n, 1) if n else None,
            "critical": _crit_block(scs),
            "readiness": _readiness([_crit_flags(x) for x in scs.values()], n)}


TEST_AUTOMATION_REPO = os.path.join(HOME, "repos/git.na.joby.aero/Joby/test_automation")


def authored_manifest(repo=None):
    """Distinct s4sysv_<id> in the committed .feature files of the test_automation repo (templates excluded) -- the SAME
    manifest s4sysv-coverage.py derives (logic duplicated here because that script runs main() on import and is left
    unchanged). Returns a set of id strings, or None if the repo is unreadable/empty (callers then do not scope)."""
    try:
        out = subprocess.run(["git", "ls-tree", "-r", "--name-only", "HEAD"], cwd=repo or TEST_AUTOMATION_REPO,
                             capture_output=True, text=True, timeout=120).stdout
    except Exception:                                          # noqa: BLE001
        return None
    ids = set()
    for p in out.splitlines():
        if p.endswith(".feature") and "/templates/" not in p:
            hit = re.search(r"s4sysv_(\d+)", p)
            if hit:
                ids.add(hit.group(1))
    return ids or None


_speed_order = lambda k: (k in ("N/A", "mixed (multi)"), int(k[:-2]) if k.endswith("kt") else 0)


def scenario_health_by_speed(db, cmap=None, scope=None):
    """scenario_health per airspeed bucket (same buckets as variant_level.by_speed). Speed is a VARIANT attribute, so
    a scenario run at several speeds appears in each of those buckets, judged on the rows at that speed only:
    run_scenarios = distinct scenario_id with rows in the bucket; buckets therefore overlap and do not sum to the total."""
    cmap = cmap if cmap is not None else CLS.compute_classes(db, CLS.load_config())["map"]
    by = {}
    for sid, bid, name, st, speed, multi, cands, n in db.execute(
            "SELECT scenario_id, build_id, test_name, status, speed, multi, candidates, COUNT(*) FROM results "
            "WHERE scenario_id IS NOT NULL AND status IN ('SUCCESS','FAILURE') AND " + KEEP + " "
            "GROUP BY scenario_id, build_id, test_name, status, speed, multi, candidates"):
        if scope is not None and sid not in scope:
            continue
        bucket = speed_bucket(speed, multi, json.loads(cands) if cands else [])
        sh = by.setdefault(bucket, {}).setdefault(sid, {"tests": {}, "builds": {}})
        tt = sh["tests"].setdefault(name, [0, 0])
        tt[0] += n
        tt[1] += n if st == "SUCCESS" else 0
        sh["builds"].setdefault(bid, [0, 0])[0 if st == "FAILURE" else 1] += n
        _acc_crit(sh, cmap, sid, name, bid, st, n)
    return {k: _sc_health(by[k]) for k in sorted(by, key=_speed_order)}


def scenario_health_by_source(db, cmap=None, scope=None):
    """scenario_health split by which source(s) ran the scenario: both / nightly_only / saas_only (mutually exclusive,
    sum to run_scenarios). Membership = >=1 result row from the source; health uses ALL of the scenario's rows."""
    cmap = cmap if cmap is not None else CLS.compute_classes(db, CLS.load_config())["map"]
    srcs, scs = {}, {}
    for sid, so in db.execute("SELECT DISTINCT scenario_id, source FROM results WHERE scenario_id IS NOT NULL AND " + KEEP):
        if scope is None or sid in scope:
            srcs.setdefault(sid, set()).add(so)
    for sid, bid, name, st, n in db.execute(
            "SELECT scenario_id, build_id, test_name, status, COUNT(*) FROM results "
            "WHERE scenario_id IS NOT NULL AND status IN ('SUCCESS','FAILURE') AND " + KEEP + " "
            "GROUP BY scenario_id, build_id, test_name, status"):
        sh = scs.setdefault(sid, {"tests": {}, "builds": {}})
        tt = sh["tests"].setdefault(name, [0, 0])
        tt[0] += n
        tt[1] += n if st == "SUCCESS" else 0
        sh["builds"].setdefault(bid, [0, 0])[0 if st == "FAILURE" else 1] += n
        _acc_crit(sh, cmap, sid, name, bid, st, n)
    out = {"both": {}, "nightly_only": {}, "saas_only": {}}
    for sid, ss in srcs.items():
        k = "both" if len(ss) == 2 else ("nightly_only" if "nightly" in ss else "saas_only")
        out[k][sid] = scs.get(sid, {"tests": {}, "builds": {}})
    return {k: _sc_health(v) for k, v in out.items()}


def scenario_health(db, authored=None, cmap=None, scope=None):
    """Scenario-first health over the whole store (scenario_id level; NULL scenario ids are skipped).
    fully_green: every distinct (scenario_id, test_name) ever passed (>=1 attempted test, 0 never-passed).
    clean_run:   >=1 build where the scenario had rows and ZERO FAILURE rows (and >=1 SUCCESS); IGNORED != FAILURE.
    scope: optional set of scenario ids (the AUTHORED manifest); scenarios outside it are dropped from every block here and
    listed in overall.excluded_not_authored, so run_scenarios / reliability / readiness all denominate over authored-and-ran."""
    cmap = cmap if cmap is not None else CLS.compute_classes(db, CLS.load_config())["map"]
    cin = {}    # sid -> critical-tests view (critical/review rows only), same shape as _acc_crit builds
    for sid, bid, name, st, n in db.execute(
            "SELECT scenario_id, build_id, test_name, status, COUNT(*) FROM results "
            "WHERE scenario_id IS NOT NULL AND status IN ('SUCCESS','FAILURE') AND " + KEEP + " "
            "GROUP BY scenario_id, build_id, test_name, status"):
        if scope is not None and sid not in scope:
            continue
        _acc_crit(cin.setdefault(sid, {}), cmap, sid, name, bid, st, n)
    sc = {}   # sid -> {run, never, tests, clean, sub: {(sub): (rank, rows)}}
    for sid, st, n, sub, facet, asrc in db.execute(
            "SELECT scenario_id, status, COUNT(*), subsystem, facet, attr_src FROM results "
            "WHERE scenario_id IS NOT NULL AND " + KEEP + " GROUP BY scenario_id, status, subsystem, facet, attr_src"):
        if scope is not None and sid not in scope:
            continue
        g = sc.setdefault(sid, {"tests": set(), "clean": False, "sub": {}})
        if st in ("SUCCESS", "FAILURE"):
            r = g["sub"].get(sub)
            rank = _facet_rank(asrc, facet)
            g["sub"][sub] = (min(rank, r[0]) if r else rank, (r[1] if r else 0) + n)
    for sid, name, ok, att in db.execute(
            "SELECT scenario_id, test_name, SUM(status='SUCCESS'), SUM(status IN ('SUCCESS','FAILURE')) FROM results "
            "WHERE scenario_id IS NOT NULL AND " + KEEP + " GROUP BY scenario_id, test_name"):
        if scope is not None and sid not in scope:
            continue
        if att:
            sc[sid]["tests"].add((name, bool(ok)))
        else:
            sc[sid].setdefault("skipped", set()).add(name)   # only ever IGNORED: never executed
    for sid, f, ok in db.execute(
            "SELECT scenario_id, SUM(status='FAILURE'), SUM(status='SUCCESS') FROM results "
            "WHERE scenario_id IS NOT NULL AND " + KEEP + " GROUP BY scenario_id, build_id"):
        if scope is not None and sid not in scope:
            continue
        if not f and ok:
            sc[sid]["clean"] = True
        if f:
            sc[sid]["failed_build"] = True
    ran_all = {r[0] for r in db.execute("SELECT DISTINCT scenario_id FROM results WHERE scenario_id IS NOT NULL AND " + KEEP)}
    for sid in ran_all:
        if scope is None or sid in scope:
            sc.setdefault(sid, {"tests": set(), "clean": False, "sub": {}})
    rows = {}
    for sid, g in sc.items():
        sub = (min(g["sub"].items(), key=lambda kv: (kv[1][0], -kv[1][1]))[0] if g["sub"] else "(unclassified)")
        green = bool(g["tests"]) and all(ok for _, ok in g["tests"])
        strict = green and not g.get("skipped")     # also requires that no test was only ever skipped
        cf = _crit_flags(cin.get(sid, {}))
        rows.setdefault(str(sub), []).append((green, g["clean"], strict, g["clean"] and g.get("failed_build", False),
                                              cf, sid))

    def fmt(items):
        n, fg, cr = len(items), sum(1 for x in items if x[0]), sum(1 for x in items if x[1])
        fs = sum(1 for x in items if x[2])
        return {"run_scenarios": n, "fully_green": fg, "clean_run": cr,
                "fully_green_pct": round(100.0 * fg / n, 1) if n else None,
                "fully_green_strict": fs,
                "ever_passed_scenarios": cr, "never_passed_scenarios": n - cr,
                "flaky_scenarios": sum(1 for x in items if x[3]),
                "ever_passed_scenarios_pct": round(100.0 * cr / n, 1) if n else None,
                "never_passed_scenarios_pct": round(100.0 * (n - cr) / n, 1) if n else None,
                "flaky_scenarios_pct": round(100.0 * sum(1 for x in items if x[3]) / n, 1) if n else None,
                "fully_green_strict_pct": round(100.0 * fs / n, 1) if n else None,
                "clean_run_pct": round(100.0 * cr / n, 1) if n else None,
                "critical": _crit_fmt([x[4] for x in items], n,
                                     sum(1 for x in items if x[4][1] and not x[1])),
                "readiness": _readiness([x[4] for x in items], n)}
    allitems = [x for v in rows.values() for x in v]
    ov = fmt(allitems)
    ov["critical"]["flipped_scenarios"] = sorted((x[5] for x in allitems if x[4][1] and not x[1]),
                                                key=lambda v: (len(v), v))
    if authored is None:
        ov["authored_scenarios"], run_in, cov_ts = authored_in_pipeline()
    else:
        ov["authored_scenarios"], run_in, cov_ts = authored, None, None
    # run_scenarios (157) also holds scenarios outside the authored in-pipeline set (SaaS-only 6299, hardware
    # emulation), so the coverage % uses coverage.json's in-pipeline numerator, not run_scenarios.
    ov["run_in_pipeline"] = run_in
    ov["scope"] = "authored" if scope is not None else "all_run"
    ov["run_scenarios_all"] = len(ran_all)        # every scenario that ran, authored or not
    ov["excluded_not_authored"] = (sorted(ran_all - scope, key=lambda v: (len(v), v)) if scope is not None else [])
    ov["run_pct_of_authored"] = (round(100.0 * run_in / ov["authored_scenarios"], 1)
                                 if ov["authored_scenarios"] and run_in is not None else None)
    return {"note": ("Test-level (test_id = .feature file) over all rows in the store, SCOPED to the authored manifest when available (overall.scope == 'authored': "
                     "tests that ran but are not in the committed .feature files are dropped from every block here and listed in overall.excluded_not_authored; overall.run_tests_all = unscoped count). fully_green = no permanently-broken scenario "
                     "(every ATTEMPTED distinct scenario ever passed; same basis as never_passed) - fully_green_strict also demands that no scenario was only ever IGNORED/skipped; clean_run = at least one build with all of the test's "
                     "scenarios green together (IGNORED != FAILURE); ever_passed_tests == clean_run, never_passed = run - ever, "
                     "flaky = clean build AND a build with failures. authored_tests = scripted-flight authored "
                     "in-pipeline count from s4sysv-coverage.json (updated %s); run_pct_of_authored = its run_in_pipeline / authored. "
                     "Every block also carries a nested `critical` block (same keys, test-clean fields untouched): the CRITICAL-SCENARIOS-CLEAN "
                     "view where only critical + review scenarios count (scaffolding and excluded discounted, classes from "
                     "s4sysv-test-classes.json); a critical-scenarios-clean build has no critical/review failure (per build_id); "
                     " critical.flipped_never_passed = tests never test-clean but critical-scenarios-clean-capable. Blocks also carry `readiness`: mutually exclusive tiers verified_ready (feature-clean on >=1 build) / verified_failing (a critical/review scenario ran but never cleanly) / never_verified (no critical/review scenario ever ran), summing to run_tests." % cov_ts),
            "overall": ov,
            "by_speed": scenario_health_by_speed(db, cmap, scope),
            "by_source": scenario_health_by_source(db, cmap, scope),
            "by_subsystem": [dict(subsystem=k, **fmt(v)) for k, v in sorted(rows.items())]}


def _legacy_aliases(node):
    """LEGACY ALIAS (dual-write until the dashboard cuts over; delete this function + its call in pass 2):
    every `critical` block is also emitted under its old name `feature`."""
    if isinstance(node, dict):
        for v in list(node.values()):
            _legacy_aliases(v)
        if isinstance(node.get("critical"), dict):
            node["feature"] = node["critical"]
    elif isinstance(node, list):
        for v in node:
            _legacy_aliases(v)
    return node


def rollup(db=None, list_cap=5000, now=None, cmap=None, scope="auto"):
    """Two-level identity (pure recompute over the store):
    scenario level  = (scenario_id, test_name)             headline map + real cross-source overlap
    variant level   = (variant_key = lab|feature, test_name)  drill-down + speed slices (speed is a variant attr)
    A test is ever_passed if it passed in ANY source/lab/speed that shares the identity."""
    db = db or open_db()
    cmap = cmap if cmap is not None else CLS.compute_classes(db, CLS.load_config())["map"]
    scn, var = {}, {}
    for (sid, vkey, name, sub, facet, speed, multi, cands, asrc, src, st, n) in db.execute(
            "SELECT scenario_id, variant_key, test_name, subsystem, facet, speed, multi, candidates, attr_src, "
            "source, status, COUNT(*) FROM results WHERE status IN ('SUCCESS','FAILURE') AND " + KEEP + " "
            "GROUP BY scenario_id, variant_key, test_name, subsystem, facet, speed, multi, candidates, attr_src, "
            "source, status"):
        for tests, ident in ((scn, (sid if sid else vkey, name)), (var, (vkey, name))):
            rank = _facet_rank(asrc, facet)
            t = tests.get(ident)
            if t is None:
                t = tests[ident] = _new_test(sub, facet, speed, multi, cands, rank, n)
            elif (rank, -n) < t["rank"]:   # better-attributed (or bigger) group names the scenario test
                t.update(sub=sub, facet=facet, rank=(rank, -n))
            t["att"] += n
            t["pass" if st == "SUCCESS" else "fail"] += n
            c = t["src"].setdefault(src, [0, 0])
            c[0] += n
            c[1] += n if st == "SUCCESS" else 0
    scn_block, _, _ = _summarize(scn, list_cap)
    var_block, agg, nest = _summarize(var, list_cap)

    def sbucket(t):
        return speed_bucket(t["speed"], t["multi"], t["cands"])
    var_block["by_subsystem_speed"] = nest(lambda t: (t["sub"], sbucket(t)))
    var_block["by_speed"] = dict(sorted(agg(sbucket).items(), key=lambda kv: (
        kv[0] in ("N/A", "mixed (multi)"), int(kv[0][:-2]) if kv[0].endswith("kt") else 0)))
    auth = authored_manifest() if scope == "auto" else scope      # None = unscoped
    software = _software_slices(db, cmap, auth, now)
    software["by_release"] = by_release(db, cmap, scope=auth)
    tot = db.execute("SELECT COUNT(*), MIN(ts), MAX(ts) FROM results WHERE " + KEEP).fetchone()
    nb = db.execute("SELECT COUNT(*), SUM(ntests IS NULL) FROM builds WHERE " + KEEP_B).fetchone()
    return _legacy_aliases({
        "updated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "window_days": WINDOW_DAYS,
        "note": ("Spans all rows in the durable store (oldest..newest below), not just window_days. "
                 "test_level: scenario = (test_id, scenario_name), unions nightly+saas / labs / speeds; "
                 "variant_level: scenario = (variant_key=lab|feature basename, scenario_name), keeps speed + lab. "
                 "(A TEST is a .feature file; a SCENARIO is a Gherkin Scenario: block in it - TeamCity calls the scenarios 'tests'.) "
                 "attempts count SUCCESS/FAILURE rows (repeat runs each count); ever_passed = >=1 pass; "
                 "flaky = >=1 pass and >=1 fail; multi-feature builds are 'multi' variants (see header)."),
        "total_rows": tot[0], "oldest_ts": tot[1], "newest_ts": tot[2],
        "builds": nb[0], "builds_without_s4sysv_tests": nb[1] or 0,
        "last_night": last_night(db, now, cmap),
        "scenario_health": scenario_health(db, cmap=cmap, scope=auth),
        "build_health": build_health(db, now, cmap=cmap),
        "scenario_level": scn_block,
        "variant_level": var_block,
        **software,
    })


TESTS_OUT = TERMS.out_path("s4sysv-tests.json")
RUNTOTALS_OUT = TERMS.out_path("s4sysv-runtotals.json")


def scenario_subsystems(db):
    """{scenario_id: subsystem}: the scenario's best-attributed subsystem (same pick as scenario_health.by_subsystem)."""
    best = {}
    for sid, sub, facet, asrc, n in db.execute(
            "SELECT scenario_id, subsystem, facet, attr_src, COUNT(*) FROM results WHERE scenario_id IS NOT NULL "
            "AND status IN ('SUCCESS','FAILURE') AND " + KEEP + " GROUP BY scenario_id, subsystem, facet, attr_src"):
        rk = (_facet_rank(asrc, facet), -n)
        if sid not in best or rk < best[sid][0]:
            best[sid] = (rk, str(sub))
    return {k: v[1] for k, v in best.items()}


def tests_step(db=None, out_path=None):
    """Classify every test (s4sysv-test-classes.json), write webroot/s4sysv-tests.json and a persistent
    test_classes table in the store (for the Datasette explorer). Returns a summary incl. the never-passed ->
    critical-tests-clean flip count and the high-fail tests still in 'review'."""
    db = db or open_db()
    cfg = CLS.load_config()
    res = CLS.compute_classes(db, cfg)
    doc = CLS.emit_tests(db, cfg, res["map"], scenario_subsystems(db), out_path or TESTS_OUT)
    db.execute("CREATE TABLE IF NOT EXISTS test_classes (scenario_id TEXT, test_name TEXT, cls TEXT, "
               "PRIMARY KEY (scenario_id, test_name))")
    db.execute("DELETE FROM test_classes")
    db.executemany("INSERT INTO test_classes VALUES (?,?,?)", [(k[0], k[1], v) for k, v in res["map"].items()])
    db.commit()
    tot = {c: 0 for c in CLS.CLASSES}
    syst = set()
    flip = 0
    for s in doc["scenarios"].values():
        for t in s["tests"]:
            tot[t["cls"]] += 1
            if t["syst"]:
                syst.add(t["name"])
        flip += 1 if s["scenario_clean"] == 0 and s["critical_clean"] > 0 else 0
    return {"scenarios": len(doc["scenarios"]), "lifecycles": res["lifecycles"],
            "lifecycles_without_inject": res["no_inject"], "scenario_test_rows_by_class": tot,
            "systematic_tests": len(syst), "never_scenario_clean_but_critical_clean": flip,
            "review_high_fail": [dict(test=r[0], attempts=r[1], fails=r[2], scenarios=r[3], fail_pct=r[4])
                                 for r in CLS.review_triage(doc)]}


def runtotals(db=None, out_path=None, now=None):
    """Run totals per lab (builds in the last 30 days / all time, nightly vs SaaS split) -> s4sysv-runtotals.json.
    Schema is the supervisor prototype's; the 30-day cut is computed in UTC to match the store's UTC ts."""
    db = db or open_db()
    now = now or datetime.datetime.now(datetime.timezone.utc)
    cut = (now - datetime.timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    one = lambda q, a=(): db.execute(q, a).fetchone()[0]
    by = []
    for (lab,) in db.execute("SELECT DISTINCT lab FROM builds WHERE " + KEEP_B).fetchall():
        by.append({"lab": lab,
                   "runs_30d": one("SELECT COUNT(*) FROM builds WHERE lab=? AND ts>=? AND " + KEEP_B, (lab, cut)),
                   "runs_all": one("SELECT COUNT(*) FROM builds WHERE lab=? AND " + KEEP_B, (lab,)),
                   "nightly_30d": one("SELECT COUNT(*) FROM builds WHERE lab=? AND ts>=? AND source='nightly' AND " + KEEP_B, (lab, cut)),
                   "saas_30d": one("SELECT COUNT(*) FROM builds WHERE lab=? AND ts>=? AND source='saas' AND " + KEEP_B, (lab, cut))})
    out = {"generated": datetime.datetime.now().isoformat(timespec="seconds"),
           "span_from": one("SELECT MIN(ts) FROM builds WHERE " + KEEP_B), "window_days": 30, "by_lab": by,
           "total_30d": one("SELECT COUNT(*) FROM builds WHERE ts>=? AND " + KEEP_B, (cut,)),
           "total_all": one("SELECT COUNT(*) FROM builds WHERE " + KEEP_B)}
    write_json(out_path or RUNTOTALS_OUT, out)
    return out


def write_json(path, doc, flip=True):
    """Publish a JSON doc. The pipeline computes in pytest vocabulary (feature file = `scenario`, pytest test =
    `test`); flip=True renames the keys to the org's (feature file = TEST, Gherkin scenario = SCENARIO) - see s4sysv_terms."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(TERMS.flip(doc) if flip else doc, f, indent=1)
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", nargs="?", default="all",
                    choices=("all", "catalogue", "ingest", "enrich", "rollup", "reattribute", "tests", "runtotals"))
    ap.add_argument("--days", type=int, default=WINDOW_DAYS, help="ingest window (default %(default)s)")
    args = ap.parse_args()
    if args.cmd in ("tests", "runtotals", "rollup"):    # store-only steps: no TeamCity access, so they refresh even if it is down
        if args.cmd == "rollup":
            r = rollup()
            write_json(ROLLUP_OUT, r)
            r = {"rollup_scenario_totals": r["scenario_level"]["totals"],
                 "rollup_variant_totals": r["variant_level"]["totals"]}
        else:
            r = tests_step() if args.cmd == "tests" else runtotals()
        print(json.dumps(r, indent=1))
        return 0
    url, tok = load_env()
    if not (url and tok):
        print("teamcity.env missing TEAMCITY_URL/TEAMCITY_TOKEN", file=sys.stderr)
        return 1
    get = make_get(url, tok)
    art = lambda bid, path: get_artifact_text(url, tok, bid, path)
    out = {}
    counts, new_tokens, scenarios, variants, nightly = build(get)
    doc = {"updated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
           "note": NOTE, "counts": counts, "new_tokens": new_tokens,
           "variants": dict(sorted(variants.items())),
           "scenarios": dict(sorted(scenarios.items(), key=lambda kv: kv[0]))}
    if args.cmd in ("all", "catalogue"):
        write_json(OUT, doc)
        out["catalogue"] = counts
        out["new_tokens"] = new_tokens
    att = Attributor(variants, scenarios)
    if args.cmd in ("all", "ingest"):
        out["ingest"] = ingest(get, att, nightly, args.days, art=art)
        out["enrich"] = enrich(get, art)   # picks up any pre-enrichment builds; no-op once done
    if args.cmd == "enrich":
        out["enrich"] = enrich(get, art)
    if args.cmd == "reattribute":
        out["reattributed_rows"] = reattribute(att)
    if args.cmd in ("all", "rollup", "reattribute", "enrich"):
        r = rollup()
        write_json(ROLLUP_OUT, r)
        out["rollup_scenario_totals"] = r["scenario_level"]["totals"]
        out["rollup_variant_totals"] = r["variant_level"]["totals"]
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

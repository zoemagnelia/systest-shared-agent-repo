#!/usr/bin/env python3
"""Build nightly-report.json — two-mode model (Rashad-approved, 2026-09-22).

Old behavior: a blind rolling-12h sweep bucketed only by lab_of(buildTypeId).
Problems: (a) mixed developer CI runs into "the nightly", (b) a fixed lookback
could clip the nightly's actual start, (c) couldn't show when the scheduled
nightly simply never ran (exactly what happened to scitl2's S4SYSV suite on
2026-09-21/22 while developer SimulatorAsAService CI kept the agent busy).

New model — classify every build by CONFIG FAMILY (buildTypeId), not by a
rolling window:
  - SCHEDULED NIGHTLY: the fixed overnight suite — S4SYSV fault-injection
    configs (buildTypeId contains "IntegrationLabsNightlyTests") + the FSCI
    nightly leaf build (buildTypeId contains "FsciNightly").
  - CONTINUOUS AUTOMATION: SimulatorAsAService developer-CI + anything else
    on the agent that doesn't match a nightly family.

WINDOW (Rashad, 2026-09-22, changed 2026-09-29 to an 8am->8am cycle (was 9am)): both
sections now share ONE window -- the last COMPLETED 8am PT -> 8am PT cycle,
not a rolling lookback and not a per-lab scheduled-start time. cycle_end =
the most recent 8:00 AM PT at or before "now"; cycle_start = cycle_end - 24h.
Run this ~08:00 and it's yesterday-8am -> today-8am (the cycle that JUST
closed); run it later the same day and it's still that same completed
cycle (does not slide forward); run it before 8am and it's the PRIOR day's
cycle. This replaced two earlier, less clean ideas: (1) a per-lab
NIGHTLY_START with a 30 min buffer before each lab's own scheduled start
time, and (2) a rolling 24h CONTINUOUS_LOOKBACK_H anchored to "now" for the
continuous section (which itself replaced an even earlier version that read
the previous report file's own "generated" timestamp and could
self-referentially collapse to near-zero on a manual re-run -- Buffon
caught that one). A single shared cycle boundary is simpler than all of
those and matches how Rashad actually wants to read the card: "yesterday's
runs," a fixed and repeatable question, not "whatever's rolled by since I
last looked."

Verified (read-only spike, 2026-09-22) before writing this: triggered.type
for the S4SYSV family is "user" (a human/API-token attribution), the SAME
type as developer-triggered SimulatorAsAService runs -- so trigger type
alone cannot separate the two modes. FSCI nightly's true root IS
schedule-triggered, several snapshotDependency hops up
(...Composite_GrafanaUpload -> Launch all FSCI Nightly jobs -> FSCI_BDD).
Config-family (buildTypeId) is therefore the primary signal; trigger type is
recorded per-build for transparency but is NOT used as a classification gate.

Hook for nx4t Phase 3 (Ronaldinho's FM catalogue): the two modes run the same
underlying tests (measured: 79/79 of a dev-CI build's tests also appear in
the S4SYSV nightly's run_001/002/003 battery), so a failure can eventually be
tied across modes by base test name (strip the "sim-automation.run_NNN: "
prefix). base_test_name() below is that hook -- not wired into any output yet.
"""
import json, os, re, datetime, urllib.request
from zoneinfo import ZoneInfo

URL = os.environ["TEAMCITY_URL"].rstrip("/"); TOK = os.environ["TEAMCITY_TOKEN"]
OUT = os.path.expanduser("~/lab-team/webroot/nightly-report.json")
_PT = ZoneInfo("America/Los_Angeles")
CYCLE_BOUNDARY_HOUR = 8   # 8:00 AM PT -- see module docstring (changed 2026-09-29 from 9)

def api(path):
    r = urllib.request.Request(URL + path, headers={"Authorization": f"Bearer {TOK}", "Accept": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=30))

# --- Per-build feature-health lens (Rashad, 2026-10-20) ------------------------
# Rashad wants the per-build LIST enriched with the critical-vs-noise lens rather
# than replaced by prose: each build carries disp (clean/failing/inconclusive) +
# crit_fails/review_fails/noise_fails so the dashboard renders a real-disposition
# badge instead of raw "N failed" (which is dominated by systematic harness noise
# + setup-aborts). Classes come from s4sysv-tests.json (per-test cls); a failing
# testOccurrence is matched by its base name (prefix "sim-automation.run_NNN: "
# stripped), first on the full parametrised name, then the bracket-stripped base.
_TESTS = os.path.expanduser("~/lab-team/webroot/s4sysv-tests.json")
_ROLLUP = os.path.expanduser("~/lab-team/webroot/s4sysv-rollup.json")
# Priority when one base name spans >1 class (only ~5/6451 do): critical wins,
# then review, then scaffolding, then excluded -- i.e. never under-count a real test.
_CLS_PRI = {"critical": 0, "review": 1, "scaffolding": 2, "excluded": 3}
# Known systematic harness / setup families that fail ~everywhere -> always noise,
# used as a fallback when a name isn't in the class map (new/unseen parametrisation).
_EXCLUDED_RE = re.compile(r"(test_verify_cbit_failed_to_the_mission_display_computers"
                          r"|test_check_health_statuses__verify_ism_output"
                          r"|test_check_ism_health_statuses_"
                          r"|^lab_configuration)")
_PASS_RE = re.compile(r"passed:\s*(\d+)")
_FAIL_RE = re.compile(r"failed:\s*(\d+)")

def _strip_prefix(name):
    return re.sub(r"^\S+\.run_\d+:\s*", "", name or "")

def _base_name(name):
    return re.sub(r"\[.*$", "", name or "")

def load_class_map():
    """base/full test name -> cls, from s4sysv-tests.json. Keyed by both the full
    parametrised name and the bracket-stripped base; collisions resolved by
    _CLS_PRI so a name that is ever 'critical' stays 'critical'."""
    m = {}
    try:
        td = json.load(open(_TESTS))
    except Exception as e:
        print("WARNING: could not load class map:", e)
        return m
    def put(k, cls):
        if not k or cls is None: return
        if k not in m or _CLS_PRI.get(cls, 9) < _CLS_PRI.get(m[k], 9):
            m[k] = cls
    # lab-team#3cvw: TEST = feature file, SCENARIO = Gherkin scenario. New schema: tests{} -> scenarios[]; old: scenarios{} -> tests[]
    # (dual-read so this works on either side of the cutover)
    for s in (td.get("tests") or td.get("scenarios") or {}).values():
        for t in (s.get("scenarios") or s.get("tests") or []):
            nm, cls = t.get("name"), t.get("cls")
            put(nm, cls)
            put(_base_name(nm), cls)
    return m

CLASS_MAP = load_class_map()

def classify_name(raw_name):
    """critical | review | scaffolding | excluded for one failing testOccurrence."""
    nm = _strip_prefix(raw_name)
    cls = CLASS_MAP.get(nm) or CLASS_MAP.get(_base_name(nm))
    if cls:
        return cls
    if _EXCLUDED_RE.search(nm):
        return "excluded"
    return "review"   # unknown -> conservative (counts like a real test)

def fail_breakdown(build_id):
    """(crit, review, noise) counts of FAILURE testOccurrences for a build.
    noise = scaffolding + excluded. Read-only. Never raises."""
    crit = review = noise = 0
    try:
        d = api(f"/app/rest/testOccurrences?locator=build:(id:{build_id}),status:FAILURE,count:200"
                f"&fields=testOccurrence(name)")
        for t in d.get("testOccurrence", []):
            c = classify_name(t.get("name"))
            if c == "critical": crit += 1
            elif c == "review": review += 1
            else: noise += 1
    except Exception as e:
        print(f"  WARNING: fail_breakdown build {build_id}: {e}")
        return None   # signal "unknown" -> entry leaves counts null, statusText fallback renders
    return (crit, review, noise)

def build_disp(status, statustext, build_id):
    """Per-build disposition + class-split fail counts.
      clean        = critical/review tests ran+passed, no critical/review failure
      failing      = a critical or review test failed
      inconclusive = setup-abort / step crash / passed:0 -> no real feature verdict
    Returns (disp, crit, review, noise) ; counts None if unknown (fetch failed)."""
    st = statustext or ""
    pm = _PASS_RE.search(st); fm = _FAIL_RE.search(st)
    passed = int(pm.group(1)) if pm else 0
    failed = int(fm.group(1)) if fm else 0
    if status == "SUCCESS":
        return ("clean" if passed > 0 else "inconclusive", 0, 0, 0)
    bd = fail_breakdown(build_id)
    if bd is None:
        # Couldn't fetch -> don't fabricate; disp from shape only, counts null.
        if ("Exit code" in st and passed == 0) or (passed == 0 and failed <= 1):
            return ("inconclusive", None, None, None)
        return ("failing", None, None, None)
    crit, review, noise = bd
    if "Exit code" in st and passed == 0:
        disp = "inconclusive"          # flight-script / injection step crashed before tests
    elif crit > 0 or review > 0:
        disp = "failing"               # a real critical/review test broke
    elif passed > 0:
        disp = "clean"                 # only noise failed; real tests ran + passed
    else:
        disp = "inconclusive"          # passed:0, nothing real ran -> setup-abort
    return (disp, crit, review, noise)

def lab_of(bid):
    u = bid.upper()
    if "SCITL2" in u: return "scitl2"
    if "SCITL1" in u: return "scitl1"
    if "CRITL"  in u: return "critl"
    if re.search(r"(?<!S)ITL1", u): return "itl1"
    if "MCL" in u: return "mcl"
    return None

def family_of(bid):
    """Primary classifier: config family from buildTypeId. NOT trigger type --
    verified 2026-09-22 that S4SYSV nightly builds show triggered.type "user"
    (API-token attribution), same as developer dev-CI, so trigger type can't
    separate the two modes."""
    if "SimulatorAsAService" in bid: return "continuous"
    if "FsciNightly" in bid: return "nightly"
    if "IntegrationLabsNightlyTests" in bid: return "nightly"
    return "continuous"   # unmatched buildTypeId -- safe default, logged below

def nightly_subfamily(bid):
    if "FsciNightly" in bid: return "fsci"
    if "IntegrationLabsNightlyTests" in bid: return "s4sysv"
    return "other"

def base_test_name(name):
    """Hook for nx4t Phase 3 -- strip the 'sim-automation.run_NNN: ' prefix so
    a failure mode can be matched across the nightly (run_001/002/003) and a
    dev-CI build (single run). Not called anywhere yet."""
    return re.sub(r"^\S+\.run_\d+:\s*", "", name or "")

def t(x):
    if not x: return "-"
    try:
        return datetime.datetime.strptime(x, "%Y%m%dT%H%M%S%z").astimezone(_PT).strftime("%H:%M")
    except Exception:
        return datetime.datetime.strptime(x[:15], "%Y%m%dT%H%M%S").strftime("%H:%M")

def d(x):
    """Same raw TeamCity timestamp as t(), but the PT calendar date (MM/DD) --
    for a tooltip on the HH:MM time, since the overnight window straddles
    midnight and a given HH:MM could be either side of it (Rashad, 2026-09-22)."""
    if not x: return "-"
    try:
        return datetime.datetime.strptime(x, "%Y%m%dT%H%M%S%z").astimezone(_PT).strftime("%m/%d")
    except Exception:
        return datetime.datetime.strptime(x[:15], "%Y%m%dT%H%M%S").strftime("%m/%d")

def tc_since(dt_pt):
    """A PT-aware datetime -> TeamCity's sinceDate format."""
    return dt_pt.astimezone(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S") + "-0000"

now_pt = datetime.datetime.now(_PT)

# The last COMPLETED 8am->8am PT cycle -- see module docstring. Both the
# nightly and continuous sections share this ONE window now.
cycle_end = datetime.datetime.combine(now_pt.date(), datetime.time(CYCLE_BOUNDARY_HOUR, 0), _PT)
if cycle_end > now_pt:
    cycle_end -= datetime.timedelta(days=1)
cycle_start = cycle_end - datetime.timedelta(hours=24)

# Which labs have a scheduled nightly section AT ALL (itl1/mcl don't) --
# purely a "does this lab have that section" question now, decoupled from
# any per-lab timing (there's no per-lab timing left; see cycle_start above).
NIGHTLY_APPLIES = {"scitl1": True, "scitl2": True, "critl": True, "itl1": False, "mcl": False}

# QUEUE-DRIVEN mode signal (Rashad, 2026-09-22, replaces a static
# CONTINUOUS_LABS set): "the queue determines the status -- if nothing
# [S4SYSV] is queued then it is doing SaaS; an agent can be queued with SaaS
# or S4SYSV or both." So instead of hand-maintaining which labs are
# "deliberately continuous," check the LIVE buildQueue each cycle for
# whether that lab has any S4SYSV build queued right now. A lab flips modes
# on its own based on what's actually queued -- no editing this file when
# scitl2/critl/etc. switch between SaaS-only and S4SYSV-expected.
queue_items = api("/app/rest/buildQueue?locator=count:1000&fields=build(buildTypeId)").get("build", [])
s4sysv_queued_by_lab = set()
for q in queue_items:
    qbid = q.get("buildTypeId", "")
    qlab = lab_of(qbid)
    if qlab and nightly_subfamily(qbid) == "s4sysv":
        s4sysv_queued_by_lab.add(qlab)

# NOTE: an earlier version also emitted a derived "continuous_mode" (= not
# s4sysv_queued) as a convenience alias. Dropped it -- Xavi's render caught
# that it was actually wrong: scitl1 has FSCI queued and NO S4SYSV queued
# (same as scitl2/critl), so continuous_mode called it "continuous" even
# though scitl1's real state is STRANDED (lab-team#5r2c), not deliberately
# SaaS-only. "Not S4SYSV-queued" and "deliberately running SaaS instead" are
# NOT the same fact, and collapsing them into one derived field hid that.
# s4sysv_queued is the one real signal; the render combines it with
# nightly.ran itself rather than trusting a pre-collapsed alias from here.

SIM_AGENTS = {"scitl2": "itl-sim03", "scitl1": "itl-sim05", "critl": "critl-sim01"}
BUILD_FIELDS = "id,status,statusText,startDate,finishDate,buildTypeId,buildType(name),triggered(type,user(username))"

labs = {l: {
    "nightly": None if not NIGHTLY_APPLIES[l] else {"ran": False, "builds": [], "passed": 0, "failed": 0, "total": 0,
                                                      "s4sysv_queued": l in s4sysv_queued_by_lab,
                                                      "families": {"s4sysv": {"ran": False, "count": 0}, "fsci": {"ran": False, "count": 0}}},
    "continuous": {"builds": [], "passed": 0, "failed": 0, "total": 0},
} for l in ["scitl1", "scitl2", "critl", "itl1", "mcl"]}
unclassified = set()

def make_entry(b):
    bid = b.get("buildTypeId", "")
    trg = b.get("triggered") or {}
    trg_user = (trg.get("user") or {}).get("username")
    disp, crit, review, noise = build_disp(b.get("status"), b.get("statusText", ""), b.get("id"))
    return {
        "name": (b.get("buildType") or {}).get("name") or bid,
        "buildTypeId": bid,
        "id": b.get("id"),
        "status": b.get("status"),
        "statusText": b.get("statusText", ""),
        # per-build feature-health lens (dashboard renders a disp badge + class-split
        # fail counts; status/statusText stay as fallback). See build_disp() above.
        "disp": disp,
        "crit_fails": crit, "review_fails": review, "noise_fails": noise,
        "start": t(b.get("startDate")), "finish": t(b.get("finishDate")),
        "date": d(b.get("startDate")), "finish_date": d(b.get("finishDate")),
        "_ts": b.get("startDate") or "",
        "link": f"{URL}/viewLog.html?buildId={b.get('id')}",
        "triggerType": trg.get("type"), "triggerUser": trg_user,
    }

def route(lab, b):
    bid = b.get("buildTypeId", "")
    fam = family_of(bid)
    if fam == "continuous" and "SimulatorAsAService" not in bid and "FsciNightly" not in bid and "IntegrationLabsNightlyTests" not in bid:
        unclassified.add(bid)
    entry = make_entry(b)
    # Window gating (has this build's start already passed the relevant
    # window's "since" cutoff?) is done by the caller before route() is
    # invoked; this function only does the family->bucket routing.
    bucket_key = "nightly" if (fam == "nightly" and labs[lab]["nightly"] is not None) else "continuous"
    bucket = labs[lab][bucket_key]
    bucket["builds"].append(entry)
    if entry["status"] == "SUCCESS": bucket["passed"] += 1
    else: bucket["failed"] += 1
    if bucket_key == "nightly":
        bucket["ran"] = True
        sub = nightly_subfamily(bid)
        if sub in bucket["families"]:
            bucket["families"][sub]["ran"] = True
            bucket["families"][sub]["count"] += 1

def in_cycle(start_pt):
    """Both sections share the one cycle_start/cycle_end window now -- no
    more per-lab or per-section variation."""
    if start_pt is None:
        return True   # unparseable timestamp -- don't silently drop the build, let it through
    return cycle_start <= start_pt < cycle_end

# --- Sim-agent labs: query each lab's own agent directly for the one shared
# cycle window, then route() splits by family. ---
for lab, agent in SIM_AGENTS.items():
    per_agent = api(f"/app/rest/builds?locator=agent:(name:{agent}),state:finished,"
                     f"sinceDate:{tc_since(cycle_start)},count:500&fields=build({BUILD_FIELDS})").get("build", [])
    for b in per_agent:
        start_pt = None
        try:
            start_pt = datetime.datetime.strptime(b.get("startDate"), "%Y%m%dT%H%M%S%z").astimezone(_PT)
        except Exception:
            pass
        if not in_cycle(start_pt):
            continue   # sinceDate already excludes earlier builds; this also excludes anything past cycle_end (mid-day re-runs)
        route(lab, b)

# --- itl1/mcl: no sim agent -- keep the existing buildTypeId-token
# global-list method for whatever continuous activity they have (they have
# no scheduled nightly, NIGHTLY_APPLIES is False, so route() always buckets
# them into continuous regardless of family). Skip anything whose agent is
# actually one of the three sim agents (a mislabeled buildTypeId token;
# already counted above). ---
SIM_AGENT_NAMES = set(SIM_AGENTS.values())
fin = api("/app/rest/builds?locator=state:finished,sinceDate:" + tc_since(cycle_start) +
          f",count:800&fields=build({BUILD_FIELDS},agent(name))").get("build", [])
for b in fin:
    bid = b.get("buildTypeId", ""); lab = lab_of(bid)
    if lab not in ("itl1", "mcl"): continue
    if (b.get("agent") or {}).get("name") in SIM_AGENT_NAMES: continue
    start_pt = None
    try:
        start_pt = datetime.datetime.strptime(b.get("startDate"), "%Y%m%dT%H%M%S%z").astimezone(_PT)
    except Exception:
        pass
    if not in_cycle(start_pt):
        continue
    route(lab, b)

for l in labs:
    for section in ("nightly", "continuous"):
        d = labs[l][section]
        if d is None: continue
        d["builds"].sort(key=lambda x: x.get("_ts", ""))
        d["total"] = len(d["builds"])
        for b in d["builds"]:
            b.pop("_ts", None)

def build_summary():
    """SHORT (1-3 line) always-visible fleet headline for the dashboard, above the
    build list (Rashad, 2026-10-20). Sourced from s4sysv-rollup.json last_night --
    the authoritative test-readiness aggregate for the same 8am->8am cycle this
    report covers. Labels: critical-scenarios-clean / Ready / Failing / Never ran."""
    try:
        ln = json.load(open(_ROLLUP))["last_night"]
        tot = ln["totals"]
        win = ln.get("window", {})
    except Exception as e:
        print("WARNING: no summary (rollup last_night):", e)
        return None
    crit = tot.get("critical") or tot.get("feature") or {}
    ready = crit.get("clean_tests", crit.get("clean_scenarios", 0))     # new key | pre-3cvw key
    failing = crit.get("failed_tests", crit.get("failed_scenarios", 0))
    pct = crit.get("clean_pct", 0.0)
    run_sc = tot.get("run_tests", tot.get("run_scenarios", ready + failing))
    never = max(0, run_sc - ready - failing)
    fails = tot.get("fails", 0); builds = tot.get("builds", 0)
    # coverage: which of the 3 nightly labs produced coverage vs dark
    ran_labs = sorted({(r.get("lab") or "").lower() for r in ln.get("by_lab", []) if r.get("lab")})
    nightly_labs = ["scitl1", "scitl2", "critl"]
    dark = [l for l in nightly_labs if l not in ran_labs] + ["itl1", "mcl"]
    wlabel = ""
    if win.get("start") and win.get("end"):
        wlabel = f" ({win['start'][5:10]}→{win['end'][5:10]})"
    ran_str = ", ".join(l.upper() for l in ran_labs) or "none"
    dark_str = ", ".join(l.upper() for l in dark) or "none"
    return (
        f"**Fleet last night{wlabel}: {ready} of {run_sc} tests critical-scenarios-clean "
        f"({pct:.0f}%) — {ready} Ready / {failing} Failing / {never} Never ran.**\n\n"
        f"Most of the red is noise: {fails:,} raw scenario-fails across {builds} builds, but only "
        f"{failing} of {run_sc} tests have a real critical/review break — systematic harness families "
        f"+ setup-aborts inflate the raw count, so read each build's **CRIT-CLEAN / FAILING / "
        f"INCONCLUSIVE** badge, not “N failed.”\n\n"
        f"Coverage: {ran_str} ran · {dark_str} dark."
    )

_NOVERIF_BASELINE = os.path.expanduser("~/lab-team/state/noverif-baseline.json")

def _noverif_class(feature):
    """scripted_flight (the data-quality concern) vs hardware_emulation (expected).
    HW-emul feature files carry a hardware-component prefix before the s4sysv id
    (vnc_/vsc_, i.e. flight_script LIKE bdd_hardware_emulation/%); scripted-flight
    feature files begin directly with s4sysv_ (Rashad/Supervisor, 2026-10-20)."""
    f = (feature or "").lower()
    if f.startswith("vnc_") or f.startswith("vsc_") or "hardware_emulation" in f:
        return "hardware_emulation"
    if f.startswith("s4sysv_") or f.startswith("s4sysv-"):
        return "scripted_flight"
    return "unknown"

def no_verification_watch():
    """Standing DATA-QUALITY watch (Rashad via Supervisor, 2026-10-20): S4SYSV
    feature-file TESTS with zero critical AND zero review SCENARIOS have nothing to
    verify, so they can never be Ready and are excluded from the readiness
    denominator. Hardware-emulation ones are EXPECTED; scripted-flight ones (esp.
    fault-injection) are probably mis-classified/unfinished -> Ronaldinho/Adrian
    triage. We track the set, split it by kind, and flag CHANGES vs a persisted
    baseline (new appearances, or ones that gained a verify / dropped off). NO
    per-test Kata (standing no-ticket-for-test-issues rule) -- visibility only."""
    try:
        td = json.load(open(_TESTS))
    except Exception as e:
        print("WARNING: no no_verification_watch (tests json):", e)
        return None
    groups = td.get("tests") or td.get("scenarios") or {}
    total = len(groups)
    cur = {}   # sid -> {sid, feature, builds, class}
    for sid, t in groups.items():
        if t.get("n_critical", 0) == 0 and t.get("n_review", 0) == 0:
            feat = t.get("feature", "")
            cur[str(sid)] = {"sid": str(sid), "feature": feat,
                             "builds": t.get("builds", 0), "class": _noverif_class(feat)}
    # change detection vs baseline
    base = {}
    try:
        base = {str(k): v for k, v in json.load(open(_NOVERIF_BASELINE)).get("ids", {}).items()}
    except Exception:
        base = None   # first run -> no baseline yet
    new_ids, resolved = [], []
    if base is not None:
        cur_set, base_set = set(cur), set(base)
        new_ids = sorted(cur_set - base_set, key=lambda x: int(x) if x.isdigit() else 0)
        for sid in sorted(base_set - cur_set, key=lambda x: int(x) if x.isdigit() else 0):
            still = str(sid) in groups
            resolved.append({"sid": sid, "feature": base[sid].get("feature", ""),
                             "class": base[sid].get("class", "unknown"),
                             "how": "gained_verify" if still else "dropped_off"})
    # persist new baseline
    try:
        os.makedirs(os.path.dirname(_NOVERIF_BASELINE), exist_ok=True)
        json.dump({"updated": now_pt.strftime("%Y-%m-%d %H:%M %Z"), "ids": cur},
                  open(_NOVERIF_BASELINE, "w"), indent=2)
    except Exception as e:
        print("WARNING: could not persist noverif baseline:", e)
    def _sortk(x): return int(x["sid"]) if x["sid"].isdigit() else 0
    sf = sorted([v for v in cur.values() if v["class"] == "scripted_flight"], key=_sortk)
    hw = sorted([v for v in cur.values() if v["class"] == "hardware_emulation"], key=_sortk)
    unk = sorted([v for v in cur.values() if v["class"] == "unknown"], key=_sortk)
    return {
        "generated": now_pt.strftime("%Y-%m-%d %H:%M %Z"),
        "total_tests": total,
        "no_verification_count": len(cur),
        "readiness_denominator": total - len(cur),
        "scripted_flight": sf,       # the concern -> surface prominently
        "hardware_emulation": hw,    # expected -> mention separately / lightly
        "unknown": unk,              # needs classification if ever nonempty
        "changes": {"baseline_established": base is None, "new": new_ids, "resolved": resolved},
    }

# Preserve the existing human narrative on an on-demand regen -- the normal cron
# flow refreshes it afterward via Maldini's dispatch (run-nightly-report.sh), so
# preserving-then-overwriting is harmless there, but a standalone re-run of this
# script must NOT clobber the published write-up.
prev_narrative = None
try:
    prev_narrative = json.load(open(OUT)).get("narrative")
except Exception:
    pass

out = {
    "generated": now_pt.strftime("%Y-%m-%d %H:%M %Z"),
    "window": f"yesterday's runs: {cycle_start.strftime('%m/%d %H:%M')} -> {cycle_end.strftime('%m/%d %H:%M')} PT (last completed 8am->8am cycle)",
    "cycle_start": cycle_start.strftime("%Y-%m-%d %H:%M %Z"),
    "cycle_end": cycle_end.strftime("%Y-%m-%d %H:%M %Z"),
    "teamcity_url": URL,
    "summary": build_summary(),   # short always-visible headline (above the build list)
    "data_quality": {"no_verification": no_verification_watch()},  # standing watch (2026-10-20)
    "labs": labs,
    "narrative": prev_narrative,  # preserved here; refreshed by Maldini's dispatch each cron cycle
}
json.dump(out, open(OUT, "w"), indent=2)
print("wrote", OUT)
if unclassified:
    print("WARNING: unclassified buildTypeId families routed to continuous:", sorted(unclassified))
for l in ["scitl1", "scitl2", "critl", "itl1", "mcl"]:
    n = labs[l]["nightly"]; c = labs[l]["continuous"]
    if n is None:
        print(f"  {l:8} no scheduled nightly · continuous: {c['total']} builds · {c['passed']} passed · {c['failed']} failed")
    else:
        mode = " [s4sysv-queued]" if n["s4sysv_queued"] else " [no-s4sysv-queued]"
        print(f"  {l:8} nightly ran={n['ran']}{mode} ({n['total']} builds, s4sysv={n['families']['s4sysv']['count']}, fsci={n['families']['fsci']['count']}) "
              f"· continuous: {c['total']} builds · {c['passed']} passed · {c['failed']} failed")

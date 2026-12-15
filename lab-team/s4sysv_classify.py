"""s4sysv_classify.py - config-driven test classification for the S4SYSV pipeline.

Every S4SYSV scenario is ONE fault-injection lifecycle, in execution order (results.rowid within a build+iteration):
  P1 setup + get airborne            -> scaffolding
  P2 INJECT the fault (trigger)      -> scaffolding (nothing to verify in the step itself)
  P3 verify after inject             -> critical
  P4 handling re-setup + verify      -> setup steps scaffolding, verify_handling_limits critical
  P5 clear fault + verify recovery   -> critical
Classes: critical / scaffolding / review (unmatched, still counts as a failure) / excluded (systematic harness checks,
ignored everywhere). All rules live in ~/lab-team/s4sysv-test-classes.json; this module holds no patterns of its own
apart from the DEFAULT_CONFIG used to (re)seed that file. Edit the JSON and re-run the pipeline - no code change.

Order of precedence for one test row:  excluded  >  scaffold_always  >  position (before/after inject)  >  fallback rules.
Position rule applies only to a lifecycle where an inject step is found; a lifecycle with none (wind/handling-only
scenarios) is classified by `rules` (first regex match wins, unmatched -> review).
"""
import collections
import datetime
import json
import os
import re

import s4sysv_terms as TERMS
import s4sysv_scope as SCOPE

KEEP = SCOPE.keep_builds()      # software scope: excluded builds never reach the classification

HOME = os.path.expanduser("~")
CONFIG_PATH = os.path.join(HOME, "lab-team", "s4sysv-test-classes.json")
CLASSES = ("critical", "scaffolding", "review", "excluded")
CRITICAL_CLASSES = ("critical", "review")        # a failure in these counts against critical-tests-clean (the review class is unknown, so it counts)
REQUIRE_CRITICAL_PASS = True    # set by load_config from cfg["critical_clean"]["require_critical_pass"]
_PRIORITY = {"critical": 0, "review": 1, "scaffolding": 2, "excluded": 3}   # tie-break: most conservative first

DEFAULT_CONFIG = {
    "note": ("Test classification, edited by hand and re-read on every pipeline run. Regexes are matched "
             "case-insensitively with re.search on the test name. 'excluded' overrides everything; "
             "'scaffold_always' is position-independent; 'inject' marks the fault-injection step of a lifecycle "
             "(minus 'inject_not'); before it everything is scaffolding; after it a row is critical when it matches "
             "'verify' or 'critical_setup' and scaffolding when it is another test_setup step, else review. "
             "'rules' = ordered fallback for lifecycles with no inject step (first match wins, unmatched -> review)."),
    "phase0": ["^lab_configuration"],   # pre-flight gate: forced to ord 0 in tests.json (only seen in setup-abort builds)
    "excluded": [
        "lab_configuration",
        "^test_check_health_statuses__verify_ism_output",
        "^test_check_ism_health_statuses_",
        "^test_check_health_statuses__fault_removed",
        "^test_verify_cbit_failed_to_the_mission_display_computer",
    ],
    "systematic": {"min_attempts": 20, "min_failrate": 0.99},
    "critical_clean": {"require_critical_pass": True},  # True (wanted): CONCLUSIVE rule - critical-tests-clean needs no critical/review
    #   FAILURE AND >=1 critical/review SUCCESS; False = loose rule (setup-aborted builds count vacuously, inflates)
    "scaffold_always": [
        "^test_setup$", "^test_setup_trc_flight_mode", "bring_airplane_to", "set_and_verify_airspeed", "take_off",
        "takeoff", "check_initial_", "inject_wind", "^test_setup__stabilize", "^test_setup__input_commands",
        "^test_setup__start_recording", "^test_setup__getting_aircraft",
        # pre-fault BASELINE checks: scaffolding wherever they fall (multi-inject sweeps repeat them after the first inject)
        "verify_initial", "initial_power_status", "initial_.*status", "_before_fault",
    ],
    "inject": [
        "^test_setup__(inject|injecting|insert|inserting|fail_|jam_|invalidate|provide_erroneous|disconnect|"
        "disturbance_generator_for)",
        "^test_setup__start_recording_.*(inject|insert)",
        "^test_(inject|insert)_",
    ],
    "inject_check": ["_and_(check|verify)"],
    "inject_not": ["wind", "tuning", "stabiliz"],
    # the TRIGGER = the inject step (same patterns as 'inject' minus 'inject_not'); a FAILED trigger means the fault was never
    # injected, so that build is INCONCLUSIVE for the critical-tests view. 'trigger_not' = inject-matching names to exempt.
    "trigger_not": [],
    "verify": [
        "^test_verify", "^test_check_", "^test_record_data_to_verify", "after_", "cas_message", "handling_limits",
        "fault_removed", "cleared", "clearance",
    ],
    "critical_setup": [
        "^test_setup__(clear|remov|reinstat|resum|revert|clean_|restor)",
        "^test_setup__reset_(fault|drift|bias|noise|frozen|signal|erroneous|epu|rhi)",
        "^test_setup__(check|verify)_",     # setup-prefixed steps that are really verifications (e.g. CAS active in 25 min)
    ],
    "rules": [
        ["^test_setup", "scaffolding"], ["bring_airplane_to", "scaffolding"],
        ["set_and_verify_airspeed", "scaffolding"], ["take_off", "scaffolding"], ["check_initial_", "scaffolding"],
        ["inject_wind", "scaffolding"], ["after_fault", "critical"], ["fault_inject", "critical"],
        ["faults_were_reverted|faults_were_reset|faults_were_properly_reset|were_properly_reset", "critical"],
        ["signals_lose_communication", "critical"], ["selected_signal", "critical"], ["vnc_output", "critical"],
        ["not_affected_by_the_fault", "critical"], ["cas_message", "critical"], ["aircraft_state_after", "critical"],
        ["handling_limits", "critical"], ["transient_limits", "critical"],
    ],
}
_LISTS = ("phase0", "excluded", "scaffold_always", "inject", "inject_not", "inject_check", "verify", "critical_setup",
          "trigger_not")


def load_config(path=None):
    """Read the editable config, filling any missing key from DEFAULT_CONFIG; compile every regex. Fails loud on a
    bad regex or unknown class so a typo in the JSON never silently reclassifies the dataset."""
    path = path or CONFIG_PATH
    raw = {}
    try:
        with open(path) as f:
            raw = json.load(f)
    except FileNotFoundError:
        pass
    cfg = {k: raw.get(k, DEFAULT_CONFIG[k]) for k in DEFAULT_CONFIG}
    cfg["systematic"] = {**DEFAULT_CONFIG["systematic"], **(raw.get("systematic") or {})}
    global REQUIRE_CRITICAL_PASS
    cc = {**raw.get("feature_clean", {}), **raw.get("critical_clean", {})}      # legacy names still accepted
    REQUIRE_CRITICAL_PASS = bool(cc.get("require_critical_pass",
                                        cc.get("require_feature_pass", DEFAULT_CONFIG["critical_clean"]["require_critical_pass"])))
    cfg["critical_clean"] = {"require_critical_pass": REQUIRE_CRITICAL_PASS}
    comp = lambda p: re.compile(p, re.I)
    c = {"raw": cfg, "systematic": cfg["systematic"]}
    for k in _LISTS:
        c[k] = [comp(p) for p in cfg[k]]
    c["rules"] = []
    for p, cls in cfg["rules"]:
        if cls not in CLASSES:
            raise ValueError("s4sysv-test-classes.json: rule %r has unknown class %r" % (p, cls))
        c["rules"].append((comp(p), cls))
    global _ACTIVE
    _ACTIVE = c
    return c


_ACTIVE = None      # compiled config of the last load_config() call (is_trigger default)


def is_trigger(name, cfg=None):
    """True if the test name is a fault-injection TRIGGER step: matches 'inject', not 'inject_not' / 'trigger_not'."""
    cfg = cfg or _ACTIVE or load_config()
    n = name.lower()
    return _any(cfg["inject"], n) and not _any(cfg["inject_not"], n) and not _any(cfg["trigger_not"], n)


def seed_config(path=None):
    """Write DEFAULT_CONFIG to the config path if (and only if) it is missing keys; never overwrites edited values."""
    path = path or CONFIG_PATH
    cur = {}
    try:
        with open(path) as f:
            cur = json.load(f)
    except FileNotFoundError:
        pass
    merged = {**DEFAULT_CONFIG, **{k: v for k, v in cur.items() if k in DEFAULT_CONFIG}}
    if merged != cur or "generated" in cur:
        with open(path, "w") as f:
            json.dump(merged, f, indent=2)
            f.write("\n")
        return True
    return False


def _any(pats, name):
    return any(p.search(name) for p in pats)


def classify_lifecycle(names, cfg):
    """names: test names of ONE lifecycle in execution order -> (classes list, inject_index or None)."""
    low = [n.lower() for n in names]
    inj = next((i for i, n in enumerate(low) if _any(cfg["inject"], n) and not _any(cfg["inject_not"], n)), None)
    out = []
    for i, n in enumerate(low):
        if _any(cfg["excluded"], n):
            out.append("excluded")
        elif _any(cfg["scaffold_always"], n):
            out.append("scaffolding")
        elif i == inj and _any(cfg["inject_check"], n):
            out.append("critical")      # an inject step that also checks (e.g. ..._and_check_for_cas) is a verification
        elif inj is None:
            out.append(next((cls for p, cls in cfg["rules"] if p.search(n)), "review"))
        elif i <= inj:
            out.append("scaffolding")
        elif _any(cfg["critical_setup"], n) or (_any(cfg["verify"], n) and not n.startswith("test_setup")):
            out.append("critical")
        elif n.startswith("test_setup"):
            out.append("scaffolding")
        else:
            out.append("review")
    return out, inj


def compute_classes(db, cfg):
    """Classify every (scenario_id, test_name) in the store by position in its lifecycles.
    A lifecycle = one (build_id, run_idx, scenario_id) ordered by rowid. A test seen in several lifecycles gets its
    most common class (ties -> critical > review > scaffolding). Multi-feature rows (NULL scenario_id) are skipped.
    Returns {"map": {(sid, name): cls}, "lifecycles": n, "no_inject": n}."""
    votes = collections.defaultdict(collections.Counter)
    life = no_inj = 0
    cur, names = None, []

    def flush():
        nonlocal life, no_inj
        if not names:
            return
        cls, inj = classify_lifecycle([n for n in names], cfg)
        life += 1
        no_inj += inj is None
        for n, c in zip(names, cls):
            votes[(cur[2], n)][c] += 1
    for bid, ri, sid, name in db.execute(
            "SELECT build_id, run_idx, scenario_id, test_name FROM results WHERE scenario_id IS NOT NULL AND " + KEEP + " "
            "ORDER BY build_id, run_idx, scenario_id, rowid"):
        key = (bid, ri, sid)
        if key != cur:
            flush()
            cur, names = key, []
        names.append(name)
    flush()
    cmap = {k: min(v.items(), key=lambda kv: (-kv[1], _PRIORITY[kv[0]]))[0] for k, v in votes.items()}
    return {"map": cmap, "lifecycles": life, "no_inject": no_inj}


_FAILING_SPLIT = re.compile(r", (?=test_)")
_SCEN_ID = re.compile(r"s4sysv_(\d+)", re.I)
_OCC_ORDER = ("critical", "review", "scaffolding", "excluded")      # feature-relevant wins over noise
OCC_CLASSES = _OCC_ORDER + ("unclassified",)


def split_failing_tests(failing_tests):
    """nightly_results.failing_tests is ', '-joined; parametrised names contain ', ' themselves, so only split before 'test_'."""
    return [t.strip() for t in _FAILING_SPLIT.split(failing_tests or "") if t.strip()]


def occurrence_class(category, scenario, failing_tests, cmap):
    """Class of ONE nightly_results occurrence (a (build, run) row): None for a PASS, 'excluded' for INFRA_SETUP (fires at
    bring-up, before any test), else the most feature-relevant class among its failing tests (critical > review > scaffolding >
    excluded) looked up by (scenario_id, test_name). A scenario outside the S4SYSV classifier (no s4sysv_<id>) or a category
    we cannot place is 'unclassified'; a test the classifier has never seen counts as 'review' (same default as the rollup)."""
    if category == "PASS":
        return None
    if category == "INFRA_SETUP":
        return "excluded"
    m = _SCEN_ID.match(scenario or "")
    names = split_failing_tests(failing_tests)
    if category != "TEST_FAILURE" or not m or not names:
        return "unclassified"
    got = {cmap.get((m.group(1), n), "review") for n in names}
    return next(c for c in _OCC_ORDER if c in got)


def build_clean(fail, ok):
    """Critical-tests-clean build from its critical/review (fail, ok) counts: no failure (and, if configured, >=1 pass)."""
    return fail == 0 and (ok > 0 or not REQUIRE_CRITICAL_PASS)


def is_critical_test(cls):
    return cls in CRITICAL_CLASSES


def systematic_names(db, cfg):
    """{test_name: (attempts, fails)} over the whole dataset (informational 'systematic' flag source)."""
    return {n: (a or 0, f or 0) for n, a, f in db.execute(
        "SELECT test_name, SUM(status IN ('SUCCESS','FAILURE')), SUM(status='FAILURE') FROM results WHERE " + KEEP + " GROUP BY test_name")}


def emit_tests(db, cfg, cmap, subsystems, out_path):
    """Write the per-feature-file breakdown (same schema as the supervisor prototype, plus n_excluded and the
    'excluded' class). critical_clean = CONCLUSIVE-clean builds (grain build_id): no CRITICAL/REVIEW failure and (cfg
    critical_clean.require_critical_pass, default true) >=1 critical/review pass. critical_builds = conclusive builds (>=1
    attempted critical/review row) = the denominator for critical-tests-clean %; inconclusive builds (setup aborts, short builds)
    are excluded from both. A build whose TRIGGER (inject step, see is_trigger) failed is inconclusive too (the fault was never
    injected): trigger_fail_builds counts them per scenario."""
    g = systematic_names(db, cfg)
    ms, mf = cfg["systematic"]["min_attempts"], cfg["systematic"]["min_failrate"]
    feat = {}
    for sid, fb in db.execute("SELECT scenario_id, feature_basename FROM results WHERE feature_basename IS NOT NULL "
                              "AND scenario_id IS NOT NULL AND " + KEEP + " GROUP BY scenario_id"):
        feat[sid] = fb
    per, builds = {}, {}
    for sid, bid, name, st, n in db.execute(
            "SELECT scenario_id, build_id, test_name, status, COUNT(*) FROM results "
            "WHERE scenario_id IS NOT NULL AND status IN ('SUCCESS','FAILURE') AND " + KEEP + " "
            "GROUP BY scenario_id, build_id, test_name, status"):
        t = per.setdefault(sid, {}).setdefault(name, [0, 0])
        t[0] += n
        t[1] += n if st == "FAILURE" else 0
        b = builds.setdefault(sid, {}).setdefault(bid, [False, False, False, False])   # anyFail, criticalFail, criticalPass, triggerFail
        cls = cmap.get((sid, name), "review")
        if st == "FAILURE":
            b[0] = True
            b[3] = b[3] or is_trigger(name, cfg)
            b[1] = b[1] or is_critical_test(cls)
        elif is_critical_test(cls):
            b[2] = True
    btag = dict(db.execute("SELECT build_id, build_tag FROM builds"))
    blab = {}      # (test_id, build_id) -> lab of that build (results.lab; one lab per build)
    vcount = {}    # (test_id, build_id) -> {variant label: [rows, {speed: rows}]}: the flight script(s) that build ran the test under
    for sid, bid, fb, cands, speed, lab_of, n in db.execute(
            "SELECT scenario_id, build_id, feature_basename, candidates, speed, MIN(lab), COUNT(*) FROM results "
            "WHERE scenario_id IS NOT NULL AND status IN ('SUCCESS','FAILURE') AND " + KEEP + " "
            "GROUP BY scenario_id, build_id, feature_basename, candidates, speed"):
        blab[(sid, bid)] = min(blab.get((sid, bid), lab_of), lab_of) if lab_of else blab.get((sid, bid))
        lab_ = fb or (" + ".join(sorted(json.loads(cands))) if cands else "(unknown)")   # unbound multi-script build: label = the whole script set
        v = vcount.setdefault((sid, bid), {}).setdefault(lab_, [0, {}, not fb])      # [rows, {speed: rows}, unbound multi-script label?]
        v[0] += n
        v[1][speed] = v[1].get(speed, 0) + n
    best = {}      # scenario -> most-complete build (most rows; ties -> newest build id)
    for sid, bid, n in db.execute("SELECT scenario_id, build_id, COUNT(*) FROM results "
                                  "WHERE scenario_id IS NOT NULL AND " + KEEP + " GROUP BY scenario_id, build_id"):
        if sid not in best or (n, bid) > best[sid][0]:
            best[sid] = ((n, bid), bid)
    ordmaps = {}   # scenario -> {test_name: 1-based first-appearance step in that build, by rowid}
    for sid, bid_ in ((k, v[1]) for k, v in best.items()):
        om = ordmaps.setdefault(sid, {})
        for (name,) in db.execute("SELECT test_name FROM results WHERE scenario_id=? AND build_id=? ORDER BY rowid",
                                  (sid, bid_)):
            if name not in om:
                om[name] = len(om) + 1
    scenarios = {}
    for sid, tmap in per.items():
        tests = []
        for name, (a, f) in tmap.items():
            ga, gf = g.get(name, (0, 0))
            cls = cmap.get((sid, name), "review")
            tests.append({"name": name, "ord": 0, "cls": cls, "att": a, "fail": f, "fpct": round(100.0 * f / a, 1),
                          "gfpct": round(100.0 * gf / ga, 1) if ga else 0,
                          "syst": 1 if (ga >= ms and gf / ga >= mf) else 0})
        om = ordmaps.get(sid, {})
        nxt = len(om)
        for t in sorted(tests, key=lambda x: x["name"]):     # tests absent from the chosen build go after it
            if _any(cfg["phase0"], t["name"].lower()):
                t["ord"] = 0
            elif t["name"] in om:
                t["ord"] = om[t["name"]]
            else:
                nxt += 1
                t["ord"] = nxt
        tests.sort(key=lambda x: x["ord"])
        bl = builds.get(sid, {})
        variants = _variants(sid, bl, vcount, blab, btag)
        count = lambda c: sum(1 for t in tests if t["cls"] == c)
        scenarios[sid] = {
            "subsystem": subsystems.get(sid, ""), "feature": feat.get(sid, ""), "builds": len(bl),
            "scenario_clean": sum(1 for v in bl.values() if not v[0]),
            "critical_clean": sum(1 for v in bl.values() if not v[3] and build_clean(int(v[1]), int(v[2]))),
            "critical_builds": sum(1 for v in bl.values() if not v[3] and (v[1] or v[2])),   # conclusive: a critical/review test ran, trigger did not fail
            "trigger_fail_builds": sum(1 for v in bl.values() if v[3]),     # fault never injected -> inconclusive, in neither bucket
            "n_critical": count("critical"), "n_scaffolding": count("scaffolding"), "n_review": count("review"),
            "n_excluded": count("excluded"), "tests": tests, "variants": variants}
        sc = scenarios[sid]
        # masked = id Ready only via some variants while a real (single-script) variant is not Ready; an unbound multi-script set
        # (multi=true: iterations run together, not attributable to one script) is a variant entry but is not a masked variant
        sc["variant_masked"] = bool(sc["critical_clean"]) and _masked(variants)
        # LEGACY ALIASES (old dashboard keys; dual-written until the dashboard cuts over - delete in pass 2)
        sc["raw_clean"], sc["feat_clean"], sc["feat_builds"] = sc["scenario_clean"], sc["critical_clean"], sc["critical_builds"]
    out = {"generated": datetime.datetime.now().isoformat(timespec="seconds"), "classes": list(CLASSES),
           "scenarios": scenarios}
    tmp = out_path + ".tmp"
    with open(tmp, "w") as f:
        f.write(json.dumps(TERMS.flip(out), separators=(",", ":")))    # published in the org's vocabulary (s4sysv_terms)
    os.replace(tmp, out_path)
    return out


def _tier(clean, conclusive):
    return "Ready" if clean else ("Failing" if conclusive else "Never-ran")


_VER_RE = re.compile(r"s4tc-v(\d+)")


def _version(tag):
    """'v3' / 'v4' from a build_tag (s4tc-v<N>...); None for any other version, unknown or missing tag (kept out of the cells)."""
    m = _VER_RE.match(tag or "")
    return "v" + m.group(1) if m and m.group(1) in ("3", "4") else None


def _variants(sid, bl, vcount, blab=None, btag=None):
    """Per-flight-script breakdown of one test's builds. Each build belongs to exactly ONE variant (the label carrying most of its
    rows: feature_basename, i.e. the .feature file without directory/extension, so releases/ and legacy/ copies collapse; an unbound
    multi-script build is labelled by its whole script set). Per build the SAME flags as the id level (bl: anyFail, criticalFail,
    criticalPass, triggerFail): conclusive = trigger ok and a critical/review row ran; clean = critical-clean; test_clean = no FAILURE
    row at all. cells = {lab: {v3|v4: {builds, conclusive, clean, test_clean}}} plus an "overall" lab (union of labs); a lab/version
    with no builds is omitted. Builds on any other/unknown tag are in no cell: counted in `excluded`, so
    sum(cells.overall.*) + excluded = the variant totals (builds, conclusive, clean, test_clean), and the totals sum to the test's own."""
    out = {}
    for bid, v in bl.items():
        labs = vcount.get((sid, bid)) or {"(unknown)": [0, {}, True]}
        bound = {k: x for k, x in labs.items() if not x[2]}     # a build with any file-bound rows is that file's variant, whatever else it ran
        lab_ = min(bound or labs, key=lambda k: (-labs[k][0], k))
        o = out.setdefault(lab_, {"variant": lab_, "multi": labs[lab_][2], "speed": None, "builds": 0, "conclusive": 0, "clean": 0,
                                  "test_clean": 0, "excluded": {"builds": 0, "conclusive": 0, "clean": 0, "test_clean": 0},
                                  "cells": {}, "_sp": {}})
        f = {"builds": 1, "conclusive": int((not v[3]) and bool(v[1] or v[2])),
             "clean": int((not v[3]) and build_clean(int(v[1]), int(v[2]))), "test_clean": int(not v[0])}
        for k, n in f.items():
            o[k] += n
        ver = _version((btag or {}).get(bid))
        if ver is None:
            for k, n in f.items():
                o["excluded"][k] += n
        else:
            for lab in ((blab or {}).get((sid, bid)) or "(unknown)", "overall"):
                c = o["cells"].setdefault(lab, {}).setdefault(ver, {"builds": 0, "conclusive": 0, "clean": 0, "test_clean": 0})
                for k, n in f.items():
                    c[k] += n
        for sp, n in labs[lab_][1].items():
            if sp is not None:
                o["_sp"][sp] = o["_sp"].get(sp, 0) + n
    rows = []
    for o in out.values():
        sp = o.pop("_sp")
        o["speed"] = max(sp, key=lambda k: (sp[k], -k)) if sp else None
        o["cells"] = {lab: dict(sorted(vs.items())) for lab, vs in sorted(o["cells"].items(), key=lambda kv: (kv[0] == "overall", kv[0]))}
        rows.append(o)
    return sorted(rows, key=lambda o: (not o["clean"], o["variant"]))


def _masked(variants):
    """Ready id (caller checks) whose real (single-script) variant has a tested lab x version cell that is not Ready."""
    return any(_tier(c["clean"], c["conclusive"]) != "Ready"
               for v in variants if not v["multi"]
               for lab, vs in v["cells"].items() if lab != "overall" for c in vs.values())


def review_triage(doc, min_att=20, min_fpct=50.0, top=25):
    """High-fail tests still in 'review', aggregated by test name across scenarios (for a human to triage)."""
    agg = {}
    for sid, s in doc["scenarios"].items():
        for t in s["tests"]:
            if t["cls"] == "review":
                a = agg.setdefault(t["name"], [0, 0, set(), t["gfpct"]])
                a[0] += t["att"]; a[1] += t["fail"]; a[2].add(sid)
    rows = [(n, a, f, len(s), round(100.0 * f / a, 1)) for n, (a, f, s, _) in agg.items() if a >= min_att]
    rows = [r for r in rows if r[4] >= min_fpct]
    rows.sort(key=lambda r: -r[2])
    return rows[:top]

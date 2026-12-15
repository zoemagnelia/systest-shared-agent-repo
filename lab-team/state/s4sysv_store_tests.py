import importlib.util, os, sqlite3, tempfile, unittest, json
spec = importlib.util.spec_from_file_location("m", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "s4sysv-metrics.py"))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

V = {"CRITL|s4sysv_1_60knots_a": dict(lab="CRITL", scenario_id="1", feature="s4sysv_1_60knots_a", subsystem="Flight Sensors", facet="FMET", speed=60)}
for i in (1, 2):
    V["SCITL2|s4sysv_2_iteration_%d_b" % i] = dict(lab="SCITL2", scenario_id="2", feature="s4sysv_2_iteration_%d_b" % i, subsystem="Powered Network", facet="FMET", speed=None)
SC = {"1": dict(subsystem="Flight Sensors", facet="FMET"), "2": dict(subsystem="Powered Network", facet="FMET")}
A = m.Attributor(V, SC)

def build(bid, lab, source, fsf, tests, ts="2026-10-01T00:00:00Z"):
    b = dict(build_id=bid, ts=ts, lab=lab, source=source, branch="develop")
    return m.result_rows(b, A.build(lab, fsf), tests)

def T(name, status="SUCCESS", ignored=False): return {"name": name, "status": status, "duration": 1, "ignored": ignored}

class S(unittest.TestCase):
    def setUp(self):
        self.db = m.open_db(":memory:")
    def put(self, rows):
        self.db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?"*18), rows)
    def test_bare(self):
        self.assertEqual(m.bare_test("sim-automation.run_003: test_x[1]"), (3, "test_x[1]"))
        self.assertEqual(m.bare_test("test_y"), (0, "test_y"))
    def test_single_saas_bare_basename_unions_with_nightly(self):
        r1 = build(1, "CRITL", "nightly", "a/b/s4sysv_1_60knots_a.feature", [T("sim-automation.run_001: test_t")])
        r2 = build(2, "CRITL", "saas", "s4sysv_1_60knots_a", [T("sim-automation.run_001: test_t", "FAILURE")])
        self.assertEqual(r1[0][8], r2[0][8]); self.assertEqual(r1[0][8], "CRITL|s4sysv_1_60knots_a")
        self.assertEqual(r2[0][14], 60)
    def test_multi_marker_and_candidates(self):
        fsf = "p/s4sysv_2_iteration_1_b.feature p/s4sysv_2_iteration_2_b.feature"
        r = build(3, "SCITL2", "nightly", fsf, [T("sim-automation.run_001: test_t")])[0]
        self.assertEqual(r[11], 1); self.assertIn("multi:2#2:", r[8]); self.assertIsNone(r[9])
        self.assertEqual(sorted(json.loads(r[10])), ["s4sysv_2_iteration_1_b", "s4sysv_2_iteration_2_b"])
        self.assertEqual(r[12], "Powered Network")
    def test_multi_bound_when_name_carries_feature(self):
        fsf = "p/s4sysv_2_iteration_1_b.feature p/s4sysv_2_iteration_2_b.feature"
        r = build(3, "SCITL2", "nightly", fsf, [T("run_001: test_s4sysv_2_iteration_2_b_x")])[0]
        self.assertEqual(r[8], "SCITL2|s4sysv_2_iteration_2_b"); self.assertEqual(r[11], 0)
    def test_idempotent_upsert(self):
        rows = build(1, "CRITL", "saas", "s4sysv_1_60knots_a", [T("run_001: t"), T("run_002: t")])
        self.put(rows); self.put(rows)
        self.assertEqual(self.db.execute("select count(*) from results").fetchone()[0], 2)
    def test_ignored_not_attempt_and_unknown_feature(self):
        rows = build(1, "SCITL1", "saas", "s4sysv_9_vsc1_0knots_zzz", [T("run_001: t", "UNKNOWN", True), T("run_001: u")])
        self.assertEqual([r[15] for r in rows], ["IGNORED", "SUCCESS"])
        self.assertEqual(rows[0][12], "Powered Network"); self.assertEqual(rows[0][17], "heuristic")
        self.assertEqual(rows[0][14], 0)
    def test_rollup(self):
        self.put(build(1, "CRITL", "saas", "s4sysv_1_60knots_a", [T("run_001: p"), T("run_001: f", "FAILURE"), T("run_001: fl")]))
        self.put(build(2, "CRITL", "nightly", "s4sysv_1_60knots_a", [T("run_001: p"), T("run_001: f", "FAILURE"), T("run_001: fl", "FAILURE")]))
        self.put(build(3, "SCITL2", "nightly", "x/s4sysv_2_iteration_1_b.feature x/s4sysv_2_iteration_2_b.feature", [T("run_001: q")]))
        r = m.rollup(self.db); v = r["variant_level"]; sc = r["scenario_level"]
        self.assertEqual(v["totals"]["tests"], 4); self.assertEqual(v["totals"]["never_passed"], 1)
        self.assertEqual(v["totals"]["flaky"], 1); self.assertEqual(v["totals"]["ever_passed"], 3)
        self.assertEqual(v["by_subsystem"]["Flight Sensors"]["attempts"], 6)
        self.assertEqual(v["by_subsystem_speed"]["Flight Sensors"]["60kt"]["tests"], 3)
        self.assertEqual(v["by_subsystem_speed"]["Powered Network"]["N/A"]["tests"], 1)
        self.assertEqual(v["by_source"]["both"]["tests"], 3)
        self.assertEqual(sc["totals"]["tests"], 4); self.assertIn("60kt", v["by_speed"])
    def test_cross_source_scenario_overlap_with_different_basenames(self):
        # nightly names the speed, saas names the iteration: variant keys differ, scenario_id matches
        self.put(build(1, "CRITL", "nightly", "s4sysv_1_60knots_a", [T("run_001: p"), T("run_001: n", "FAILURE")]))
        self.put(build(2, "SCITL1", "saas", "s4sysv_1_iteration_2_zzz", [T("run_001: p", "FAILURE"), T("run_001: s")]))
        self.put(build(3, "SCITL1", "saas", "s4sysv_1_iteration_2_zzz", [T("run_001: p"), T("run_001: n")]))
        r = m.rollup(self.db); sc = r["scenario_level"]; v = r["variant_level"]
        self.assertEqual(v["by_source"]["both"]["tests"], 0)
        o = sc["by_source"]
        self.assertEqual((o["both"]["tests"], o["nightly_only"]["tests"], o["saas_only"]["tests"]), (2, 0, 1))
        self.assertEqual(o["total"], sc["totals"]["tests"])
        self.assertEqual((o["both"]["ever_passed"], o["saas_only"]["ever_passed"]), (2, 1))
        self.assertEqual(sc["totals"]["tests"], 3)
        self.assertEqual(sc["totals"]["ever_passed"], 3)       # n passed only in saas
        self.assertEqual(sc["totals"]["flaky"], 2)             # p and n each pass+fail
        self.assertEqual(sc["totals"]["never_passed"], 0)
        self.assertEqual(sc["by_subsystem"]["Flight Sensors"]["tests"], 3)
    def test_reattribute_changes_only_attrs(self):
        self.db.execute("INSERT INTO builds (build_id,ts,lab,source,config,branch,number,status,flight_script,ntests,ingested_at) VALUES (3,'t','SCITL2','nightly','c','develop','1','S',?,2,'n')", ("x/s4sysv_2_iteration_1_b.feature x/s4sysv_2_iteration_2_b.feature",))
        self.put(build(3, "SCITL2", "nightly", "x/s4sysv_2_iteration_1_b.feature x/s4sysv_2_iteration_2_b.feature", [T("run_001: q", "FAILURE")]))
        self.db.execute("UPDATE results SET subsystem='zzz'"); m.reattribute(A, self.db)
        r = self.db.execute("select subsystem,status from results").fetchone()
        self.assertEqual(r, ("Powered Network", "FAILURE"))

class Soft(unittest.TestCase):
    LOG = ("x lab_manager.py:631 Discovered simulation USID: E0D3A235D17ECBF2\n"
           "ru_reflash.py:132 Checking (build_tag=s4tc-v3-b289, lab_tag=critl, expected_usid=e0d3a235d17ecbf2)\n")
    def get(self, path):
        return {"revisions": {"revision": [{"version": "6a9a40fd7e17d0b00191bdae0c36da95626e0d00"}]},
                "properties": {"property": [
                    {"name": "env.FLIGHT_SCRIPT_FILE", "value": "a/s4sysv_1_60knots_a.feature"},
                    {"name": "env.JOBY_MAESTRO_BASE_TAG", "value": "release-latest"},
                    {"name": "env.SLL_AUTOMATION_PRESET", "value": "mode_2e"},
                    {"name": "env.SECRET", "value": None}]}}
    def test_fetch_meta_usid_and_pins(self):
        calls = []
        def art(bid, path): calls.append(path); return self.LOG
        mt = m.fetch_meta(self.get, 7, art)
        self.assertEqual(mt["usid"], "e0d3a235d17ecbf2"); self.assertEqual(mt["build_tag"], "s4tc-v3-b289")
        self.assertEqual((mt["vcs_number"][:10], mt["maestro_tag"], mt["preset"]), ("6a9a40fd7e", "release-latest", "mode_2e"))
        self.assertEqual(calls, [m.USID_LOG])
    def test_fetch_meta_no_artifact_is_none(self):
        mt = m.fetch_meta(self.get, 7, lambda b, p: None)
        self.assertIsNone(mt["usid"]); self.assertEqual(mt["preset"], "mode_2e")
    def test_software_key_prefers_usid(self):
        self.assertEqual(m.software_key({"usid": "abcdef0123456789", "vcs_number": "ff"})[2], "abcdef0123")
        self.assertEqual(m.software_key({"usid": None, "vcs_number": "6a9a40fd7e17"})[::2], ("vcs", "6a9a40fd7e"))
        self.assertEqual(m.software_key({})[0], "unknown")
    def test_enrich_idempotent_and_slices(self):
        db = m.open_db(":memory:")
        mk = lambda bid, usid, vcs, preset: db.execute(
            "INSERT INTO builds (build_id,ts,lab,source,config,branch,number,status,flight_script,ntests,usid,vcs_number,preset,meta_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,'x')", (bid, "2026-10-01T00:00:00Z", "CRITL", "saas", "c", "develop", "1", "S", "f", 1, usid, vcs, preset))
        mk(1, "aaaaaaaaaaaaaaaa", "v1" * 20, "mode_a"); mk(2, None, "bbbbbbbbbbbbbbbbbbbb", "mode_b")
        rows = []
        for bid, st in ((1, "SUCCESS"), (2, "FAILURE"), (2, "SUCCESS")):
            rows += build(bid, "CRITL", "saas", "s4sysv_1_60knots_a", [T("run_001: t", st)])
        db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?"*18), rows)
        db.execute("UPDATE results SET build_id=2 WHERE 0")  # no-op
        r = m.rollup(db, scope=None)
        sw = {x["key"]: x for x in r["by_software"]["items"]}
        self.assertEqual(set(sw), {"aaaaaaaaaa", "bbbbbbbbbb"})
        self.assertEqual(sw["aaaaaaaaaa"]["kind"], "usid"); self.assertEqual(sw["bbbbbbbbbb"]["kind"], "vcs")
        self.assertNotIn("by_preset", r)
        db.execute("UPDATE builds SET build_tag='s4tc-v3-b285' WHERE build_id=1")
        mk(3, "aaaaaaaaaaaaaaaa", "v2" * 20, "mode_a"); db.execute("UPDATE builds SET build_tag='s4tc-v3-b284' WHERE build_id=3")
        db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?"*18), build(3, "CRITL", "saas", "s4sysv_1_60knots_a", [T("run_001: t")]))
        sw2 = {x["key"]: x for x in m.rollup(db, scope=None)["by_software"]["items"]}
        self.assertEqual(sw2["aaaaaaaaaa"]["tags"], ["s4tc-v3-b284", "s4tc-v3-b285"])
        self.assertEqual(sw2["bbbbbbbbbb"]["tags"], [])
        self.assertEqual({k: v for k, v in sw2["aaaaaaaaaa"]["scenario_health"].items() if k not in ("feature", "critical", "readiness", "by_speed")}, {"run_scenarios": 1, "clean_run": 1, "fully_green": 1, "clean_run_pct": 100.0, "fully_green_pct": 100.0})
        self.assertEqual(sw2["aaaaaaaaaa"]["usid"], "aaaaaaaaaaaaaaaa"); self.assertNotIn("usid", sw2["bbbbbbbbbb"])
        bd = sw2["aaaaaaaaaa"]["breakdown"]
        self.assertEqual([(x["subsystem"], x["facet"], x["tests"], x["ever_passed"]) for x in bd], [("Flight Sensors", "FMET", 1, 1)])
        self.assertEqual(bd[0]["pass_rate"], 1.0)
        self.assertEqual({k: v for k, v in bd[0]["by_lab"]["CRITL"].items() if k not in ("feature", "critical")}, {"tests": 1, "ever_passed": 1, "pass_rate": 1.0, "run_scenarios": 1, "clean_run_pct": 100.0})
        self.assertEqual((bd[0]["run_scenarios"], bd[0]["clean_run_pct"]), (1, 100.0))
        self.assertEqual(list(bd[0]["by_lab"]), ["CRITL"])
        v = db.execute("SELECT usid, build_tag, build_number, subsystem, status FROM v_results WHERE build_id=1").fetchall()
        self.assertEqual(v, [("aaaaaaaaaaaaaaaa", "s4tc-v3-b285", "1", "Flight Sensors", "SUCCESS")])
        n = db.execute("select count(*) from builds where meta_at is not null").fetchone()[0]
        self.assertEqual(m.enrich(lambda p: 1/0, None, db)["builds"], 0)   # nothing left to enrich, no GETs
        self.assertEqual(n, 3)

class Night(unittest.TestCase):
    def test_window_boundaries_pt(self):
        import datetime as dt
        utc = dt.timezone.utc
        s, e = m.last_night_window(dt.datetime(2026, 10, 19, 20, 0, tzinfo=utc))   # 13:00 PDT Mon
        self.assertEqual((s.isoformat(), e.isoformat()), ("2026-10-18T08:00:00-07:00", "2026-10-19T08:00:00-07:00"))
        s, e = m.last_night_window(dt.datetime(2026, 10, 19, 10, 0, tzinfo=utc))   # 03:00 PDT: 08:00 not yet reached
        self.assertEqual(e.isoformat(), "2026-10-18T08:00:00-07:00")
        s, e = m.last_night_window(dt.datetime(2026, 11, 2, 18, 0, tzinfo=utc))    # after DST end (PST)
        self.assertEqual((s.isoformat(), e.isoformat()), ("2026-11-01T08:00:00-08:00", "2026-11-02T08:00:00-08:00"))
    def test_last_night_block(self):
        import datetime as dt
        db = m.open_db(":memory:")
        db.execute("INSERT INTO builds (build_id,ts,lab,source,config,branch,number,status,flight_script,ntests,usid,build_tag,meta_at)"
                   " VALUES (1,'x','CRITL','nightly','c','d','1','S','f',1,'aaaaaaaaaaaaaaaa','t1','x')")
        db.execute("INSERT INTO builds (build_id,ts,lab,source,config,branch,number,status,flight_script,ntests,usid,build_tag,meta_at)"
                   " VALUES (2,'x','SCITL1','saas','c','d','1','S','f',1,'aaaaaaaaaaaaaaaa','t2','x')")
        for bid, lab, src, ts, tests in ((1, "CRITL", "nightly", "2026-10-19T05:00:00Z", [T("run_001: a"), T("run_001: b", "FAILURE")]),
                                         (2, "SCITL1", "saas", "2026-10-19T14:00:00Z", [T("run_001: a")]),    # 07:00 PDT, inside
                                         (2, "SCITL1", "saas", "2026-10-19T15:00:01Z", [T("run_002: z")]),     # 08:00:01 PDT, outside
                                         (2, "SCITL1", "saas", "2026-10-17T05:00:00Z", [T("run_003: old")])):  # before window
            db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?"*18),
                           build(bid, lab, src, "s4sysv_1_60knots_a", tests, ts=ts))
        ln = m.last_night(db, dt.datetime(2026, 10, 19, 20, 0, tzinfo=dt.timezone.utc))
        self.assertEqual({k: ln["totals"][k] for k in ("tests", "attempts", "passes", "fails", "pass_rate", "builds", "failed_builds")},
                         {"tests": 2, "attempts": 3, "passes": 2, "fails": 1, "pass_rate": 0.6667, "builds": 2, "failed_builds": 1})
        self.assertEqual({x["lab"]: x["failed_builds"] for x in ln["by_lab"]}, {"CRITL": 1, "SCITL1": 0})
        self.assertEqual(ln["by_source"]["saas"]["attempts"], 1)
        self.assertEqual(ln["usids"][0]["tags"], ["t1", "t2"]); self.assertEqual(ln["usids"][0]["labs"], ["CRITL", "SCITL1"])
        self.assertEqual(ln["by_subsystem"][0]["subsystem"], "Flight Sensors")
        # one scenario (id 1), failed in build 1 -> run 1, failed 1, clean 0; by_lab: CRITL failed, SCITL1 clean
        self.assertEqual({k: ln["totals"][k] for k in ("run_scenarios", "clean_scenarios", "failed_scenarios", "clean_pct")},
                         {"run_scenarios": 1, "clean_scenarios": 0, "failed_scenarios": 1, "clean_pct": 0.0})
        self.assertEqual({lb: {k: v for k, v in x.items() if k not in ("feature", "critical", "critical_runs", "critical_clean_runs", "test_clean_runs")} for lb, x in ln["by_subsystem"][0]["by_lab"].items()},
                         {"CRITL": {"run_scenarios": 1, "clean_scenarios": 0, "clean_pct": 0.0},
                          "SCITL1": {"run_scenarios": 1, "clean_scenarios": 1, "clean_pct": 100.0}})
        bl = {x["lab"]: x for x in ln["by_lab"]}
        self.assertEqual((bl["CRITL"]["failed_scenarios"], bl["SCITL1"]["failed_scenarios"], bl["SCITL1"]["clean_pct"]), (1, 0, 100.0))

class Health(unittest.TestCase):
    def test_scenario_health(self):
        db = m.open_db(":memory:")
        put = lambda bid, sid, tests: db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?"*18),
              [r[:7] + (sid,) + r[8:] for r in build(bid, "CRITL", "saas", "s4sysv_1_60knots_a", tests)])
        put(1, "1", [T("run_001: a"), T("run_001: b", "FAILURE")])           # build1 has a failure
        put(2, "1", [T("run_001: a"), T("run_001: b")])                      # build2 clean -> clean_run, both tests passed
        put(3, "2", [T("run_001: a"), T("run_001: b", "FAILURE")])          # never clean, b never passes
        put(4, "3", [T("run_001: a"), T("run_001: s", "UNKNOWN", True)])    # clean, 's' only skipped
        h = m.scenario_health(db, authored=10)
        o = h["overall"]
        self.assertEqual((o["run_scenarios"], o["fully_green"], o["clean_run"], o["fully_green_strict"], o["authored_scenarios"]), (3, 2, 2, 1, 10))
        self.assertIsNone(o["run_pct_of_authored"])   # no coverage.json numerator when authored is passed explicitly
        self.assertEqual(h["by_subsystem"][0]["run_scenarios"], 3)
        # sc1: build1 failed + build2 clean -> flaky; sc2: only failing build -> never; sc3: clean only -> ever, not flaky
        self.assertEqual((o["ever_passed_scenarios"], o["never_passed_scenarios"], o["flaky_scenarios"]), (2, 1, 1))
        self.assertEqual(o["ever_passed_scenarios"] + o["never_passed_scenarios"], o["run_scenarios"])
        self.assertEqual((o["ever_passed_scenarios_pct"], o["never_passed_scenarios_pct"], o["flaky_scenarios_pct"]), (66.7, 33.3, 33.3))
    def test_scope_to_authored_manifest(self):
        db = m.open_db(":memory:")
        put = lambda bid, sid, src, tests: db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?"*18),
              [r[:7] + (sid,) + r[8:] for r in build(bid, "CRITL", src, "s4sysv_1_60knots_a", tests)])
        put(1, "1", "nightly", [T("run_001: a")])
        put(2, "2", "nightly", [T("run_001: a", "FAILURE")])
        put(3, "9", "saas", [T("run_001: a", "FAILURE")])          # ran, not authored
        h = m.scenario_health(db, authored=2, scope={"1", "2"})
        o = h["overall"]
        self.assertEqual((o["run_scenarios"], o["run_scenarios_all"], o["scope"], o["excluded_not_authored"]), (2, 3, "authored", ["9"]))
        r = o["readiness"]
        self.assertEqual((r["run_scenarios"], r["verified_ready"], r["verified_failing"], r["never_verified"]), (2, 1, 1, 0))
        self.assertEqual(sum(x["run_scenarios"] for x in h["by_subsystem"]), 2)
        self.assertEqual(sum(v["run_scenarios"] for v in h["by_source"].values()), 2)
        self.assertEqual(h["by_source"]["saas_only"]["run_scenarios"], 0)
        u = m.scenario_health(db, authored=2)["overall"]          # no scope = unchanged behaviour
        self.assertEqual((u["run_scenarios"], u["scope"], u["excluded_not_authored"]), (3, "all_run", []))
    def test_by_software_scoped_to_authored(self):
        db = m.open_db(":memory:")
        for bid, sid, tests in ((1, "1", [T("run_001: a")]), (2, "9", [T("run_001: a", "FAILURE")])):
            db.execute("INSERT INTO builds (build_id,ts,lab,source,config,branch,number,status,flight_script,ntests,usid,vcs_number,preset,meta_at)"
                       " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,'x')", (bid, "2026-10-01T00:00:00Z", "CRITL", "nightly", "c", "develop", "1", "S", "f", 1, "aaaaaaaaaaaaaaaa", None, "p"))
            db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?"*18),
                           [r[:7] + (sid,) + r[8:] for r in build(bid, "CRITL", "nightly", "s4sysv_1_60knots_a", tests)])
        cm = m.CLS.compute_classes(db, m.CLS.load_config("/nonexistent"))["map"]
        un = m.rollup(db, cmap=cm, scope=None)["by_software"]["items"][0]
        sc = m.rollup(db, cmap=cm, scope={"1"})["by_software"]["items"][0]
        self.assertEqual((un["scenario_health"]["run_scenarios"], sc["scenario_health"]["run_scenarios"]), (2, 1))
        self.assertEqual(sc["scenario_health"]["readiness"]["verified_failing"], 0)
        self.assertEqual((un["tests"], sc["tests"]), (un["tests"], un["tests"]))        # test-level numbers are not scoped
        self.assertEqual(m.rollup(db, cmap=cm, scope={"1"})["by_release"]["count"], m.rollup(db, cmap=cm, scope=None)["by_release"]["count"])

class BuildHealth(unittest.TestCase):
    def test_weekly_clean_rate(self):
        import datetime as dt
        db = m.open_db(":memory:")
        now = dt.datetime(2026, 10, 19, 20, 0, tzinfo=dt.timezone.utc)
        spec = [(1, "2026-10-18T10:00:00Z", "nightly", "SUCCESS"),                    # this week, clean
                (2, "2026-10-17T10:00:00Z", "saas", "FAILURE"),                       # this week, failed
                (3, "2026-10-10T10:00:00Z", "nightly", "SUCCESS"),                    # last week, clean
                (4, "2026-10-09T10:00:00Z", "nightly", "SUCCESS"),                    # last week, clean
                (5, "2026-10-08T10:00:00Z", "saas", "FAILURE"),                       # last week, failed
                (6, "2026-09-01T10:00:00Z", "saas", "FAILURE")]                       # outside the 5 buckets, in overall
        for bid, ts, src, st in spec:
            db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?"*18),
                           build(bid, "CRITL", src, "s4sysv_1_60knots_a", [T("run_001: a", st), T("run_001: i", "UNKNOWN", True)], ts=ts))
        h = m.build_health(db, now)
        self.assertEqual(h["this_week"], {"clean_rate_pct": 50.0, "builds": 2, "critical_clean_rate_pct": 50.0})
        self.assertEqual(h["last_week"], {"clean_rate_pct": 66.7, "builds": 3, "critical_clean_rate_pct": 66.7})
        self.assertEqual(h["delta_pts"], -16.7); self.assertEqual(h["critical_delta_pts"], -16.7)
        self.assertEqual((h["overall"]["critical_clean_builds"], h["weekly"][-1]["critical_clean_builds"]), (3, 1))
        self.assertEqual(h["overall"]["builds"], 6); self.assertEqual(len(h["weekly"]), 5)
        self.assertEqual((h["weekly"][-1]["week_start"], h["weekly"][-2]["week_start"]), ("2026-10-12", "2026-10-05"))
        self.assertEqual(h["by_source"]["nightly"]["this_week"], {"clean_rate_pct": 100.0, "builds": 1, "critical_clean_rate_pct": 100.0})

    def test_critical_clean_discounts_scaffolding_failure(self):
        import datetime as dt
        db = m.open_db(":memory:")
        now = dt.datetime(2026, 10, 19, 20, 0, tzinfo=dt.timezone.utc)
        db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?"*18),
                       build(1, "CRITL", "nightly", "s4sysv_1_60knots_a",
                             [T("run_001: test_setup__bring_airplane_to_x", "FAILURE"), T("run_001: a")], ts="2026-10-18T10:00:00Z"))
        h = m.build_health(db, now)
        w = h["weekly"][-1]
        self.assertEqual((w["clean_builds"], w["critical_clean_builds"]), (0, 1))

class BySpeed(unittest.TestCase):
    def test_scenario_by_speed(self):
        db = m.open_db(":memory:")
        def put(bid, feat, tests):
            db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?"*18),
                           build(bid, "CRITL", "saas", feat, tests))
        put(1, "s4sysv_1_60knots_a", [T("run_001: a"), T("run_001: b")])               # 60kt clean
        put(2, "s4sysv_1_0knots_a", [T("run_001: a"), T("run_001: b", "FAILURE")])     # 0kt: failing only
        put(3, "s4sysv_2_iteration_1_n", [T("run_001: a")])                            # N/A clean
        h = m.scenario_health_by_speed(db)
        self.assertEqual(list(h), ["0kt", "60kt", "N/A"])
        self.assertEqual((h["60kt"]["run_scenarios"], h["60kt"]["clean_run"], h["60kt"]["fully_green"]), (1, 1, 1))
        self.assertEqual((h["0kt"]["run_scenarios"], h["0kt"]["clean_run"], h["0kt"]["fully_green"]), (1, 0, 0))
        self.assertEqual(h["N/A"]["clean_run_pct"], 100.0)
        self.assertEqual(len(m.scenario_health(db, authored=1)["by_speed"]), 3)

class BySource(unittest.TestCase):
    def test_scenario_by_source(self):
        db = m.open_db(":memory:")
        def put(bid, src, feat, tests):
            db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?"*18),
                           build(bid, "CRITL", src, feat, tests))
        put(1, "nightly", "s4sysv_1_60knots_a", [T("run_001: a", "FAILURE")])          # sc1 nightly: failed
        put(2, "saas", "s4sysv_1_60knots_a", [T("run_001: a")])                       # sc1 saas: clean -> both, clean, green
        put(3, "nightly", "s4sysv_2_iteration_1_n", [T("run_001: a", "FAILURE")])     # sc2 nightly only, never clean
        put(4, "saas", "s4sysv_3_iteration_1_n", [T("run_001: a")])                   # sc3 saas only, clean
        h = m.scenario_health_by_source(db)
        self.assertEqual((h["both"]["run_scenarios"], h["both"]["clean_run"], h["both"]["fully_green"]), (1, 1, 1))
        self.assertEqual((h["nightly_only"]["run_scenarios"], h["nightly_only"]["clean_run"]), (1, 0))
        self.assertEqual((h["saas_only"]["run_scenarios"], h["saas_only"]["clean_run_pct"]), (1, 100.0))
        self.assertEqual(sum(v["run_scenarios"] for v in h.values()), 3)

CLS = m.CLS

class Override(unittest.TestCase):
    def test_5114_override_and_token_boundaries(self):
        a = m.Attributor({}, {}).one("CRITL", "s4sysv_5114_ethernet_communication_and_low_voltage_jpodl_redundancy_to_the_fccs")
        self.assertEqual((a["scenario_id"], a["subsystem"], a["facet"], a["attr_src"]), ("5114", "Powered Network", "FMET", "override"))
        self.assertEqual(m.heuristic_subsystem("x_jpodl_y"), "Powered Network")
        self.assertEqual(m.heuristic_subsystem("a_fccs"), "Powered Network")
        self.assertIsNone(m.heuristic_subsystem("resource_scsi_x"))     # no raw-substring matching (esc/csi inside words)

class Classify(unittest.TestCase):
    def setUp(self):
        self.cfg = CLS.load_config("/nonexistent")     # DEFAULT_CONFIG
    def cl(self, names):
        return CLS.classify_lifecycle(names, self.cfg)
    def test_position_phases(self):
        names = ["test_setup", "test_take_off_to_10_meters", "test_verify_x_before_injecting_fault",
                 "test_setup__inject_faults", "test_verify_injected_faults", "test_setup__stabilize_aircraft__1",
                 "test_setup__input_commands__lateral[right]", "test_verify_handling_limits__lateral",
                 "test_setup__remove_fault", "test_check_health_statuses_after_fault_removed", "test_something_odd"]
        c, inj = self.cl(names)
        self.assertEqual(inj, 3)
        self.assertEqual(c, ["scaffolding", "scaffolding", "scaffolding", "scaffolding", "critical", "scaffolding",
                             "scaffolding", "critical", "critical", "critical", "review"])
    def test_baseline_checks_always_scaffolding(self):
        names = ["test_setup__inject_loss_of_power_1", "test_verify_initial_power_status_of_the_uplink[Blue 1]",
                 "test_verify_loss_of_power", "test_setup__inject_loss_of_power_2",
                 "test_verify_initial_power_status_of_the_uplink[Blue 2]", "test_verify_x_before_fault_injected_again"]
        c, _ = self.cl(names)
        self.assertEqual(c[1], "scaffolding"); self.assertEqual(c[4], "scaffolding"); self.assertEqual(c[2], "critical")
        self.assertEqual(c[5], "scaffolding")
    def test_excluded_overrides_position(self):
        c, _ = self.cl(["test_setup__inject_faults", "test_check_ism_health_statuses_x", "lab_configuration",
                        "test_verify_cbit_failed_to_the_mission_display_computers[a]",
                        "test_check_health_statuses__fault_removed"])
        self.assertEqual(c[1:], ["excluded"] * 4)
    def test_wind_is_not_an_inject_and_fallback_rules(self):
        c, inj = self.cl(["test_setup", "test_setup__inject_wind_at_90_degrees_relative_to_the_aircraft_heading",
                          "test_verify_handling_limits__lateral", "test_verify_cas_message", "test_mystery"])
        self.assertIsNone(inj)
        self.assertEqual(c, ["scaffolding", "scaffolding", "critical", "critical", "review"])
    def test_inject_step_that_also_checks_is_critical(self):
        c, inj = self.cl(["test_setup", "test_inject_total_loss_fault_on_qi_1a_and_check_for_cas", "test_verify_x"])
        self.assertEqual((inj, c), (1, ["scaffolding", "critical", "critical"]))
    def test_phase0_ord_zero(self):
        db = m.open_db(":memory:")
        db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?" * 18), build(
            1, "CRITL", "nightly", "s4sysv_1_60knots_a", [T("sim-automation.run_001: lab_configuration", "FAILURE")]) +
            build(2, "CRITL", "nightly", "s4sysv_1_60knots_a", [T("sim-automation.run_001: test_setup"),
                                                                 T("sim-automation.run_001: test_verify_x")]))
        cfg = CLS.load_config("/nonexistent")
        cm = CLS.compute_classes(db, cfg)["map"]
        with tempfile.TemporaryDirectory() as d:
            doc = CLS.emit_tests(db, cfg, cm, {}, os.path.join(d, "t.json"))
        self.assertEqual([(t["name"], t["ord"]) for t in doc["scenarios"]["1"]["tests"]],
                         [("lab_configuration", 0), ("test_setup", 1), ("test_verify_x", 2)])
    def test_bad_config_fails_loud(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"rules": [["x", "bogus"]]}, f)
        with self.assertRaises(ValueError):
            CLS.load_config(f.name)
        os.unlink(f.name)

class FeatureClean(unittest.TestCase):
    """scenario 1 (CRITL, 60kt): build1 fails ONLY on a scaffolding test (raw dirty, feature clean);
    build2 fails a critical test (dirty both). scenario 2: only ever fails a critical test (never clean in either)."""
    def setUp(self):
        self.db = m.open_db(":memory:")
        def put(bid, fsf, tests, ts="2026-10-19T00:00:00Z"):
            self.db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?" * 18),
                                build(bid, "CRITL" if fsf.startswith("s4sysv_1") else "SCITL2", "nightly", fsf, tests, ts))
        lc = lambda setup, crit: [T("sim-automation.run_001: test_setup", setup), T("sim-automation.run_001: test_setup__inject_faults"),
                                  T("sim-automation.run_001: test_verify_injected_faults", crit), T("sim-automation.run_001: test_mystery")]
        put(1, "s4sysv_1_60knots_a", lc("FAILURE", "SUCCESS"))
        put(2, "s4sysv_1_60knots_a", lc("SUCCESS", "FAILURE"))
        put(3, "s4sysv_2_iteration_1_b", lc("SUCCESS", "FAILURE"))
        self.now = __import__("datetime").datetime(2026, 10, 19, 20, 0, tzinfo=__import__("datetime").timezone.utc)
        self.cmap = CLS.compute_classes(self.db, CLS.load_config("/nonexistent"))["map"]
    def test_trigger_fail_makes_build_inconclusive(self):
        # scenario 1 builds 1+2 as in setUp; build 8: inject step FAILS but the verify "passes" (against a no-fault state)
        # -> inconclusive (not critical-clean, not counted); scenario 3 (own feature): ONLY a trigger-failed build -> never verified
        put = lambda bid, fsf, tests: self.db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?" * 18),
                                                          build(bid, "CRITL", "nightly", fsf, tests, "2026-10-19T00:00:00Z"))
        mk = lambda tr: [T("sim-automation.run_001: test_setup"), T("sim-automation.run_001: test_setup__inject_faults", tr),
                         T("sim-automation.run_001: test_verify_injected_faults"), T("sim-automation.run_001: test_mystery")]
        put(8, "s4sysv_1_60knots_a", mk("FAILURE"))
        put(9, "s4sysv_3_60knots_c", mk("FAILURE"))
        cm = CLS.compute_classes(self.db, CLS.load_config("/nonexistent"))["map"]
        with tempfile.TemporaryDirectory() as d:
            doc = CLS.emit_tests(self.db, CLS.load_config("/nonexistent"), cm, {}, os.path.join(d, "t.json"))
        s1 = doc["scenarios"]["1"]
        self.assertEqual((s1["builds"], s1["critical_clean"], s1["critical_builds"], s1["trigger_fail_builds"]), (3, 1, 2, 1))
        s3 = doc["scenarios"]["3"]
        self.assertEqual((s3["critical_clean"], s3["critical_builds"], s3["trigger_fail_builds"]), (0, 0, 1))
        # per-variant breakdown: one flight script each here; trigger-failed build 8 is a build of the variant but not conclusive
        self.assertEqual([{k: v[k] for k in ("variant", "builds", "conclusive", "clean", "speed")} for v in s1["variants"]],
                         [{"variant": "s4sysv_1_60knots_a", "builds": 3, "conclusive": 2, "clean": 1, "speed": 60}])
        self.assertEqual(s1["variants"][0]["cells"], {})        # untagged builds are in no v3/v4 cell: all counted under excluded
        self.assertEqual(s1["variants"][0]["excluded"]["builds"], 3)
        self.assertFalse(s1["variant_masked"])
        self.assertEqual(s3["variants"][0]["conclusive"], 0)
        self.assertEqual(doc["scenarios"]["2"]["trigger_fail_builds"], 0)
        r = m.rollup(self.db, now=self.now, cmap=cm, scope=None)["scenario_health"]["overall"]
        self.assertEqual((r["readiness"]["verified_ready"], r["readiness"]["verified_failing"], r["readiness"]["never_verified"]), (1, 1, 1))
        self.assertEqual(r["critical"]["inconclusive_scenarios"], 1)
        bh = m.build_health(self.db, self.now, cmap=cm)["overall"]
        self.assertEqual(bh["critical_clean_builds"], 1)       # build 1 only; 8 and 9 are inconclusive
        self.assertTrue(CLS.is_trigger("test_setup__injecting_3axis_faults[x]"))
        self.assertFalse(CLS.is_trigger("test_setup__inject_wind"))
    def test_variants_partition_and_mask(self):
        self.db = m.open_db(":memory:")        # own store: setUp already holds a scenario 2
        fsf = "p/s4sysv_2_iteration_1_b.feature p/s4sysv_2_iteration_2_b.feature"
        ok = lambda it, st="SUCCESS": [T("run_001: test_verify_injected_faults_s4sysv_2_iteration_%d_b" % it, st)]
        put = lambda bid, rows, ld="releases": self.db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?" * 18),
                                                                     build(bid, "SCITL2", "nightly", fsf, rows, "2026-10-19T00:00:00Z"))
        put(20, ok(1)); put(21, ok(1, "FAILURE")); put(22, ok(2, "FAILURE")); put(23, ok(2, "FAILURE"))
        cm = CLS.compute_classes(self.db, CLS.load_config("/nonexistent"))["map"]
        with tempfile.TemporaryDirectory() as d:
            doc = CLS.emit_tests(self.db, CLS.load_config("/nonexistent"), cm, {}, os.path.join(d, "t.json"))
        s2 = doc["scenarios"]["2"]
        by = {v["variant"]: v for v in s2["variants"]}
        self.assertEqual(sum(v["builds"] for v in s2["variants"]), s2["builds"])
        self.assertEqual(sum(v["clean"] for v in s2["variants"]), s2["critical_clean"])
        self.assertEqual((by["s4sysv_2_iteration_1_b"]["clean"], by["s4sysv_2_iteration_2_b"]["clean"]), (1, 0))
        self.assertEqual([v["variant"] for v in s2["variants"]][0], "s4sysv_2_iteration_1_b")        # Ready first
        # no build is tagged yet -> no cells, so nothing to mask; tag them: v3 = 20,21,22 ; v4 = 23 ; 25 = unknown tag (excluded)
        tag = lambda bid, t: self.db.execute("INSERT OR REPLACE INTO builds (build_id, build_tag) VALUES (?,?)", (bid, t))
        tag(20, "s4tc-v3-b1"); tag(21, "s4tc-v3-b1"); tag(22, "s4tc-v3-b1"); tag(23, "s4tc-v4-b2")
        # per-lab cut: CRITL builds that fail iteration 1: v3 (24) and v4-tag (26); an untagged-by-version build (25, tc-buildid) clean on iteration 1
        self.db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?" * 18),
                            build(24, "CRITL", "nightly", fsf, ok(1, "FAILURE"), "2026-10-19T00:00:00Z")
                            + build(25, "SCITL2", "nightly", fsf, ok(1), "2026-10-19T00:00:00Z"))
        tag(24, "s4tc-v3-b1"); tag(25, "tc-buildid-9")
        cm = CLS.compute_classes(self.db, CLS.load_config("/nonexistent"))["map"]
        with tempfile.TemporaryDirectory() as d:
            doc = CLS.emit_tests(self.db, CLS.load_config("/nonexistent"), cm, {}, os.path.join(d, "t.json"))
        s2 = doc["scenarios"]["2"]
        v1 = {v["variant"]: v for v in s2["variants"]}["s4sysv_2_iteration_1_b"]
        cell = lambda lab, ver: tuple(v for k, v in sorted(v1["cells"][lab][ver].items()))
        self.assertEqual(list(v1["cells"]), ["CRITL", "SCITL2", "overall"])
        self.assertEqual(list(v1["cells"]["CRITL"]), ["v3"])                       # lab/version with no builds omitted
        self.assertEqual(v1["cells"]["CRITL"]["v3"], {"builds": 1, "conclusive": 1, "clean": 0, "test_clean": 0})
        self.assertEqual(v1["cells"]["SCITL2"]["v3"], {"builds": 2, "conclusive": 2, "clean": 1, "test_clean": 1})
        self.assertEqual(v1["cells"]["overall"]["v3"], {"builds": 3, "conclusive": 3, "clean": 1, "test_clean": 1})
        self.assertEqual(v1["excluded"], {"builds": 1, "conclusive": 1, "clean": 1, "test_clean": 1})   # build 25 (tc-buildid) in no cell
        # grand total = overall cells + excluded, per field
        for k in ("builds", "conclusive", "clean", "test_clean"):
            self.assertEqual(v1[k], sum(c[k] for c in v1["cells"]["overall"].values()) + v1["excluded"][k])
        self.assertEqual(sum(c["builds"] for c in v1["cells"]["CRITL"].values()) + sum(c["builds"] for c in v1["cells"]["SCITL2"].values()),
                         sum(c["builds"] for c in v1["cells"]["overall"].values()))
        self.assertTrue(s2["variant_masked"])             # id Ready, but iteration 1 on CRITL/v3 is Failing (and iteration 2 never clean)
    def test_feature_clean_never_below_raw_and_ignored_ok(self):
        # build 7: setup fails, everything else IGNORED -> inconclusive (no critical/review test ran): not clean, not counted
        self.db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?" * 18), build(
            7, "CRITL", "nightly", "s4sysv_2_iteration_1_b".replace("_2_", "_1_").replace("iteration_1_b", "60knots_a"),
            [T("sim-automation.run_001: test_setup", "FAILURE"), T("sim-automation.run_001: test_setup__inject_faults", ignored=True),
             T("sim-automation.run_001: test_verify_injected_faults", ignored=True)]))
        cm = CLS.compute_classes(self.db, CLS.load_config("/nonexistent"))["map"]
        with tempfile.TemporaryDirectory() as d:
            doc = CLS.emit_tests(self.db, CLS.load_config("/nonexistent"), cm, {}, os.path.join(d, "t.json"))
        for s in doc["scenarios"].values():
            self.assertGreaterEqual(s["critical_clean"], s["scenario_clean"])
        s1 = doc["scenarios"]["1"]
        self.assertEqual((s1["builds"], s1["critical_builds"], s1["critical_clean"]), (3, 2, 1))   # build7 inconclusive
        cfg = CLS.load_config("/nonexistent")
        CLS.REQUIRE_CRITICAL_PASS = False      # loose mode: build7 counts vacuously
        try:
            with tempfile.TemporaryDirectory() as d:
                doc = CLS.emit_tests(self.db, cfg, cm, {}, os.path.join(d, "t.json"))
            self.assertEqual(doc["scenarios"]["1"]["critical_clean"], 2)
        finally:
            CLS.REQUIRE_CRITICAL_PASS = True
    def test_classes(self):
        self.assertEqual(self.cmap[("1", "test_setup")], "scaffolding")
        self.assertEqual(self.cmap[("1", "test_verify_injected_faults")], "critical")
        self.assertEqual(self.cmap[("1", "test_mystery")], "review")
    def test_scenario_health_feature(self):
        o = m.scenario_health(self.db, authored=2, cmap=self.cmap)["overall"]
        self.assertEqual((o["run_scenarios"], o["clean_run"]), (2, 0))            # raw untouched
        f = o["critical"]
        self.assertEqual((f["run_scenarios"], f["clean_run"], f["never_passed_scenarios"]), (2, 1, 1))
        self.assertEqual((f["flipped_never_passed"], f["flipped_scenarios"]), (1, ["1"]))
        self.assertEqual(o["critical"]["clean_run_pct"], 50.0)
        subs = {r["subsystem"]: r for r in m.scenario_health(self.db, authored=2, cmap=self.cmap)["by_subsystem"]}
        self.assertEqual(subs["Flight Sensors"]["critical"]["clean_run"], 1)
        self.assertEqual(subs["Powered Network"]["critical"]["clean_run"], 0)
    def test_readiness_tiers(self):
        sh = m.scenario_health(self.db, authored=2, cmap=self.cmap)
        r = sh["overall"]["readiness"]       # sc1 feature-clean on build1 -> ready; sc2 critical always fails -> failing
        self.assertEqual((r["verified_ready"], r["verified_failing"], r["never_verified"]), (1, 1, 0))
        self.assertEqual(r["verified_ready_pct"], 50.0)
        # a scenario whose only rows are scaffolding/IGNORED-critical never verified
        self.db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?" * 18), build(
            8, "CRITL", "nightly", "s4sysv_1_60knots_a", [T("sim-automation.run_001: test_setup", "FAILURE")]))
        self.db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?" * 18), build(
            9, "SCITL2", "nightly", "s4sysv_2_iteration_1_b", [T("sim-automation.run_001: test_setup", "FAILURE")]))
        db2 = m.open_db(":memory:")
        db2.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?" * 18), build(
            1, "CRITL", "nightly", "s4sysv_1_60knots_a", [T("sim-automation.run_001: test_setup", "FAILURE")]))
        cm2 = CLS.compute_classes(db2, CLS.load_config("/nonexistent"))["map"]
        r2 = m.scenario_health(db2, authored=1, cmap=cm2)["overall"]["readiness"]
        self.assertEqual((r2["verified_ready"], r2["verified_failing"], r2["never_verified"]), (0, 0, 1))
        by = {x["subsystem"]: x["readiness"] for x in sh["by_subsystem"]}
        self.assertEqual(by["Flight Sensors"]["verified_ready"], 1)
        self.assertEqual(sum(v["run_scenarios"] for v in by.values()), 2)
    def test_speed_and_source_feature(self):
        sp = m.scenario_health_by_speed(self.db, self.cmap)
        self.assertEqual((sp["60kt"]["clean_run"], sp["60kt"]["critical"]["clean_run"]), (0, 1))
        so = m.scenario_health_by_source(self.db, self.cmap)
        self.assertEqual((so["nightly_only"]["clean_run"], so["nightly_only"]["critical"]["clean_run"]), (0, 1))
    def test_software_breakdown_feature(self):
        self.db.execute("UPDATE builds SET usid='aaaaaaaaaaaa'")
        self.db.executemany("INSERT OR REPLACE INTO builds (build_id, ts, lab, source, usid) VALUES (?,?,?,?,?)",
                            [(1, "2026-10-19T00:00:00Z", "CRITL", "nightly", "aaaaaaaaaaaa"),
                             (2, "2026-10-19T00:00:00Z", "CRITL", "nightly", "aaaaaaaaaaaa"),
                             (3, "2026-10-19T00:00:00Z", "SCITL2", "nightly", "aaaaaaaaaaaa")])
        it = m._software_slices(self.db, self.cmap)["by_software"]["items"][0]
        self.assertEqual(it["scenario_health"]["clean_run"], 0)
        self.assertEqual(it["scenario_health"]["critical"]["clean_run"], 1)
        row = {b["subsystem"]: b for b in it["breakdown"]}["Flight Sensors"]
        self.assertEqual((row["clean_run_pct"], row["critical"]["clean_run_pct"]), (0.0, 100.0))
        self.assertEqual(row["by_lab"]["CRITL"]["critical"]["clean_run_pct"], 100.0)
    def test_newly_clean(self):
        ln = m.last_night(self.db, self.now, self.cmap)
        # sc1 first feature-clean build (build1, 2026-10-19T00:00Z) is inside the window; never raw-clean; sc2 never clean
        self.assertEqual(ln["newly_clean"], {"feature": ["1"], "raw": []})
        self.assertEqual(ln["newly_clean_variants"], {"feature": [{"id": "1", "variant": "s4sysv_1_60knots_a", "speed": 60, "lab": "CRITL"}], "raw": []})
        # an earlier clean build outside the window removes it from "newly"
        self.db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?" * 18), build(
            20, "CRITL", "nightly", "s4sysv_1_60knots_a",
            [T("sim-automation.run_001: test_setup"), T("sim-automation.run_001: test_setup__inject_faults"),
             T("sim-automation.run_001: test_verify_injected_faults")], "2026-09-01T00:00:00Z"))
        cm = CLS.compute_classes(self.db, CLS.load_config("/nonexistent"))["map"]
        self.assertEqual(m.last_night(self.db, self.now, cm)["newly_clean"], {"feature": [], "raw": []})
        self.assertEqual(m.last_night(self.db, self.now, cm)["newly_clean_variants"], {"feature": [], "raw": []})
        # a raw-clean first build inside the window lights up both lists for a fresh scenario
        self.db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?" * 18), build(
            21, "SCITL2", "nightly", "s4sysv_2_iteration_1_b",
            [T("sim-automation.run_001: test_setup"), T("sim-automation.run_001: test_setup__inject_faults"),
             T("sim-automation.run_001: test_verify_injected_faults")], "2026-10-19T02:00:00Z"))
        cm = CLS.compute_classes(self.db, CLS.load_config("/nonexistent"))["map"]
        self.assertEqual(m.last_night(self.db, self.now, cm)["newly_clean"], {"feature": ["2"], "raw": ["2"]})
        e = {"id": "2", "variant": "s4sysv_2_iteration_1_b", "speed": None, "lab": "SCITL2"}
        self.assertEqual(m.last_night(self.db, self.now, cm)["newly_clean_variants"], {"feature": [e], "raw": [e]})
        # same variant first clean on ANOTHER lab in the window: the id was already clean, but (variant, lab) is new -> its own entry
        self.db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?" * 18), build(
            22, "CRITL", "nightly", "s4sysv_2_iteration_1_b",
            [T("sim-automation.run_001: test_setup"), T("sim-automation.run_001: test_setup__inject_faults"),
             T("sim-automation.run_001: test_verify_injected_faults")], "2026-10-19T03:00:00Z"))
        cm = CLS.compute_classes(self.db, CLS.load_config("/nonexistent"))["map"]
        self.assertEqual([x["lab"] for x in m.last_night(self.db, self.now, cm)["newly_clean_variants"]["feature"]], ["CRITL", "SCITL2"])
    def test_last_night_run_counts_sum_exactly(self):
        import datetime as dt
        db = m.open_db(":memory:")
        fsf2 = "p/s4sysv_2_iteration_1_b.feature p/s4sysv_2_iteration_2_b.feature"
        t2 = lambda st="SUCCESS": [T("run_001: test_s4sysv_2_iteration_2_b_x", st)]
        for bid, lab, fsf, tests in ((1, "CRITL", "s4sysv_1_60knots_a", [T("run_001: a"), T("run_001: b", "FAILURE")]),   # test 1, build 1: not clean
                                     (2, "SCITL1", "s4sysv_1_60knots_a", [T("run_001: a")]),                                # test 1, build 2: clean
                                     (3, "SCITL1", "s4sysv_1_60knots_a", [T("run_001: a")]),                                # test 1, build 3: clean (same test, 2nd run on lab)
                                     (4, "SCITL2", fsf2, t2()),                                                             # test 2 (Powered Network): clean
                                     (5, "CRITL", fsf2, t2("FAILURE"))):                                                    # test 2 on CRITL: not clean
            db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?"*18),
                           build(bid, lab, "saas", fsf, tests, ts="2026-10-19T14:00:00Z"))
        ln = m.last_night(db, dt.datetime(2026, 10, 19, 20, 0, tzinfo=dt.timezone.utc), cmap={})
        f = ("critical_runs", "critical_clean_runs")
        self.assertEqual({k: ln["totals"][k] for k in f}, {"critical_runs": 5, "critical_clean_runs": 3})
        for k in f:
            self.assertEqual(sum(x[k] for x in ln["by_subsystem"]), ln["totals"][k])
            self.assertEqual(sum(x[k] for x in ln["by_lab"]), ln["totals"][k])
            for sb in ln["by_subsystem"]:
                self.assertEqual(sum(x[k] for x in sb["by_lab"].values()), sb[k])
        sb = {x["subsystem"]: x for x in ln["by_subsystem"]}
        self.assertEqual({lb: (x["critical_runs"], x["critical_clean_runs"]) for lb, x in sb["Flight Sensors"]["by_lab"].items()},
                         {"CRITL": (1, 0), "SCITL1": (2, 2)})
        self.assertEqual((sb["Powered Network"]["critical_runs"], sb["Powered Network"]["critical_clean_runs"]), (2, 1))
        self.assertEqual({x["lab"]: (x["critical_runs"], x["critical_clean_runs"]) for x in ln["by_lab"]},
                         {"CRITL": (2, 0), "SCITL1": (2, 2), "SCITL2": (1, 1)})
        # test-clean (no FAILURE at all): only the clean runs here; subset of critical-clean, same grains/sums
        self.assertEqual(ln["totals"]["test_clean_runs"], 3)
        for x in ln["by_subsystem"] + ln["by_lab"] + [ln["totals"]] + [y for z in ln["by_subsystem"] for y in z["by_lab"].values()]:
            self.assertLessEqual(x["test_clean_runs"], x["critical_clean_runs"])
        self.assertEqual(sum(x["test_clean_runs"] for x in ln["by_lab"]), sum(x["test_clean_runs"] for x in ln["by_subsystem"]))
        self.assertEqual(ln["totals"]["tests"], 3)             # distinct-test counts untouched
    def test_last_night_feature(self):
        ln = m.last_night(self.db, self.now, self.cmap)
        t = ln["totals"]
        self.assertEqual((t["run_scenarios"], t["clean_scenarios"], t["failed_scenarios"]), (2, 0, 2))
        self.assertEqual(t["critical"], {"clean_scenarios": 0, "failed_scenarios": 2, "clean_pct": 0.0})
    def test_last_night_feature_nested_by_lab(self):
        self.db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?" * 18), build(
            9, "CRITL", "nightly", "s4sysv_1_60knots_a",
            [T("sim-automation.run_001: test_setup", "FAILURE"), T("sim-automation.run_001: test_setup__inject_faults"),
             T("sim-automation.run_001: test_verify_injected_faults")], "2026-10-19T01:00:00Z"))
        cm = CLS.compute_classes(self.db, CLS.load_config("/nonexistent"))["map"]
        ln = m.last_night(self.db, self.now, cm)
        fs = {r["subsystem"]: r for r in ln["by_subsystem"]}["Flight Sensors"]
        self.assertEqual(fs["by_lab"]["CRITL"]["critical"]["clean_scenarios"], 0)   # builds 1/2 still fail a critical
    def test_dual_write_legacy_aliases(self):
        r = m.rollup(self.db)
        o = r["scenario_health"]["overall"]
        self.assertIs(o["feature"], o["critical"])
        self.assertEqual(r["last_night"]["totals"]["feature"], r["last_night"]["totals"]["critical"])
        self.assertEqual(set(r["last_night"]["newly_clean"]), {"feature", "raw"})      # unchanged by the rename
        with tempfile.TemporaryDirectory() as d:
            doc = CLS.emit_tests(self.db, CLS.load_config("/nonexistent"), self.cmap, {}, os.path.join(d, "t.json"))
        for s in doc["scenarios"].values():
            self.assertEqual((s["raw_clean"], s["feat_clean"], s["feat_builds"]),
                             (s["scenario_clean"], s["critical_clean"], s["critical_builds"]))
    def test_legacy_config_key_still_honored(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"feature_clean": {"require_feature_pass": False}}, f)
        CLS.load_config(f.name); self.assertFalse(CLS.REQUIRE_CRITICAL_PASS)
        os.unlink(f.name)
        CLS.load_config("/nonexistent"); self.assertTrue(CLS.REQUIRE_CRITICAL_PASS)
    def test_tests_json_schema(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "t.json")
            doc = CLS.emit_tests(self.db, CLS.load_config("/nonexistent"), self.cmap, {"1": "Flight Sensors"}, out)
            self.assertEqual(json.load(open(out))["classes"], ["critical", "scaffolding", "review", "excluded"])
        s1 = doc["scenarios"]["1"]
        self.assertEqual((s1["builds"], s1["scenario_clean"], s1["critical_clean"]), (2, 0, 1))
        self.assertEqual((s1["n_critical"], s1["n_scaffolding"], s1["n_review"], s1["n_excluded"]), (1, 2, 1, 0))
        self.assertEqual(set(s1["tests"][0]), {"name", "ord", "cls", "att", "fail", "fpct", "gfpct", "syst"})
        self.assertEqual([t["ord"] for t in s1["tests"]], [1, 2, 3, 4])
        self.assertEqual(set(CLS.load_config("/nonexistent")["raw"]["phase0"]), {"^lab_configuration"})
        self.assertEqual([t["name"] for t in s1["tests"]][:3], ["test_setup", "test_setup__inject_faults", "test_verify_injected_faults"])
        self.assertEqual(doc["scenarios"]["2"]["critical_clean"], 0)
    def test_runtotals_and_tests_step(self):
        db = m.open_db(":memory:")
        db.execute("INSERT INTO builds (build_id, ts, lab, source) VALUES (1, '2026-10-18T00:00:00Z', 'CRITL', 'saas')")
        db.execute("INSERT INTO builds (build_id, ts, lab, source) VALUES (2, '2026-01-01T00:00:00Z', 'CRITL', 'nightly')")
        with tempfile.TemporaryDirectory() as d:
            o = m.runtotals(db, os.path.join(d, "r.json"), self.now)
            self.assertEqual(json.load(open(os.path.join(d, "r.json")))["total_all"], 2)
        self.assertEqual((o["total_30d"], o["by_lab"][0]["saas_30d"], o["by_lab"][0]["runs_all"]), (1, 1, 2))
        with tempfile.TemporaryDirectory() as d:
            r = m.tests_step(self.db, os.path.join(d, "t.json"))
        self.assertEqual(r["never_scenario_clean_but_critical_clean"], 1)
        self.assertEqual(self.db.execute("SELECT cls FROM test_classes WHERE scenario_id='1' "
                                         "AND test_name='test_verify_injected_faults'").fetchone()[0], "critical")

class TermsFlip(unittest.TestCase):
    """lab-team#3cvw: the published JSON swaps scenario <-> test (TEST = .feature file, SCENARIO = Gherkin scenario)."""
    LEGACY = {"scenario_health", "scenario_level", "scenario_clean", "run_scenarios", "run_scenarios_all", "authored_scenarios",
              "clean_scenarios", "failed_scenarios", "ever_passed_scenarios", "never_passed_scenarios", "flaky_scenarios",
              "inconclusive_scenarios", "flipped_scenarios", "ever_passed_scenarios_pct", "never_passed_scenarios_pct",
              "flaky_scenarios_pct", "builds_without_s4sysv_tests", "feature_scenarios", "scenario", "scenario_id"}
    def setUp(self):
        FeatureClean.setUp(self)     # reuse its fixture without inheriting (and re-running) its tests
    def keys(self, x, acc):
        if isinstance(x, dict):
            for k, v in x.items():
                acc.add(k); self.keys(v, acc)
        elif isinstance(x, list):
            for v in x: self.keys(v, acc)
        return acc
    def test_swap_and_data_keys_untouched(self):
        T_ = m.TERMS
        out = T_.flip({"scenarios": {"6451": {"tests": [{"name": "test_x"}], "scenario_clean": 1}}, "tests": 5, "test_id": "run_001",
                       "by_subsystem": {"test_setup_thing": {"tests": 1}}, "feature_scenarios": 2, "builds_without_s4sysv_tests": 3})
        self.assertEqual(out, {"tests": {"6451": {"scenarios": [{"name": "test_x"}], "test_clean": 1}}, "scenarios": 5,
                               "scenario_id": "run_001", "by_subsystem": {"test_setup_thing": {"scenarios": 1}},
                               "feature_tests": 2, "builds_without_s4sysv_scenarios": 3})    # data key 'test_setup_thing' untouched
    def test_flip_is_a_pure_copy(self):
        d = {"scenarios": {"a": 1}}
        m.TERMS.flip(d); self.assertEqual(d, {"scenarios": {"a": 1}})
    def test_collision_refused(self):
        with self.assertRaises(ValueError):
            m.TERMS.flip({"scenario_clean": 1, "test_clean": 2})
    def test_published_rollup_and_tests_have_no_legacy_keys(self):
        cm = CLS.compute_classes(self.db, CLS.load_config("/nonexistent"))["map"]
        with tempfile.TemporaryDirectory() as d:
            m.write_json(os.path.join(d, "r.json"), m.rollup(self.db, now=self.now, cmap=cm, scope=None))
            CLS.emit_tests(self.db, CLS.load_config("/nonexistent"), cm, {}, os.path.join(d, "t.json"))
            r, t = json.load(open(os.path.join(d, "r.json"))), json.load(open(os.path.join(d, "t.json")))
        rk, tk = self.keys(r, set()), self.keys(t, set())
        self.assertEqual((rk | tk) & self.LEGACY - {"scenarios"}, set())
        self.assertIn("test_health", r); self.assertIn("test_level", r); self.assertNotIn("scenario_level", r)
        self.assertIn("run_tests", r["test_health"]["overall"]); self.assertIn("builds_without_s4sysv_scenarios", r)
        # tests.json: big map is `tests` (by test id), each carrying its `scenarios` list
        self.assertTrue({"1", "2"} <= set(t["tests"]))
        self.assertTrue(all("scenarios" in v and "test_clean" in v for v in t["tests"].values()))
        self.assertNotIn("scenario_clean", self.keys(t, set()))
        self.assertEqual(r["scenario_level"]["never_passed"]["columns"][:2] if "scenario_level" in r else
                         r["test_level"]["never_passed"]["columns"][:2], ["test_id|variant_key", "scenario_name"])
    def test_out_dir_override_stages_output(self):
        import importlib, s4sysv_terms
        with tempfile.TemporaryDirectory() as d:
            os.environ["S4SYSV_OUT_DIR"] = d
            try:
                importlib.reload(s4sysv_terms)
                self.assertEqual(s4sysv_terms.out_path("x.json"), os.path.join(d, "x.json"))
            finally:
                del os.environ["S4SYSV_OUT_DIR"]; importlib.reload(s4sysv_terms)

if __name__ == "__main__": unittest.main()

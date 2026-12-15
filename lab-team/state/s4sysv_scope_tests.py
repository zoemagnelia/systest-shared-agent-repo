"""Software-scope toggle (s4sysv_scope): v5 builds are excluded from every dashboard metric, the store keeps them, and
emptying EXCLUDE_SOFTWARE_TAGS folds them back in."""
import importlib, importlib.util, json, os, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, ROOT)
import s4sysv_scope as SCOPE


def load(tags):
    """Fresh s4sysv_classify + s4sysv-metrics modules compiled against EXCLUDE_SOFTWARE_TAGS=tags."""
    SCOPE.EXCLUDE_SOFTWARE_TAGS = tags
    import s4sysv_classify
    importlib.reload(s4sysv_classify)
    spec = importlib.util.spec_from_file_location("m_scope", os.path.join(ROOT, "s4sysv-metrics.py"))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


class Scope(unittest.TestCase):
    def setUp(self):
        self._orig = SCOPE.EXCLUDE_SOFTWARE_TAGS

    def tearDown(self):
        SCOPE.EXCLUDE_SOFTWARE_TAGS = self._orig
        load(self._orig)

    def store(self, m):
        db = m.open_db(":memory:")
        V = {"CRITL|s4sysv_1_60knots_a": dict(lab="CRITL", scenario_id="1", feature="s4sysv_1_60knots_a", subsystem="Flight Sensors", facet="FMET", speed=60),
             "CRITL|s4sysv_2_60knots_b": dict(lab="CRITL", scenario_id="2", feature="s4sysv_2_60knots_b", subsystem="Flight Sensors", facet="FMET", speed=60)}
        A = m.Attributor(V, {"1": dict(subsystem="Flight Sensors", facet="FMET"), "2": dict(subsystem="Flight Sensors", facet="FMET")})
        T = lambda n, s="SUCCESS": {"name": n, "status": s, "duration": 1, "ignored": False}
        for bid, tag, fsf, st in ((1, "s4tc-v4-b001", "s4sysv_1_60knots_a", "SUCCESS"),
                                  (2, "s4tc-v5-b001", "s4sysv_1_60knots_a", "FAILURE"),
                                  (3, "s4tc-v5-b002", "s4sysv_2_60knots_b", "SUCCESS"),   # scenario 2 ran ONLY on v5
                                  (4, "s4tc-v3.9", "s4sysv_1_60knots_a", "SUCCESS"),
                                  (5, None, "s4sysv_1_60knots_a", "SUCCESS")):             # un-enriched build: kept
            b = dict(build_id=bid, ts="2026-10-15T00:00:00Z", lab="CRITL", source="saas", branch="develop")
            db.execute("INSERT INTO builds (build_id, ts, lab, source, ntests, build_tag) VALUES (?,?,?,?,1,?)", (bid, b["ts"], "CRITL", "saas", tag))
            db.executemany("INSERT OR REPLACE INTO results VALUES (%s)" % ",".join("?" * 18),
                           m.result_rows(b, A.build("CRITL", fsf), [T("run_001: a", st)]))
        return db

    def test_sql_predicates(self):
        SCOPE.EXCLUDE_SOFTWARE_TAGS = ("s4tc-v5",)
        self.assertIn("NOT IN", SCOPE.keep_builds())
        self.assertIn("r.build_id NOT IN", SCOPE.keep_builds("r.build_id"))
        SCOPE.EXCLUDE_SOFTWARE_TAGS = ()
        self.assertEqual(SCOPE.keep_builds(), "1")
        self.assertIsNone(SCOPE.tag_like())

    def test_v5_excluded_everywhere_and_store_keeps_it(self):
        m = load(("s4tc-v5",))
        db = self.store(m)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM builds").fetchone()[0], 5)            # store untouched
        self.assertEqual(SCOPE.excluded_build_ids(db), {2, 3})
        r = m.rollup(db, now=None, scope=None)
        self.assertEqual((r["builds"], r["total_rows"]), (3, 3))
        self.assertEqual(r["scenario_health"]["overall"]["run_scenarios"], 1)       # scenario 2 only ran on v5 -> gone
        self.assertEqual(r["scenario_health"]["overall"]["fully_green"], 1)     # the v5 FAILURE no longer spoils scenario 1
        with tempfile.TemporaryDirectory() as d:
            o = m.runtotals(db, os.path.join(d, "r.json"))
            self.assertEqual((o["total_all"], o["by_lab"][0]["runs_all"]), (3, 3))
            m.tests_step(db, os.path.join(d, "t.json"))
            with open(os.path.join(d, "t.json")) as f:
                self.assertEqual(sorted(json.load(f)["tests"]), ["1"])      # published key is `tests` (3cvw flip)
        self.assertNotIn("s4tc-v5", json.dumps(r, default=str))

    def test_toggle_off_folds_v5_back_in(self):
        m = load(())
        db = self.store(m)
        r = m.rollup(db, now=None, scope=None)
        self.assertEqual((r["builds"], r["total_rows"]), (5, 5))
        self.assertEqual(r["scenario_health"]["overall"]["run_scenarios"], 2)
        self.assertEqual(SCOPE.excluded_build_ids(db), set())


    def test_readiness_list_by_software_only_and_mirrors_counts(self):
        m = load(())
        db = self.store(m)
        db.execute("UPDATE builds SET usid='u1' WHERE build_id IN (1,2)")     # one software holding a clean and a failing build
        db.execute("UPDATE builds SET usid='u2' WHERE build_id=3")
        r = m.rollup(db, now=None, scope=None)
        items = {i["key"]: i for i in r["by_software"]["items"]}
        for it in items.values():
            rd = it["scenario_health"]["readiness"]
            ts = rd["scenarios"]
            self.assertEqual(len(ts), rd["run_scenarios"])
            cnt = lambda t: sum(1 for x in ts if x["tier"] == t)
            self.assertEqual((cnt("ready"), cnt("failing"), cnt("never")), (rd["verified_ready"], rd["verified_failing"], rd["never_verified"]))
            self.assertTrue(all(set(x) == {"id", "sub", "tier"} and x["sub"] for x in ts))
        self.assertEqual([x["id"] for x in items["u2"]["scenario_health"]["readiness"]["scenarios"]], ["2"])
        self.assertNotIn("scenarios", r["scenario_health"]["overall"]["readiness"])
        self.assertNotIn("scenario_health", r["by_build_tag"]["items"][0])
        self.assertTrue(all("scenarios" not in i["scenario_health"]["readiness"] for i in r["by_release"]["items"] if "scenario_health" in i))


    def test_by_software_speed_and_runs_by_lab(self):
        import datetime
        m = load(())
        db = self.store(m)
        db.execute("UPDATE builds SET usid='u1'")                          # every build one software -> slice == global
        db.execute("UPDATE builds SET ts='2026-01-01T00:00:00Z' WHERE build_id=4")      # outside the 30 d window
        r = m.rollup(db, now=datetime.datetime(2026, 10, 20, tzinfo=datetime.timezone.utc), scope=None)
        it = r["by_software"]["items"][0]
        self.assertEqual(it["scenario_health"]["by_speed"], r["scenario_health"]["by_speed"])
        self.assertEqual(it["runs_by_lab"], {"CRITL": {"runs_30d": 4, "run_scenarios": 2}})
        self.assertNotIn("by_speed", r["by_build_tag"]["items"][0].get("scenario_health", {}))
        self.assertNotIn("runs_by_lab", r["by_build_tag"]["items"][0])


if __name__ == "__main__":
    unittest.main()

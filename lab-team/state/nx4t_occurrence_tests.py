"""Unit tests for nx4t occurrence-level classification + exporter fields. Run: ~/venvs/itl_venv/bin/python3 state/nx4t_occurrence_tests.py"""
import importlib.util, json, os, sqlite3, sys, tempfile, unittest
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "analytics"))
import s4sysv_classify as CLS
import classify_occurrences as CO
import ingest as ING
sp = importlib.util.spec_from_file_location("efm", os.path.join(ROOT, "conductor/teamcity-monitor/export_failure_modes.py"))
EFM = importlib.util.module_from_spec(sp); sp.loader.exec_module(EFM)

CM = {("100", "test_setup"): "scaffolding", ("100", "test_verify_a"): "critical", ("100", "test_mystery"): "review",
      ("100", "test_check_ism_health_statuses_x"): "excluded", ("200", "test_verify_a"): "excluded"}


class OccClass(unittest.TestCase):
    def test_split_keeps_parametrised_names_whole(self):
        self.assertEqual(CLS.split_failing_tests("test_a[1, 2], test_b, test_c[x]"), ["test_a[1, 2]", "test_b", "test_c[x]"])
        self.assertEqual(CLS.split_failing_tests(""), [])
    def test_classes(self):
        oc = lambda cat, sc, ft: CLS.occurrence_class(cat, sc, ft, CM)
        self.assertIsNone(oc("PASS", "s4sysv_100_x", ""))
        self.assertEqual(oc("INFRA_SETUP", "s4sysv_100_x", ""), "excluded")
        self.assertEqual(oc("TEST_FAILURE", "s4sysv_100_x", "test_setup"), "scaffolding")
        self.assertEqual(oc("TEST_FAILURE", "s4sysv_100_x", "test_verify_a"), "critical")
        self.assertEqual(oc("TEST_FAILURE", "s4sysv_200_x", "test_verify_a"), "excluded")      # class is per (scenario, test)
        # feature-relevant wins over noise inside one occurrence
        self.assertEqual(oc("TEST_FAILURE", "s4sysv_100_x", "test_setup, test_check_ism_health_statuses_x"), "scaffolding")
        self.assertEqual(oc("TEST_FAILURE", "s4sysv_100_x", "test_setup, test_mystery, test_check_ism_health_statuses_x"), "review")
        self.assertEqual(oc("TEST_FAILURE", "s4sysv_100_x", "test_mystery, test_verify_a"), "critical")
        self.assertEqual(oc("TEST_FAILURE", "s4sysv_100_x", "test_never_seen"), "review")       # unseen test = review default
        self.assertEqual(oc("TEST_FAILURE", "full_system_ci.no_reposition", "test_verify_a"), "unclassified")
        self.assertEqual(oc("ERROR", "s4sysv_100_x", ""), "unclassified")


def mkdb(path):
    ING_DDL = ING._NIGHTLY_DDL
    c = sqlite3.connect(path); c.execute(ING_DDL); c.execute(ING._FAILURE_MODES_DDL)
    ING.init_db(c)
    rows = [  # build_id, run_date, lab, scenario, category, failing_tests, fm_id
        (1, "2026-10-01", "scitl2", "s4sysv_100_a", "TEST_FAILURE", "test_verify_a", "FM-001"),
        (2, "2026-10-02", "critl", "s4sysv_100_b", "TEST_FAILURE", "test_verify_a", "FM-001"),
        (3, "2026-10-02", "critl", "s4sysv_100_b", "TEST_FAILURE", "test_setup", "FM-001"),
        (4, "2026-10-03", "scitl1", "s4sysv_200_a", "TEST_FAILURE", "test_verify_a", "FM-001"),
        (5, "2026-10-03", "scitl1", "full_system_ci.x", "TEST_FAILURE", "test_verify_a", "FM-001"),
        (6, "2026-10-03", "scitl2", "s4sysv_100_a", "INFRA_SETUP", "", "FM-002"),
        (7, "2026-10-03", "scitl2", "s4sysv_100_a", "PASS", "", None)]
    for bid, d, lab, sc, cat, ft, fm in rows:
        c.execute("INSERT INTO nightly_results (build_id, run_date, lab, scenario, test_id, category, failing_tests, fm_id, build_url) "
                  "VALUES (?,?,?,?,?,?,?,?,?)", (bid, d, lab, sc, "run_001", cat, ft, fm, "u"))
    c.execute("INSERT INTO failure_modes VALUES ('FM-001','sig1','TEST_FAILURE','assert false','2026-10-01','x')")
    c.execute("INSERT INTO failure_modes VALUES ('FM-002','sig2','INFRA_SETUP','setup','2026-10-03','x')")
    c.commit(); return c


class Export(unittest.TestCase):
    def test_classify_all_and_export(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "r.db"); c = mkdb(db)
            counts = CO.classify_all(c, CM); c.commit(); c.close()
            self.assertEqual(counts, {"critical": 2, "scaffolding": 1, "excluded": 2, "unclassified": 1, "pass": 1})
            EFM.DB, EFM.OUT = db, os.path.join(d, "fm.json")
            EFM.main()
            out = json.load(open(EFM.OUT))
        fm = {f["fm_id"]: f for f in out["failure_modes"]}
        self.assertEqual(fm["FM-001"]["class_breakdown"],
                         {"critical": 2, "review": 0, "scaffolding": 1, "excluded": 1, "unclassified": 1})
        self.assertEqual((fm["FM-001"]["feature_fails"], fm["FM-001"]["feature_tests"]), (2, 2))   # tests (feature files) a + b; 3cvw: was feature_scenarios
        self.assertEqual(fm["FM-002"]["class_breakdown"]["excluded"], 1)
        self.assertEqual(fm["FM-002"]["feature_fails"], 0)
        self.assertEqual(out["total_feature_fails"], 2)
        self.assertEqual(out["catalogue_labs"], ["critl", "scitl1", "scitl2"])
        self.assertNotIn("feature_scenarios", fm["FM-001"])
        fe = fm["FM-001"]["first_example"]       # 3cvw: run slot -> run_id (not scenario_id); feature file -> test
        self.assertEqual((sorted(k for k in fe if k in ("run_id", "test", "scenario", "test_id", "scenario_id"))), ["run_id", "test"])
        self.assertEqual(fm["FM-001"]["labs"], ["critl", "scitl1", "scitl2"])
    def test_export_without_class_column_is_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "r.db"); c = sqlite3.connect(db)
            c.execute(ING._NIGHTLY_DDL); c.execute(ING._FAILURE_MODES_DDL); c.commit(); c.close()
            EFM.DB, EFM.OUT = db, os.path.join(d, "fm.json"); EFM.main()
            out = json.load(open(EFM.OUT))
        self.assertNotIn("class_totals", out)

    def test_export_honours_software_scope(self):
        """nightly_results carries no build_tag: occurrences whose build_id is a build of an excluded software version in
        the S4SYSV store (s4sysv_scope) are dropped from the FM catalogue; no store / no excluded builds = unchanged."""
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "r.db"); c = mkdb(db); c.close()
            store = os.path.join(d, "store.db"); s = sqlite3.connect(store)
            s.execute("CREATE TABLE builds (build_id INTEGER PRIMARY KEY, build_tag TEXT)")
            s.executemany("INSERT INTO builds VALUES (?,?)", [(1, "s4tc-v5-b001"), (2, "s4tc-v5-b002"), (3, "s4tc-v4-b001")])
            s.commit(); s.close()
            EFM.DB, EFM.OUT, EFM.STORE = db, os.path.join(d, "fm.json"), store
            EFM.main()
            with open(EFM.OUT) as f:
                fm = {x["fm_id"]: x for x in json.load(f)["failure_modes"]}
            self.assertEqual(fm["FM-001"]["occurrences"], 3)        # builds 1+2 (v5) hidden; 3,4,5 remain
            self.assertEqual(fm["FM-001"]["first_seen"], "2026-10-02")
            EFM.STORE = os.path.join(d, "missing.db"); EFM.main()
            with open(EFM.OUT) as f:
                self.assertEqual({x["fm_id"]: x for x in json.load(f)["failure_modes"]}["FM-001"]["occurrences"], 5)


class MultiLab(unittest.TestCase):
    def test_lab_agent_map(self):
        self.assertEqual(ING.LAB_AGENT["scitl1"], "itl-sim05"); self.assertEqual(ING.LAB_AGENT["critl"], "critl-sim01")
        self.assertEqual(set(ING.DEFAULT_LABS), {"scitl2", "scitl1", "critl"})
    def test_build_row_takes_lab(self):
        b = {"id": 5, "number": "1", "startDate": "20261001T000000+0000", "buildTypeId": "x", "status": "FAILURE", "state": "finished"}
        res = {"category": "PASS", "root_cause": "", "root_cause_source": "", "tests_total": 1, "tests_failed": 0,
               "tests_skipped": 0, "failing_tests": ""}
        self.assertEqual(ING.build_row(b, 1, "s", res, "t", "critl")["lab"], "critl")


if __name__ == "__main__":
    unittest.main()

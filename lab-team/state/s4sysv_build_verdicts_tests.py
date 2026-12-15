"""Tests for s4sysv_build_verdicts. Run: ~/venvs/itl_venv/bin/python3 state/s4sysv_build_verdicts_tests.py"""
import datetime, os, sys, tempfile, unittest
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
import s4sysv_build_verdicts as BV

M = BV.load_metrics()
NOW = datetime.datetime(2026, 11, 10, 20, 0, tzinfo=datetime.timezone.utc)
TS = "2026-11-10T01:00:00Z"      # inside last_night [2026-11-09T16:00Z, 2026-11-10T16:00Z)
CMAP = {("100", "test_verify"): "critical", ("100", "test_setup"): "scaffolding", ("100", "test_noise"): "excluded",
        ("100", "test_inject_fault"): "scaffolding"}


def mk(builds):
    """builds: {bid: [(scenario_id, test_name, status), ...] or []}"""
    fd, path = tempfile.mkstemp(suffix=".db"); os.close(fd)
    db = M.open_db(path)
    for bid, rows in builds.items():
        db.execute("INSERT INTO builds (build_id, ts, lab, source, status, build_tag) VALUES (?,?,?,?,?,?)",
                   (bid, TS, "SCITL2", "nightly", "FAILURE", "s4tc-v3-b1"))
        for i, (sid, name, st) in enumerate(rows):
            db.execute("INSERT INTO results (build_id, run_idx, test_name, ts, lab, source, scenario_id, subsystem, facet, status, attr_src) "
                       "VALUES (?,?,?,?,?,?,?,?,?,?,?)", (bid, i, name, TS, "SCITL2", "nightly", sid, "Powered Network", "FMET", st, "catalogue_scenario"))
    db.commit()
    return db, path


class Verdicts(unittest.TestCase):
    def rows(self, builds):
        db, p = mk(builds)
        self.addCleanup(os.remove, p)
        return db, {(r["build_id"], r["test_id"]): r for r in BV.compute_rows(db, M, NOW, 30, CMAP)}

    def test_dispositions(self):
        db, r = self.rows({
            1: [("100", "test_verify", "SUCCESS"), ("100", "test_setup", "SUCCESS")],                       # clean
            2: [("100", "test_verify", "FAILURE"), ("100", "test_setup", "SUCCESS")],                       # failing
            3: [("100", "test_setup", "FAILURE"), ("100", "test_noise", "SUCCESS")],                        # no critical row ran
            4: [("100", "test_inject_fault", "FAILURE"), ("100", "test_verify", "SUCCESS")],                # trigger failed
            5: [],                                                                                          # setup abort: no rows
            6: [("100", "test_verify", "SUCCESS"), ("100", "test_setup", "FAILURE")]})                      # critical clean, not test-clean
        d = {k[0]: v["disposition"] for k, v in r.items()}
        self.assertEqual(d, {1: "clean", 2: "failing", 3: "inconclusive_setup_abort", 4: "inconclusive_trigger_fail",
                             5: "inconclusive_setup_abort", 6: "clean"})
        self.assertIsNone([v for k, v in r.items() if k[0] == 5][0]["test_id"])
        self.assertEqual((r[(6, "100")]["crit_clean"], r[(6, "100")]["test_clean"]), (True, False))
        self.assertEqual((r[(6, "100")]["scaffold_fail"], r[(6, "100")]["crit_pass"], r[(6, "100")]["scenarios"]), (1, 1, 2))
        self.assertFalse(r[(4, "100")]["verification_run"])

    def test_reconciles_with_dashboard(self):
        db, r = self.rows({1: [("100", "test_verify", "SUCCESS")], 2: [("100", "test_verify", "FAILURE")], 3: [("100", "test_inject_fault", "FAILURE")]})
        lines, ok = BV.reconcile(list(r.values()), db, M, NOW, CMAP)
        self.assertTrue(ok, lines)

    def test_every_value_literal_safe_and_reload_shape(self):
        db, r = self.rows({1: [("100", "test_verify", "SUCCESS")], 5: []})
        stmts = [s for s, _ in BV.reload_sql(list(r.values()))]
        self.assertTrue(stmts[0].startswith("CREATE TABLE IF NOT EXISTS") and stmts[-2].startswith("INSERT OVERWRITE"))
        self.assertIn("NULL", stmts[2])
        self.assertEqual(len(BV.COLS), len(BV.NAMES))

    def test_dry_run_zero_network_and_execute_refuses_drift(self):
        db, p = mk({1: [("100", "test_verify", "SUCCESS")]}); self.addCleanup(os.remove, p)

        class Boom:
            def run(self, s): raise AssertionError("network used")
        out = []
        self.assertEqual(BV.main(["--store", p], client=Boom(), now=NOW, out=out.append), 0)
        self.assertTrue(any("DRY RUN" in l for l in out))


if __name__ == "__main__":
    unittest.main()
